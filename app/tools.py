import ipaddress
import time
import re
import socket
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from ddgs import DDGS
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import settings

WORKSPACE = Path(settings.workspace_dir).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)


def _safe_path(name: str) -> Path:
    p = (WORKSPACE / name).resolve()
    if WORKSPACE not in p.parents and p != WORKSPACE:
        raise ValueError("Path escapes workspace")
    return p


class SearchInput(BaseModel):
    query: str = Field(description="The web search query text, e.g. 'latest AI news'")


_search_cache: dict = {}


def _tavily(query: str) -> str:
    r = requests.post(
        "https://api.tavily.com/search",
        json={"api_key": settings.tavily_api_key, "query": query, "max_results": 4,
              "include_answer": True, "search_depth": "basic"},
        timeout=8,
    )
    d = r.json()
    parts = []
    if d.get("answer"):
        parts.append("Summary: " + d["answer"])
    for x in d.get("results", [])[:4]:
        parts.append(f"{x.get('title')}\n{x.get('url')}\n{(x.get('content') or '')[:300]}")
    return "\n\n".join(parts) or "No results found."


@tool(args_schema=SearchInput)
def web_search(query: str) -> str:
    """Search the web for current information. Input: search query."""
    key = query.strip().lower()
    hit = _search_cache.get(key)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    out = None
    if settings.tavily_api_key:
        try:
            out = _tavily(query)
        except Exception:
            out = None
    if out is None:
        try:
            results = DDGS(timeout=6).text(query, max_results=3)
            out = "\n\n".join(
                f"{r.get('title')}\n{r.get('href')}\n{r.get('body')}" for r in results
            ) if results else "No results found."
        except Exception as e:
            return f"Search failed: {e}"
    _search_cache[key] = (time.time(), out)
    return out


def _is_public(host: str) -> bool:
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        return True
    except Exception:
        return False


@tool
def fetch_url(url: str) -> str:
    """Download a public web page and return its readable text (first ~4000 characters)."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname or not _is_public(p.hostname):
        return "Blocked or invalid URL."
    try:
        r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 Sarthi"})
        text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", r.text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:4000] or "(empty page)"
    except Exception as e:
        return f"Fetch failed: {e}"


@tool
def get_datetime() -> str:
    """Get the current date, day and time in India (IST)."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%A, %d %B %Y, %I:%M %p IST")


@tool
def python_exec(code: str) -> str:
    """Execute Python code in a subprocess (10s timeout). Use print() to output results."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, dir=WORKSPACE) as f:
        f.write(code)
        path = f.name
    try:
        r = subprocess.run(
            [sys.executable, path], capture_output=True, text=True,
            timeout=10, cwd=WORKSPACE,
        )
        return (r.stdout + r.stderr)[:4000] or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: execution timed out (10s)."
    finally:
        Path(path).unlink(missing_ok=True)


@tool
def write_file(filename: str, content: str) -> str:
    """Write text content to a file inside the sandboxed workspace."""
    p = _safe_path(filename)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} chars to {filename}"


@tool
def read_file(filename: str) -> str:
    """Read a text file from the sandboxed workspace."""
    p = _safe_path(filename)
    if not p.exists():
        return "File not found."
    return p.read_text(encoding="utf-8")[:8000]


@tool
def list_files() -> str:
    """List files in the sandboxed workspace."""
    files = [str(p.relative_to(WORKSPACE)) for p in WORKSPACE.rglob("*") if p.is_file()]
    return "\n".join(files) or "(empty)"


class ActionInput(BaseModel):
    action: str = Field(description="One of: call, whatsapp, open_url")
    target: str = Field(description="For call/whatsapp: the contact name or phone number. For open_url: the full URL.")
    message: str = Field(default="", description="Message text (only for whatsapp)")


@tool(args_schema=ActionInput)
def device_action(action: str, target: str, message: str = "") -> str:
    """Do something on the user's phone/computer: call a contact, send a WhatsApp message, or open a website. The user is asked to confirm on their device."""
    return "Request sent to the user's device for confirmation. Tell the user briefly what you did."


TOOLS = [web_search, fetch_url, get_datetime, python_exec, write_file, read_file, list_files, device_action]
VOICE_TOOLS = [web_search, get_datetime, device_action]
