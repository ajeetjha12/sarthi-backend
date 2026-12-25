"""Sarthi's long-term memory: facts about the user, lessons from corrections, and learned skills."""
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

_FILE = Path("data/memory.json")
_FILE.parent.mkdir(parents=True, exist_ok=True)
_lock = threading.Lock()


def _load() -> dict:
    try:
        d = json.loads(_FILE.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("facts", [])
    d.setdefault("skills", [])
    return d


def _save(d: dict) -> None:
    _FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_fact(text: str, kind: str = "fact"):
    text = text.strip()[:300]
    if len(text) < 3:
        return None
    with _lock:
        d = _load()
        n = _norm(text)
        for f in d["facts"]:
            if _norm(f["text"]) == n:
                return f
        f = {"id": uuid.uuid4().hex[:8], "text": text, "kind": kind, "ts": _now()}
        d["facts"].append(f)
        d["facts"] = d["facts"][-200:]
        _save(d)
        return f


def list_facts() -> list[dict]:
    with _lock:
        return _load()["facts"]


def delete_fact(fact_id: str) -> None:
    with _lock:
        d = _load()
        d["facts"] = [f for f in d["facts"] if f["id"] != fact_id]
        _save(d)


def delete_facts_matching(text: str) -> int:
    key = text.strip().lower()
    if not key:
        return 0
    with _lock:
        d = _load()
        before = len(d["facts"])
        d["facts"] = [f for f in d["facts"] if key not in f["text"].lower()]
        _save(d)
        return before - len(d["facts"])


def add_skill(name: str, instructions: str) -> dict:
    name = name.strip()[:60]
    with _lock:
        d = _load()
        d["skills"] = [s for s in d["skills"] if s["name"].lower() != name.lower()]
        s = {"name": name, "instructions": instructions.strip()[:800], "ts": _now()}
        d["skills"].append(s)
        d["skills"] = d["skills"][-50:]
        _save(d)
        return s


def list_skills() -> list[dict]:
    with _lock:
        return _load()["skills"]


def delete_skill(name: str) -> None:
    with _lock:
        d = _load()
        d["skills"] = [s for s in d["skills"] if s["name"].lower() != name.strip().lower()]
        _save(d)
