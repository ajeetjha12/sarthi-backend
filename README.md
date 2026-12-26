# Sarthi Backend

The brain of **Sarthi**, a voice-first AI assistant that understands Hindi, English and Hinglish and actually does things (calls, WhatsApp, alarms, images, web search).

This repo is the FastAPI + LangGraph backend. The Flutter app lives in [sarthi-app](https://github.com/ajeetjha12/sarthi-app).

## What it does
- ReAct agent (LangGraph) running on Groq LLMs, with tools for web search, reminders, memory and device actions
- Streams replies over WebSocket (`/ws/chat`) so the app can start speaking early
- Instant routing for common commands, so simple actions skip the LLM wait
- Learns user preferences over time (thumbs up/down feedback)
- Text-to-speech and image generation endpoints
- Token auth and rate limits

## Tech stack
| Area | Tools |
|---|---|
| API | FastAPI, Uvicorn, WebSocket |
| Agent | LangGraph (ReAct), Groq (`openai/gpt-oss-120b`, fast model `openai/gpt-oss-20b`) |
| Storage | MongoDB Atlas (falls back to a local JSON file when `MONGO_URL` is not set) |
| Hosting | Render (free web service) + UptimeRobot keep-alive |

## Run locally
```bash
cp .env.example .env        # then fill in your own values
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Environment variables:

| Name | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq API key |
| `GROQ_MODEL` | Main model, e.g. `openai/gpt-oss-120b` |
| `GROQ_FAST_MODEL` | Fast model, e.g. `openai/gpt-oss-20b` |
| `MONGO_URL` | MongoDB connection string (optional) |
| `SARTHI_TOKEN` | Access token the app must send (`x-token` header or `?token=`) |

`GET /health` is open (no token) and returns `{"status":"ok","agent":"Sarthi"}`.

## Deploy on Render
1. Create a **Web Service** from this repo (Python 3).
2. Build command: `pip install -r requirements.txt`
3. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Add the environment variables above (plus `PYTHON_VERSION=3.12.3`).
5. Free instances sleep after 15 minutes. Point an UptimeRobot HTTP monitor at `/health` (every 5 minutes) to keep it awake.

Secrets live only in environment variables. Nothing sensitive is committed.

## Screenshots
Add your screenshots to `docs/` and link them here.

---
Built by [Ajeet Kumar](https://github.com/ajeetjha12)
