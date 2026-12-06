"""Local web server providing a visual chatbox UI and custom Q&A API."""

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any, Dict, List
import uuid

try:
    from .main import RuleBasedChatbot
    from .preprocessor import preprocess
    from .responses import (
        INTENT_RULES,
        delete_custom_rule,
        get_all_rules,
        load_custom_rules_raw,
        save_custom_rule,
    )
except ImportError:
    from main import RuleBasedChatbot
    from preprocessor import preprocess
    from responses import (
        INTENT_RULES,
        delete_custom_rule,
        get_all_rules,
        load_custom_rules_raw,
        save_custom_rule,
    )

STATIC_DIR = Path(__file__).resolve().parent / "static"

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".svg": "image/svg+xml",
}

_SESSIONS: Dict[str, RuleBasedChatbot] = {}


def get_or_create_bot(session_id: str) -> RuleBasedChatbot:
    """Return an existing chatbot session or create a new one."""
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = RuleBasedChatbot()
    return _SESSIONS[session_id]


def reload_all_sessions() -> None:
    """Refresh rules across all active web sessions immediately."""
    active_rules = get_all_rules()
    for bot in _SESSIONS.values():
        bot.reload_rules(active_rules)


def _parse_phrases(raw_phrases: Any) -> List[str]:
    """Accept either a list of strings or a comma/newline-separated string."""
    if isinstance(raw_phrases, list):
        return [str(p).strip() for p in raw_phrases if str(p).strip()]
    if isinstance(raw_phrases, str):
        parts = [part.strip() for chunk in raw_phrases.splitlines() for part in chunk.split(",")]
        return [part for part in parts if part]
    return []


class ChatRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the visual chatbox frontend and JSON chat/rules API."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Suppress noisy per-request stderr logs unless needed."""
        return

    def _send_json(self, status: HTTPStatus, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, filename: str) -> None:
        target = (STATIC_DIR / filename).resolve()
        if not target.is_file() or target.parent != STATIC_DIR.resolve():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        content = target.read_bytes()
        mime_type = _MIME_TYPES.get(target.suffix, "application/octet-stream")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._serve_static("index.html")
        elif path in ("/styles.css", "/app.js"):
            self._serve_static(path.lstrip("/"))
        elif path == "/api/rules":
            self._send_json(
                HTTPStatus.OK,
                {
                    "custom_rules": load_custom_rules_raw(),
                    "builtin_intents": [rule.intent for rule in INTENT_RULES],
                },
            )
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            data = self._read_json_body()
        except (ValueError, UnicodeDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body"})
            return

        session_id = str(data.get("session_id") or uuid.uuid4())

        if path == "/api/reset":
            _SESSIONS[session_id] = RuleBasedChatbot()
            self._send_json(HTTPStatus.OK, {"session_id": session_id, "reset": True})
            return

        if path == "/api/chat":
            message = str(data.get("message", ""))
            bot = get_or_create_bot(session_id)
            cleaned = preprocess(message)
            reply = bot.reply(message)
            self._send_json(
                HTTPStatus.OK,
                {
                    "session_id": session_id,
                    "raw_input": message,
                    "preprocessed": cleaned,
                    "intent": bot.last_intent,
                    "reply": reply,
                    "memory": dict(bot.memory),
                    "fallback_count": bot.fallback_count,
                },
            )
            return

        if path == "/api/rules":
            phrases = _parse_phrases(data.get("phrases") or data.get("question"))
            response = str(data.get("response", ""))
            intent = data.get("intent")
            try:
                saved = save_custom_rule(phrases=phrases, response=response, intent=intent)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            reload_all_sessions()
            self._send_json(
                HTTPStatus.CREATED,
                {"rule": saved, "custom_rules": load_custom_rules_raw()},
            )
            return

        if path == "/api/rules/delete":
            intent = str(data.get("intent", "")).strip()
            if not intent or not delete_custom_rule(intent):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Custom rule not found"})
                return
            reload_all_sessions()
            self._send_json(
                HTTPStatus.OK,
                {"deleted": intent, "custom_rules": load_custom_rules_raw()},
            )
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the local HTTP server for the visual chatbox."""
    server = ThreadingHTTPServer((host, port), ChatRequestHandler)
    print(f"Visual chatbox running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the visual chatbot web UI.")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port)
