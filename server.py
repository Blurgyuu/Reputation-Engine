"""Zero-dependency HTTP server for the Clinic Reputation & Social Growth Engine."""

import json
import os
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import ai_engine
import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")


class ReputationHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def _send_json(self, payload: dict | list, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        # Keep console output clean
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/dashboard":
            return self._send_json(
                {
                    "settings": db.get_settings(),
                    "reviews": db.list_reviews(),
                    "overview": db.get_weekly_overview(),
                }
            )
        if parsed.path == "/api/health":
            return self._send_json({"ok": True})
        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json()
        except json.JSONDecodeError:
            return self._send_json({"error": "Invalid JSON"}, HTTPStatus.BAD_REQUEST)

        if parsed.path == "/api/admin/verify":
            pin = str(body.get("pin", "")).strip()
            if pin == ADMIN_PIN:
                return self._send_json({"ok": True})
            return self._send_json({"error": "Invalid admin PIN"}, HTTPStatus.UNAUTHORIZED)

        if parsed.path == "/api/reviews":
            author = str(body.get("author", "")).strip() or "Anonymous Patient"
            rating = max(1, min(5, int(body.get("rating", 5))))
            content = str(body.get("content", "")).strip()
            if not content:
                return self._send_json({"error": "Review text is required"}, HTTPStatus.BAD_REQUEST)

            settings = db.get_settings()
            analysis, engine_used = ai_engine.analyze_review(
                author=author,
                rating=rating,
                content=content,
                clinic_name=settings["clinic_name"],
                tone=settings["tone"],
                gemini_api_key=db.get_raw_gemini_key(),
            )
            record = db.insert_review(
                {
                    "author": author,
                    "rating": rating,
                    "content": content,
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "category": analysis["category"],
                    "issue_area": analysis["issue_area"],
                    "filter_reason": analysis["filter_reason"],
                    "suggested_fix": analysis["suggested_fix"],
                    "ai_reply": analysis["ai_reply"],
                    "reply_status": "posted" if settings["auto_reply"] else "draft",
                }
            )
            return self._send_json(
                {
                    "review": record,
                    "engine_used": engine_used,
                    "overview": db.get_weekly_overview(),
                },
                HTTPStatus.CREATED,
            )

        if parsed.path == "/api/settings":
            updated = db.update_settings(body)
            return self._send_json({"settings": updated})

        if parsed.path.startswith("/api/reviews/") and parsed.path.endswith("/reply"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) == 4 and parts[2].isdigit():
                review_id = int(parts[2])
                ai_reply = str(body.get("ai_reply", "")).strip()
                reply_status = body.get("reply_status")
                if not ai_reply:
                    return self._send_json({"error": "Reply text cannot be empty"}, HTTPStatus.BAD_REQUEST)
                updated = db.update_review_reply(review_id, ai_reply, reply_status)
                if not updated:
                    return self._send_json({"error": "Review not found"}, HTTPStatus.NOT_FOUND)
                return self._send_json({"review": updated, "overview": db.get_weekly_overview()})

        return self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def main() -> None:
    db.init_db()
    server = ThreadingHTTPServer((HOST, PORT), ReputationHandler)
    print(f"Reputation Engine running at http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
