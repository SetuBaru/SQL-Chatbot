# Inventory Chatbot (Gemini)

<img width="1587" height="626" alt="Screenshot 2025-10-30 at 21 03 37" src="https://github.com/user-attachments/assets/ed0ada2e-c228-4986-9c32-7af93cc7c0ca" />

Minimal AI chat service answering inventory questions and returning the exact "present query" (SQL). Uses Python stdlib + pydantic only.

## Features
- REST API: `POST /api/chat`
- In-memory sessions by `session_id`
- Provider: Gemini via REST (no external packages)
- JSON response with natural answer, SQL, token usage, latency, provider, model
- Simple web UI at `/`

## Env Vars
- `PROVIDER=gemini`
- `GOOGLE_API_KEY` (or `GEMINI_API_KEY`)
- `MODEL_NAME` (default `gemini-1.5-flash`)
- `HOST` (default `127.0.0.1`)
- `PORT` (default `8000`)

## Run
```bash
export PROVIDER=gemini
export GOOGLE_API_KEY=YOUR_KEY
python3 main.py
```
Open `http://127.0.0.1:8000` for the UI.

### Using .env (auto-loaded)
Create a `.env` in the project root. A starter template is provided as `env.sample`:
```bash
cp env.sample .env
# edit .env and set GOOGLE_API_KEY, etc.
python3 main.py
```

## API
Request:
```json
{
  "session_id": "string",
  "message": "string",
  "context": { }
}
```
Response:
```json
{
  "natural_language_answer": "...",
  "sql_query": "...",
  "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
  "latency_ms": 0,
  "provider": "gemini",
  "model": "gemini-1.5-flash",
  "status": "ok"
}
```

## Notes
- Token usage is a simple estimate (word-count based).
- The system prompt enforces JSON outputs with `answer` and `sql`.


