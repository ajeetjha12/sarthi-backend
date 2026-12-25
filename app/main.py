import asyncio
import json
import uuid

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app import devicedata, memory
from app.config import settings
from app.agent import run_agent
from app.learn import auto_learn
from app.media import router as media_router
from app.tts import router as tts_router
from app.db import clear_all, delete_session, list_sessions, load_history, save_message

app = FastAPI(title="Sarthi API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(tts_router)
app.include_router(media_router)


@app.middleware("http")
async def check_token(request, call_next):
    tok = settings.sarthi_token
    if tok and request.method != "OPTIONS" and request.url.path != "/health":
        given = request.headers.get("x-token") or request.query_params.get("token")
        if given != tok:
            return JSONResponse({"detail": "unauthorized"}, status_code=401)
    return await call_next(request)


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str


@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    return {"status": "ok", "agent": "Sarthi"}


@app.get("/sessions")
async def sessions():
    return await list_sessions()


@app.get("/sessions/{session_id}")
async def history(session_id: str):
    return await load_history(session_id, 200)


@app.delete("/sessions/{session_id}")
async def remove_session(session_id: str):
    await delete_session(session_id)
    return {"ok": True}


@app.delete("/sessions")
async def remove_all():
    await clear_all()
    return {"ok": True}


@app.post("/chat")
async def chat(req: ChatRequest):
    """Non-streaming fallback."""
    sid = req.session_id or str(uuid.uuid4())
    hist = await load_history(sid)
    await save_message(sid, "user", req.message)
    answer, steps = "", []
    async for ev in run_agent(req.message, hist):
        if ev["type"] == "token":
            answer += ev["content"]
        else:
            steps.append(ev)
    await save_message(sid, "assistant", answer)
    return {"session_id": sid, "answer": answer, "steps": steps}


@app.websocket("/ws/chat")
async def ws_chat(ws: WebSocket):
    if settings.sarthi_token and ws.query_params.get("token") != settings.sarthi_token:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        while True:
            data = json.loads(await ws.receive_text())
            prompt = (data.get("content") or "").strip()
            if not prompt:
                continue
            mode = data.get("mode") or "text"
            lang = data.get("lang") or "en"
            name = data.get("name") or ""
            learn = bool(data.get("learn", True))
            sid = data.get("session_id") or str(uuid.uuid4())
            hist = await load_history(sid)
            await save_message(sid, "user", prompt)
            await ws.send_json({"type": "start", "session_id": sid})
            answer = ""
            try:
                async for ev in run_agent(prompt, hist, mode, lang, name, learn):
                    if ev["type"] == "token":
                        answer += ev["content"]
                    await ws.send_json(ev)
                await save_message(sid, "assistant", answer)
                await ws.send_json({"type": "done", "session_id": sid})
                if learn:
                    asyncio.create_task(auto_learn(prompt, answer))
            except Exception as e:
                await ws.send_json({"type": "error", "message": str(e)})
    except WebSocketDisconnect:
        pass


# ---------------- memory / learning API ----------------
class MemoryIn(BaseModel):
    text: str


class FeedbackIn(BaseModel):
    rating: str  # up | down
    question: str = ""
    answer: str = ""
    note: str = ""


@app.get("/memory")
async def get_memory():
    return {"facts": memory.list_facts(), "skills": memory.list_skills()}


@app.post("/memory")
async def post_memory(m: MemoryIn):
    return memory.add_fact(m.text, "fact") or {"ok": False}


@app.delete("/memory/{fact_id}")
async def del_memory(fact_id: str):
    memory.delete_fact(fact_id)
    return {"ok": True}


@app.delete("/skills/{name}")
async def del_skill(name: str):
    memory.delete_skill(name)
    return {"ok": True}


@app.post("/feedback")
async def feedback(f: FeedbackIn):
    if f.rating == "down":
        lesson = (
            f"Lesson: for a request like '{f.question[:100]}', the reply '{f.answer[:120]}' "
            f"was not good. User said: {f.note or 'not helpful'}. Do better next time."
        )
        memory.add_fact(lesson, "lesson")
    return {"ok": True}


# ---------------- device data / YouTube ----------------
class PhoneSync(BaseModel):
    usage_today: list[dict] | None = None
    usage_week: list[dict] | None = None
    notifications: list[dict] | None = None
    calls: list[dict] | None = None
    contacts: list[dict] | None = None


class MacSamples(BaseModel):
    samples: list[dict]


@app.post("/sync/phone")
async def sync_phone(p: PhoneSync):
    devicedata.save_phone(p.model_dump(exclude_none=True))
    return {"ok": True}


@app.post("/usage/mac")
async def usage_mac(s: MacSamples):
    devicedata.add_mac_samples(s.samples)
    return {"ok": True}


@app.get("/youtube")
async def youtube(q: str):
    def _search():
        try:
            import yt_dlp
            opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch1:{q}", download=False)
            e = (info.get("entries") or [None])[0]
            if e and e.get("id"):
                return e["id"], e.get("title") or q
        except Exception:
            pass
        try:
            from ddgs import DDGS
            for v in DDGS(timeout=8).videos(q, max_results=5):
                url = v.get("content") or ""
                if "youtube.com/watch?v=" in url:
                    return url.split("watch?v=")[1].split("&")[0], v.get("title") or q
        except Exception:
            pass
        return None

    found = await asyncio.to_thread(_search)
    if not found:
        raise HTTPException(404, "no video found")
    vid, title = found
    return {"url": f"https://www.youtube.com/watch?v={vid}", "title": title, "id": vid}


# ---------------- open things on THIS Mac (desktop app instead of Chrome) ----------------
class MacOpen(BaseModel):
    url: str
    app: str = ""


@app.post("/mac/open")
async def mac_open(b: MacOpen):
    import re
    import subprocess
    import sys

    if sys.platform != "darwin":
        raise HTTPException(400, "backend is not running on a Mac")
    if not b.url.startswith(("http://", "https://")):
        raise HTTPException(400, "bad url")
    name = b.app.strip()
    if name and not re.fullmatch(r"[\w .&'-]{1,40}", name):
        raise HTTPException(400, "bad app name")
    if name:
        r = subprocess.run(["open", "-a", name, b.url], capture_output=True)
        if r.returncode == 0:
            return {"ok": True, "via": name}
    subprocess.run(["open", b.url])
    return {"ok": True, "via": "default browser"}


# ---------------- contacts / Mac reminders / Mac WhatsApp ----------------
@app.get("/contacts")
async def contacts():
    return devicedata.get_phone().get("contacts", [])


class MacRemind(BaseModel):
    secs: int
    label: str = "Reminder"


@app.post("/mac/remind")
async def mac_remind(b: MacRemind):
    import subprocess
    import sys

    if sys.platform != "darwin":
        raise HTTPException(400, "backend is not running on a Mac")
    secs = max(5, min(b.secs, 60 * 60 * 24 * 30))
    label = (b.label.replace("\\", " ").replace('"', "'")[:120]) or "Reminder"
    script = (
        'tell application "Reminders"\n'
        f"set d to (current date) + {secs}\n"
        f'make new reminder with properties {{name:"{label}", remind me date:d}}\n'
        "end tell"
    )
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        raise HTTPException(500, (r.stderr or "Reminders failed").strip()[:200])
    return {"ok": True}


class MacWhatsapp(BaseModel):
    phone: str
    text: str = ""


@app.post("/mac/whatsapp")
async def mac_whatsapp(b: MacWhatsapp):
    import re
    import subprocess
    import sys
    from urllib.parse import quote

    if sys.platform != "darwin":
        raise HTTPException(400, "backend is not running on a Mac")
    phone = re.sub(r"\D", "", b.phone)
    if len(phone) < 8:
        raise HTTPException(400, "bad phone number")
    subprocess.run(["open", f"whatsapp://send?phone={phone}&text={quote(b.text)}"])
    if b.text:
        await asyncio.sleep(3.0)  # let WhatsApp open the chat, then press Return to send
        subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 36'],
                       capture_output=True, timeout=10)
    return {"ok": True}
