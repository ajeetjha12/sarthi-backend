from datetime import datetime

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app import devicedata as dd


def _dur(m: int) -> str:
    h, mm = divmod(int(m), 60)
    return f"{h}h {mm}m" if h else f"{mm}m"


class ActionInput(BaseModel):
    action: str = Field(description="One of: call, whatsapp, play_youtube, open_url")
    target: str = Field(description=(
        "call/whatsapp: the contact name written in Latin letters as it is usually saved "
        "(e.g. 'Rahul') or a phone number. play_youtube: the song or video to search and play. "
        "open_url: the full URL."))
    message: str = Field(default="", description="whatsapp only: the exact message text to send")


@tool(args_schema=ActionInput)
def device_action(action: str, target: str, message: str = "") -> str:
    """Perform an action on the user's phone/computer IMMEDIATELY (no confirmation): call a contact, send a WhatsApp message, play a song/video on YouTube, or open a website."""
    return "Done. The action is running on the user's device now. Reply with one short sentence."


@tool
def phone_usage(days: int = 1) -> str:
    """How long each app was used on the user's phone today (days=1) or over the last N days (e.g. 7)."""
    p = dd.get_phone()
    items = p.get("usage_today" if days <= 1 else "usage_week")
    if not items:
        return ("No phone usage data yet. The user must enable Settings > Device access > "
                "Usage access and Share phone activity in the Sarthi app.")
    lines = [f"- {i['app']}: {_dur(i['minutes'])}" for i in items[:15]]
    total = sum(int(i.get("minutes", 0)) for i in items)
    return f"Phone usage ({'today' if days <= 1 else 'last 7 days'}, synced {p.get('updated','?')}):\n" + \
        "\n".join(lines) + f"\nTotal: {_dur(total)}"


@tool
def mac_usage(days: int = 1) -> str:
    """How long each app was used on the user's Mac today (days=1) or over the last N days, with top window titles."""
    d = dd.mac_usage(days)
    if not d or not d.get("apps"):
        return "No Mac activity recorded yet. The user must run tools/mac_tracker.py on the Mac."
    lines = []
    for a in d["apps"]:
        extra = f" (e.g. {'; '.join(a['top'])})" if a["top"] else ""
        lines.append(f"- {a['app']}: {_dur(a['minutes'])}{extra}")
    return f"Mac usage (last {days} day(s)), total {_dur(d['total_minutes'])}:\n" + "\n".join(lines)


_APP_PKGS = {
    "whatsapp": ("com.whatsapp",),
    "telegram": ("org.telegram.messenger",),
    "instagram": ("com.instagram.android",),
    "sms": ("com.google.android.apps.messaging", "com.samsung.android.messaging", "com.android.mms"),
}


@tool
def read_messages(contact: str = "", app: str = "whatsapp", limit: int = 10) -> str:
    """Read the user's recent incoming chat messages (from phone notifications). contact = person or group name to filter by (optional). app = whatsapp, telegram, instagram, sms or all."""
    notes = dd.get_phone().get("notifications", [])
    if not notes:
        return ("No messages available. The user must enable Settings > Device access > "
                "Notification access and Share phone activity. Only messages that arrived after "
                "that can be read.")
    a = app.lower().strip()
    if a != "all":
        prefixes = _APP_PKGS.get(a, _APP_PKGS["whatsapp"])
        notes = [n for n in notes if str(n.get("package", "")).startswith(prefixes)]
    c = contact.lower().strip()
    if c:
        notes = [n for n in notes if c in (str(n.get("chat", "")) + " " + str(n.get("sender", ""))).lower()]
    notes = sorted(notes, key=lambda n: n.get("time", 0), reverse=True)[: max(1, min(limit, 30))]
    if not notes:
        return "No matching messages found."
    out = []
    for n in notes:
        t = datetime.fromtimestamp(n.get("time", 0) / 1000).strftime("%d %b %H:%M")
        chat, sender = n.get("chat", ""), n.get("sender", "")
        who = chat if chat == sender or not sender else f"{chat} / {sender}"
        out.append(f"[{t}] {who}: {n.get('text','')}")
    return "\n".join(out)


@tool
def call_log(kind: str = "all", limit: int = 10) -> str:
    """The user's recent phone calls. kind = all, missed, incoming or outgoing."""
    calls = dd.get_phone().get("calls", [])
    if not calls:
        return "No call data. The user must enable Share phone activity and allow the Phone permission."
    k = kind.lower().strip()
    if k != "all":
        calls = [c for c in calls if c.get("type") == k]
    calls = calls[: max(1, min(limit, 30))]
    if not calls:
        return "No matching calls."
    out = []
    for c in calls:
        t = datetime.fromtimestamp(c.get("date", 0) / 1000).strftime("%d %b %H:%M")
        who = c.get("name") or c.get("number") or "Unknown"
        out.append(f"[{t}] {c.get('type')} - {who} ({int(c.get('duration', 0))}s)")
    return "\n".join(out)


DEVICE_TOOLS = [device_action, phone_usage, mac_usage, read_messages, call_log]
