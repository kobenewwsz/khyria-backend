
import json, os, random, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import GoogleChecker, InstagramChecker, Hi2Checker, TelegmailChecker, pk_to_year

google = GoogleChecker()
insta = InstagramChecker()
hi2 = Hi2Checker()
telegmail = TelegmailChecker(insta)
_step_lock = threading.Lock()

_LOWER = "abcdefghijklmnopqrstuvwxyz"
METHODS = ["gmail", "hi2", "telegmail"]


def _random_local() -> str:
    return "".join(random.choice(_LOWER) for _ in range(random.randint(6, 10)))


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

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if not length:
                return {}
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8", "replace"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        if self.path == "/" or self.path == "":
            return self._json(200, {"ok": True, "service": "khyria-nocturne-backend"})
        if self.path.startswith("/api/health"):
            return self._json(200, {
                "ok": True,
                "tl_ready": google.ensure_tl(attempts=1),
                "methods": METHODS,
            })
        return self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/worker/step"):
            return self._json(404, {"ok": False, "error": "not found"})

        body = self._read_body()

        if path.endswith("/hi2"):
            method = "hi2"
        elif path.endswith("/telegmail"):
            method = "telegmail"
        elif path.endswith("/gmail"):
            method = "gmail"
        else:
            method = str(body.get("method") or "gmail").lower()

        if method == "hi2":
            return self._step_hi2()
        if method == "telegmail":
            return self._step_telegmail()
        return self._step_gmail()

    # ── gmail + instagram lookup ──────────────────────────────────────────────
    def _step_gmail(self):
        if not google.ensure_tl(attempts=2):
            return self._json(200, {"kind": "idle", "email": "", "reason": "tl_not_ready", "method": "gmail"})

        with _step_lock:
            user_id = random.randint(2500000000, 21254029834)
            user_data = insta.get_user_data(user_id)
            if not user_data:
                return self._json(200, {"kind": "idle", "email": "", "reason": "no_user", "method": "gmail"})

            username = user_data.get("username")
            if not username:
                return self._json(200, {"kind": "idle", "email": "", "reason": "no_username", "method": "gmail"})

            email = f"{username}@gmail.com"

            if not insta.check_email(email):
                return self._json(200, {"kind": "bad", "email": email, "method": "gmail", "domain": "gmail.com"})

            g = google.check_availability(email)
            if g != "good":
                return self._json(200, {
                    "kind": "good",
                    "email": email,
                    "method": "gmail",
                    "domain": "gmail.com",
                })

            return self._json(200, {
                "kind": "hit",
                "email": email,
                "method": "gmail",
                "username": username,
                "name": user_data.get("full_name", "") or "",
                "followers": user_data.get("follower_count") or 0,
                "posts": user_data.get("media_count") or 0,
                "year": pk_to_year(user_data.get("pk", 0)),
                "domain": "gmail.com",
            })

    # ── hi2.in lookup ─────────────────────────────────────────────────────────
    def _step_hi2(self):
        email = f"{_random_local()}@hi2.in"
        if hi2.check_available(email):
            return self._json(200, {
                "kind": "hit",
                "email": email,
                "method": "hi2",
                "domain": "hi2.in",
            })
        return self._json(200, {
            "kind": "bad",
            "email": email,
            "method": "hi2",
            "domain": "hi2.in",
        })

    # ── telegmail lookup ──────────────────────────────────────────────────────
    def _step_telegmail(self):
        email = f"{_random_local()}@telegmail.com"
        if telegmail.check_available(email):
            return self._json(200, {
                "kind": "hit",
                "email": email,
                "method": "telegmail",
                "domain": "telegmail.com",
            })
        return self._json(200, {
            "kind": "bad",
            "email": email,
            "method": "telegmail",
            "domain": "telegmail.com",
        })

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    print(f"khyria backend on http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()