"""Stores what Sarthi knows about the user's devices: phone sync data and Mac activity."""
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PHONE = Path("data/phone.json")
_MAC = Path("data/mac_usage.jsonl")
_PHONE.parent.mkdir(parents=True, exist_ok=True)
_lock = threading.Lock()


def _read_phone() -> dict:
    try:
        return json.loads(_PHONE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_phone(payload: dict) -> None:
    with _lock:
        cur = _read_phone()
        cur["updated"] = datetime.now(timezone.utc).isoformat()
        for k in ("usage_today", "usage_week", "calls", "contacts"):
            if k in payload:
                cur[k] = payload[k]
        merged = cur.get("notifications", [])
        seen = {n.get("key") for n in merged}
        for n in payload.get("notifications", []):
            if n.get("key") and n["key"] not in seen:
                merged.append(n)
                seen.add(n["key"])
        merged.sort(key=lambda n: n.get("time", 0))
        cur["notifications"] = merged[-800:]
        _PHONE.write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")


def get_phone() -> dict:
    with _lock:
        return _read_phone()


def add_mac_samples(samples: list[dict]) -> None:
    with _lock:
        with _MAC.open("a", encoding="utf-8") as f:
            for s in samples:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")


def _start_of_day(days: int) -> float:
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return (start - timedelta(days=max(days, 1) - 1)).timestamp()


def mac_usage(days: int = 1) -> dict:
    cutoff = _start_of_day(days)
    totals: dict[str, int] = {}
    titles: dict[str, dict[str, int]] = {}
    try:
        lines = _MAC.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {}
    for ln in lines:
        try:
            s = json.loads(ln)
        except Exception:
            continue
        if s.get("ts", 0) < cutoff:
            continue
        a = s.get("app", "?")
        sec = int(s.get("sec", 15))
        totals[a] = totals.get(a, 0) + sec
        t = (s.get("title") or "").strip()
        if t:
            titles.setdefault(a, {})
            titles[a][t] = titles[a].get(t, 0) + sec
    apps = []
    for a, sec in sorted(totals.items(), key=lambda x: -x[1])[:15]:
        top = sorted(titles.get(a, {}).items(), key=lambda x: -x[1])[:3]
        apps.append({"app": a, "minutes": round(sec / 60), "top": [t for t, _ in top]})
    return {"apps": apps, "total_minutes": round(sum(totals.values()) / 60)}
