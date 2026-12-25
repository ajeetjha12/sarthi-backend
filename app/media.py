"""Image generation + file/photo upload (with image understanding)."""
import asyncio
import base64
import io
import random
from urllib.parse import quote

import requests
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq

from app.config import settings

router = APIRouter()

RATIOS = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 864)}
STYLES = {
    "realistic": "photorealistic, ultra detailed, natural lighting",
    "anime": "anime style, vibrant colors, detailed",
    "3d": "3D render, soft lighting, high detail",
    "painting": "oil painting, painterly brush strokes",
    "sketch": "pencil sketch, hand drawn",
}
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")


@router.get("/image/generate")
async def image_generate(prompt: str, style: str = "", ratio: str = "1:1", model: str = "flux"):
    w, h = RATIOS.get(ratio, (1024, 1024))
    p = prompt.strip()[:1500]
    st = STYLES.get(style.lower().strip())
    if st:
        p += ", " + st
    model = model if model in ("flux", "turbo") else "flux"
    if settings.hf_token:
        def _hf():
            return requests.post(
                "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                headers={"Authorization": f"Bearer {settings.hf_token}"},
                json={"inputs": p, "parameters": {"width": w, "height": h}},
                timeout=90,
            )

        try:
            hr = await asyncio.to_thread(_hf)
            if hr.status_code == 200 and hr.headers.get("content-type", "").startswith("image"):
                return Response(content=hr.content, media_type=hr.headers["content-type"])
        except Exception:
            pass
    url = "https://image.pollinations.ai/prompt/" + quote(p)
    params = {"width": w, "height": h, "model": model, "nologo": "true", "seed": random.randint(1, 10**6)}

    def _get():
        return requests.get(url, params=params, timeout=90, headers={"User-Agent": "Mozilla/5.0 Sarthi"})

    try:
        r = await asyncio.to_thread(_get)
    except Exception as e:
        raise HTTPException(502, f"Image service error: {e}")
    ct = r.headers.get("content-type", "")
    if r.status_code != 200 or not ct.startswith("image"):
        raise HTTPException(502, f"Image service returned {r.status_code}")
    return Response(content=r.content, media_type=ct)


async def _describe(data: bytes, mime: str) -> str:
    try:
        llm = ChatGroq(model=settings.groq_vision_model, api_key=settings.groq_api_key,
                       temperature=0.2, timeout=40, max_retries=1)
        b64 = base64.b64encode(data).decode()
        msg = HumanMessage(content=[
            {"type": "text", "text": "Describe this image in detail. Read out any text you see. Be factual."},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ])
        r = await llm.ainvoke([msg])
        return r.content if isinstance(r.content, str) else str(r.content)
    except Exception as e:
        return f"(Could not analyse the image: {e})"


def _text(name: str, data: bytes) -> str:
    if name.lower().endswith(".pdf"):
        try:
            from pypdf import PdfReader
            rd = PdfReader(io.BytesIO(data))
            return "\n".join((pg.extract_text() or "") for pg in rd.pages[:30])
        except Exception as e:
            return f"(Could not read the PDF: {e})"
    return data.decode("utf-8", errors="ignore")


@router.post("/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(413, "file too large (15 MB max)")
    name = file.filename or "file"
    mime = file.content_type or ""
    if name.lower().endswith(IMG_EXT) or mime.startswith("image/"):
        if not mime.startswith("image/"):
            mime = "image/jpeg"
        return {"kind": "image", "name": name, "text": await _describe(data, mime)}
    return {"kind": "text", "name": name, "text": _text(name, data)[:12000]}
