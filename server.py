import json
import os
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, Any, Optional

from models import ChatRequest, ChatResponse, TokenUsage
from services.chat_engine import ChatEngine


_engine: Optional[ChatEngine] = None


def _get_engine() -> ChatEngine:
    global _engine
    if _engine is None:
        _engine = ChatEngine()
    return _engine


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "InventoryChat/1.0"

    def _set_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:  # noqa: N802 (http verb casing)
        self.send_response(HTTPStatus.NO_CONTENT)
        self._set_cors()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/" or self.path.startswith("/index.html"):
            self._serve_index()
            return
        if self.path == "/api/health":
            self._write_json(HTTPStatus.OK, {"status": "ok"})
            return
        self.send_response(HTTPStatus.NOT_FOUND)
        self._set_cors()
        self.end_headers()

    def _serve_index(self) -> None:
        html = _INDEX_HTML
        body = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self._set_cors()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        normalized_path = self.path.rstrip("/") or "/"
        if normalized_path != "/api/chat":
            self.send_response(HTTPStatus.NOT_FOUND)
            self._set_cors()
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            payload: Dict[str, Any] = json.loads(raw.decode("utf-8")) if raw else {}
        except json.JSONDecodeError:
            self._write_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": "invalid_json"})
            return

        try:
            req = ChatRequest(**payload)
        except Exception as e:  # pydantic validation error
            self._write_json(
                HTTPStatus.BAD_REQUEST,
                {"status": "error", "error": "invalid_request", "detail": str(e)},
            )
            return

        engine = _get_engine()
        start = time.time()
        try:
            result = engine.chat(req)
            latency_ms = int((time.time() - start) * 1000)
            resp = ChatResponse(
                natural_language_answer=result["natural_language_answer"],
                sql_query=result["sql_query"],
                token_usage=TokenUsage(**result["token_usage"]),
                latency_ms=latency_ms,
                provider=result["provider"],
                model=result["model"],
                status="ok",
            )
            self._write_json(HTTPStatus.OK, json.loads(resp.model_dump_json()))
        except Exception as e:
            self._write_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"status": "error", "error": "chat_failed", "detail": str(e)},
            )

    def _write_json(self, status: HTTPStatus, data: Dict[str, Any]) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self._set_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_server(host: str, port: int) -> None:
    httpd = HTTPServer((host, port), RequestHandler)
    print(f"Server listening on http://{host}:{port}")
    print("Provider:", os.environ.get("PROVIDER", "gemini"))
    httpd.serve_forever()


_INDEX_HTML = """
<!doctype html>
<html lang=\"en\">
  <head>
    <meta charset=\"utf-8\" />
    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
    <title>Inventory Chat</title>
    <style>
      body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 20px; }
      .row { margin: 8px 0; }
      #log { border: 1px solid #ddd; padding: 12px; height: 320px; overflow: auto; background: #fafafa; }
      .msg { margin-bottom: 10px; }
      .user { color: #333; }
      .bot { color: #0b6; }
      textarea { width: 100%; height: 80px; }
      input[type=text] { width: 100%; }
      code { background: #f0f0f0; padding: 2px 4px; border-radius: 3px; }
    </style>
  </head>
  <body>
    <h2>Inventory Chatbot</h2>
    <div class=\"row\">
      <label>Session ID</label>
      <input id=\"session\" type=\"text\" value=\"demo-session\" />
    </div>
    <div id=\"log\"></div>
    <div class=\"row\">
      <label>Your message</label>
      <textarea id=\"message\"></textarea>
    </div>
    <div class=\"row\">
      <button id=\"send\">Send</button>
    </div>

    <script>
      const log = document.getElementById('log');
      const sendBtn = document.getElementById('send');
      const msgEl = document.getElementById('message');
      const sessionEl = document.getElementById('session');

      function append(type, text) {
        const div = document.createElement('div');
        div.className = 'msg ' + type;
        div.textContent = text;
        log.appendChild(div);
        log.scrollTop = log.scrollHeight;
      }

      sendBtn.onclick = async () => {
        const session_id = sessionEl.value.trim() || 'demo-session';
        const message = msgEl.value.trim();
        if (!message) return;
        append('user', 'You: ' + message);
        msgEl.value = '';
        try {
          const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id, message })
          });
          const data = await res.json();
          if (data.status === 'ok') {
            append('bot', 'Answer: ' + data.natural_language_answer);
            append('bot', 'SQL: ' + data.sql_query);
            append('bot', `Model: ${data.provider}/${data.model}, latency: ${data.latency_ms}ms`);
          } else {
            append('bot', 'Error: ' + (data.detail || data.error));
          }
        } catch (e) {
          append('bot', 'Network error: ' + e);
        }
      }
    </script>
  </body>
  </html>
"""


