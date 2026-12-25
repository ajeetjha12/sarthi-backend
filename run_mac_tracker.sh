#!/bin/bash
# Logs which Mac app/window you use (every 15 s) to the backend.
cd "$(dirname "$0")"
TOKEN=$(grep '^SARTHI_TOKEN=' .env | cut -d= -f2)
SARTHI_URL=http://localhost:8000 SARTHI_TOKEN="$TOKEN" python3 tools/mac_tracker.py
