"""Neural Indian TTS via Microsoft Edge voices (edge-tts). No API key needed."""
import asyncio
import re
from collections import OrderedDict

import edge_tts
from fastapi import APIRouter, HTTPException, Query, Response

router = APIRouter()

VOICES = {
    ("en", "female"): "en-IN-NeerjaNeural",
    ("en", "male"): "en-IN-PrabhatNeural",
    ("hi", "female"): "hi-IN-SwaraNeural",
    ("hi", "male"): "hi-IN-MadhurNeural",
}

_cache: OrderedDict[str, bytes] = OrderedDict()
_inflight: dict[str, asyncio.Task] = {}
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE0F\U0000200D]")
_MD = re.compile(r"[*_`#>\[\]~]")


def _clean(t: str) -> str:
    t = _EMOJI.sub("", t)
    t = re.sub(r"https?://\S+", "", t)
    t = _MD.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


async def _synth(text: str, voice: str, rate: int) -> bytes:
    comm = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%")
    buf = bytearray()
    async for ch in comm.stream():
        if ch["type"] == "audio":
            buf.extend(ch["data"])
    if not buf:
        raise RuntimeError("no audio returned")
    return bytes(buf)


@router.get("/tts")
async def tts(
    text: str = Query(..., max_length=700),
    lang: str = "hinglish",
    voice: str = "female",
    rate: int = 0,
):
    clean = _clean(text)
    if not clean:
        raise HTTPException(400, "empty text")
    rate = max(-50, min(50, rate))
    v = VOICES[("en" if lang == "en" else "hi", "male" if voice == "male" else "female")]
    key = f"{v}|{rate}|{clean}"

    if key in _cache:
        audio = _cache[key]
        _cache.move_to_end(key)
    else:
        task = _inflight.get(key)
        if task is None:
            task = asyncio.create_task(_synth(clean, v, rate))
            _inflight[key] = task
        try:
            audio = await task
        except Exception as e:
            raise HTTPException(502, f"TTS failed: {e}")
        finally:
            _inflight.pop(key, None)
        _cache[key] = audio
        while len(_cache) > 200:
            _cache.popitem(last=False)

    return Response(content=audio, media_type="audio/mpeg",
                    headers={"Cache-Control": "public, max-age=3600"})
