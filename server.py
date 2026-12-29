#!/usr/bin/env python3
# server.py — KHYRIA Nocturne backend. Zero-dependency HTTP server (Termux-safe).
# Run: python server.py
# Routes:
#   GET  /                 → {"ok":true}
#   GET  /api/health       → {"ok":true,"tl_ready":bool}
#   POST /api/worker/step  → one classified scan result

import json, os, random, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import GoogleChecker, InstagramChecker, pk_to_year

google = GoogleChecker()
insta = InstagramChecker()
_step_lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, code: int, body: dict):
        payload = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        if self.path == "/" or self.path == "":
            return self._json(200, {"ok": True, "service": "khyria-nocturne-backend"})
        if self.path.startswith("/api/health"):
            return self._json(200, {"ok": True, "tl_ready": google.ensure_tl(attempts=1)})
        return self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if not self.path.startswith("/api/worker/step"):
            return self._json(404, {"ok": False, "error": "not found"})

        # drain body (browser sends {})
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length:
                self.rfile.read(length)
        except Exception:
            pass

        if not google.ensure_tl(attempts=2):
            return self._json(200, {"kind": "idle", "email": "", "reason": "tl_not_ready"})

        with _step_lock:
            user_id = random.randint(2500000000, 21254029834)
            user_data = insta.get_user_data(user_id)
            if not user_data:
                return self._json(200, {"kind": "idle", "email": "", "reason": "no_user"})

            username = user_data.get("username")
            if not username:
                return self._json(200, {"kind": "idle", "email": "", "reason": "no_username"})

            email = f"{username}@gmail.com"

            if not insta.check_email(email):
                return self._json(200, {"kind": "bad", "email": email})

            g = google.check_availability(email)
            if g != "good":
                return self._json(200, {"kind": "good", "email": email})

            return self._json(200, {
                "kind": "hit",
                "email": email,
                "username": username,
                "name": user_data.get("full_name", "") or "",
                "followers": user_data.get("follower_count") or 0,
                "posts": user_data.get("media_count") or 0,
                "year": pk_to_year(user_data.get("pk", 0)),
                "domain": "gmail.com",
            })

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"khyria backend on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()