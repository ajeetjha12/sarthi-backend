#!/usr/bin/env python3
"""Logs which Mac app/window is in front (every 15 s) and sends it to the Sarthi backend.

Run:  SARTHI_URL=http://localhost:8000 SARTHI_TOKEN=yourtoken python3 mac_tracker.py
macOS will ask to let Terminal control "System Events" / use Accessibility: allow it.
"""
import json
import os
import subprocess
import time
import urllib.request

URL = os.environ.get("SARTHI_URL", "http://localhost:8000").rstrip("/")
TOKEN = os.environ.get("SARTHI_TOKEN", "")
INTERVAL = 15
IDLE_LIMIT = 180  # seconds without keyboard/mouse = idle, not counted

SCRIPT = '''
tell application "System Events"
  set p to first application process whose frontmost is true
  set n to name of p
  set t to ""
  try
    set t to name of front window of p
  end try
  return n & "||" & t
end tell
'''


def idle_seconds() -> float:
    try:
        out = subprocess.check_output(["ioreg", "-c", "IOHIDSystem"], text=True)
        for line in out.splitlines():
            if "HIDIdleTime" in line:
                return int(line.split("=")[-1].strip()) / 1e9
    except Exception:
        pass
    return 0.0


def front():
    try:
        out = subprocess.check_output(["osascript", "-e", SCRIPT], text=True, timeout=5).strip()
        app, _, title = out.partition("||")
        return app, title[:120]
    except Exception:
        return None, ""


def post(samples):
    req = urllib.request.Request(
        f"{URL}/usage/mac",
        data=json.dumps({"samples": samples}).encode(),
        headers={"Content-Type": "application/json", "X-Token": TOKEN},
    )
    urllib.request.urlopen(req, timeout=10).read()


def main():
    print(f"Sarthi Mac tracker running -> {URL}  (Ctrl+C to stop)")
    buf = []
    while True:
        if idle_seconds() < IDLE_LIMIT:
            app, title = front()
            if app:
                buf.append({"ts": int(time.time()), "app": app, "title": title, "sec": INTERVAL})
        if len(buf) >= 4:
            try:
                post(buf)
                buf = []
            except Exception as e:
                print("send failed:", e)
                buf = buf[-200:]
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
