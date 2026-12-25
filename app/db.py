"""Chat storage. Uses MongoDB if reachable, otherwise a local JSON file (data/chats.json)."""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from motor.motor_asyncio import AsyncIOMotorClient

from app.config import settings

_client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=1500)
_db = _client[settings.mongo_db]
_use_mongo: bool | None = None

_FILE = Path("data/chats.json")
_FILE.parent.mkdir(parents=True, exist_ok=True)
_lock = asyncio.Lock()


async def _mongo_ok() -> bool:
    global _use_mongo
    if _use_mongo is None:
        try:
            await asyncio.wait_for(_client.admin.command("ping"), 2)
            _use_mongo = True
        except Exception:
            _use_mongo = False
    return _use_mongo


def _read() -> dict:
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write(data: dict) -> None:
    _FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def save_message(session_id: str, role: str, content: str) -> None:
    if await _mongo_ok():
        try:
            await _db.messages.insert_one({
                "session_id": session_id, "role": role, "content": content,
                "ts": datetime.now(timezone.utc),
            })
            return
        except Exception:
            pass
    async with _lock:
        data = _read()
        s = data.setdefault(session_id, {"title": "New chat", "ts": _now(), "messages": []})
        if s["title"] == "New chat" and role == "user":
            s["title"] = content[:60]
        s["messages"].append({"role": role, "content": content, "ts": _now()})
        s["ts"] = _now()
        _write(data)


async def load_history(session_id: str, limit: int = 20) -> list[dict]:
    if await _mongo_ok():
        try:
            cur = _db.messages.find({"session_id": session_id}, {"_id": 0, "role": 1, "content": 1}) \
                .sort("ts", -1).limit(limit)
            return list(reversed(await cur.to_list(limit)))
        except Exception:
            pass
    data = _read()
    msgs = data.get(session_id, {}).get("messages", [])[-limit:]
    return [{"role": m["role"], "content": m["content"]} for m in msgs]


async def list_sessions(limit: int = 50) -> list[dict]:
    if await _mongo_ok():
        try:
            pipeline = [
                {"$sort": {"ts": 1}},
                {"$group": {"_id": "$session_id", "first": {"$first": "$content"},
                            "last": {"$last": "$content"}, "ts": {"$last": "$ts"}}},
                {"$sort": {"ts": -1}}, {"$limit": limit},
            ]
            rows = await _db.messages.aggregate(pipeline).to_list(limit)
            return [{"session_id": r["_id"], "title": r["first"][:60],
                     "preview": r["last"][:80], "ts": r["ts"].isoformat()} for r in rows]
        except Exception:
            pass
    data = _read()
    out = []
    for sid, s in data.items():
        msgs = s.get("messages", [])
        out.append({"session_id": sid, "title": s.get("title", "Chat"),
                    "preview": (msgs[-1]["content"][:80] if msgs else ""), "ts": s.get("ts", "")})
    out.sort(key=lambda x: x["ts"], reverse=True)
    return out[:limit]


async def delete_session(session_id: str) -> None:
    if await _mongo_ok():
        try:
            await _db.messages.delete_many({"session_id": session_id})
        except Exception:
            pass
    async with _lock:
        data = _read()
        if session_id in data:
            del data[session_id]
            _write(data)


async def clear_all() -> None:
    if await _mongo_ok():
        try:
            await _db.messages.delete_many({})
        except Exception:
            pass
    async with _lock:
        _write({})
