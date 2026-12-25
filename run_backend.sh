#!/bin/bash
# Starts the Sarthi backend. First run: creates .env and a password (token).
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  cp .env.example .env
  TOKEN=$(python3 -c 'import secrets;print(secrets.token_urlsafe(24))')
  printf '\nSARTHI_TOKEN=%s\n' "$TOKEN" >> .env
  echo ""
  echo "Created backend/.env"
  echo "1) Open backend/.env and paste your key after GROQ_API_KEY="
  echo "2) Your access token (needed in the app) is:  $TOKEN"
  echo "3) Run ./run_backend.sh again"
  exit 0
fi
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
echo "Access token for the app:"; grep SARTHI_TOKEN .env
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
