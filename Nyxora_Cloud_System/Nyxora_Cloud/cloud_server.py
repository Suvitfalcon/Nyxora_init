"""Nyxora Cloud — centralized log collector and admin console.

Architecture
------------
    [ Nyxora agent on a device ]  --HTTPS/JSON-->  [ Nyxora Cloud (this service) ]  <--  [ Admin website ]
          sends MASKED logs                 central SQLite database                 views all devices' logs

Each Nyxora device pushes only MASKED finding/activity metadata — secret type, source,
location, a one-way fingerprint and timestamps. Raw secret values never leave the device and
are never stored here. Devices authenticate with a shared ingest key; the admin logs in with a
username + password to view every connected device.

Run:   python cloud_server.py            (first run prints the admin password + ingest key)
Stdlib only — no pip install needed. Data lives in nyxora_cloud.db next to this file.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "nyxora_cloud.db"
CONFIG_PATH = ROOT / "cloud_config.json"
CREDS_PATH = ROOT / "CLOUD_CREDENTIALS.txt"
PORT = int(os.environ.get("NYXORA_CLOUD_PORT", "8900"))

LOG_FIELDS = ("kind", "source", "resource", "name", "severity", "line", "status",
              "fingerprint", "action", "ts")


def _pbkdf2(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000).hex()


def load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    # First run: generate admin credentials and an ingest key.
    password = secrets.token_urlsafe(9)
    salt = secrets.token_hex(16)
    cfg = {
        "admin_user": "admin",
        "admin_salt": salt,
        "admin_pass_hash": _pbkdf2(password, salt),
        "ingest_key": secrets.token_urlsafe(24),
        "session_hours": 12,
    }
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    lines = [
        "Nyxora Cloud — credentials (keep this safe)",
        "===========================================",
        f"Admin console login:  user = admin   password = {password}",
        f"Device ingest key:    {cfg['ingest_key']}",
        "",
        "Put the ingest key (and this server's URL) in each Nyxora device's cloud.json.",
        "You can change the admin password by deleting cloud_config.json and restarting",
        "(a new password will be generated).",
    ]
    CREDS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print("-" * 52)
    return cfg


CONFIG = load_config()
_SESSIONS: dict[str, float] = {}
_SESS_LOCK = threading.Lock()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS devices(
            device_id TEXT PRIMARY KEY, name TEXT, first_seen REAL, last_seen REAL, logs_count INTEGER DEFAULT 0)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT, kind TEXT, source TEXT,
            resource TEXT, name TEXT, severity TEXT, line INTEGER, status TEXT,
            fingerprint TEXT, action TEXT, ts REAL, received REAL)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_logs_device ON logs(device_id, id)")


def new_session() -> str:
    token = secrets.token_urlsafe(32)
    with _SESS_LOCK:
        _SESSIONS[token] = time.time() + CONFIG.get("session_hours", 12) * 3600
    return token


def valid_session(token: str) -> bool:
    with _SESS_LOCK:
        exp = _SESSIONS.get(token)
        if not exp:
            return False
        if exp < time.time():
            _SESSIONS.pop(token, None)
            return False
        return True


ASSETS = {
    "/": ("admin.html", "text/html; charset=utf-8"),
    "/admin.html": ("admin.html", "text/html; charset=utf-8"),
    "/admin.css": ("admin.css", "text/css; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "NyxoraCloud"
    sys_version = ""

    def log_message(self, *_):
        pass

    def send_json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def read_json(self, limit=2_000_000):
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= limit:
            return None
        try:
            return json.loads(self.rfile.read(length))
        except Exception:
            return None

    def admin_token(self):
        h = self.headers.get("Authorization", "")
        return h[7:] if h.startswith("Bearer ") else ""

    # ---------- GET ----------
    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/api/admin/devices":
            if not valid_session(self.admin_token()):
                return self.send_json(401, {"error": "Not authorized."})
            with db() as conn:
                rows = conn.execute("SELECT * FROM devices ORDER BY last_seen DESC").fetchall()
            return self.send_json(200, {"devices": [dict(r) for r in rows]})
        if route == "/api/admin/logs":
            if not valid_session(self.admin_token()):
                return self.send_json(401, {"error": "Not authorized."})
            q = parse_qs(urlsplit(self.path).query)
            device = (q.get("device") or [""])[0]
            try:
                limit = min(int((q.get("limit") or ["200"])[0]), 1000)
            except ValueError:
                limit = 200
            with db() as conn:
                if device:
                    rows = conn.execute("SELECT * FROM logs WHERE device_id=? ORDER BY id DESC LIMIT ?",
                                        (device, limit)).fetchall()
                else:
                    rows = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return self.send_json(200, {"logs": [dict(r) for r in rows]})
        if route == "/api/admin/stats":
            if not valid_session(self.admin_token()):
                return self.send_json(401, {"error": "Not authorized."})
            with db() as conn:
                d = conn.execute("SELECT COUNT(*) c FROM devices").fetchone()["c"]
                l = conn.execute("SELECT COUNT(*) c FROM logs").fetchone()["c"]
                crit = conn.execute("SELECT COUNT(*) c FROM logs WHERE severity='critical'").fetchone()["c"]
                online = conn.execute("SELECT COUNT(*) c FROM devices WHERE last_seen > ?",
                                      (time.time() - 120,)).fetchone()["c"]
            return self.send_json(200, {"devices": d, "logs": l, "critical": crit, "online": online})
        # static admin site
        asset = ASSETS.get(route)
        if not asset:
            return self.send_json(404, {"error": "Not found."})
        path = ROOT / "web" / asset[0]
        if not path.exists():
            return self.send_json(404, {"error": "Not found."})
        self.send_response(200)
        self.send_header("Content-Type", asset[1])
        body = path.read_bytes()
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    # ---------- POST ----------
    def do_POST(self):
        route = urlsplit(self.path).path

        if route == "/api/admin/login":
            body = self.read_json() or {}
            user = str(body.get("username", ""))
            pw = str(body.get("password", ""))
            ok = (secrets.compare_digest(user, CONFIG["admin_user"]) and
                  secrets.compare_digest(_pbkdf2(pw, CONFIG["admin_salt"]), CONFIG["admin_pass_hash"]))
            time.sleep(0.3)  # slow brute force
            if not ok:
                return self.send_json(401, {"error": "Invalid username or password."})
            return self.send_json(200, {"token": new_session()})

        # device endpoints — authenticated by the shared ingest key
        key = self.headers.get("X-Ingest-Key", "")
        if route in ("/api/register", "/api/ingest"):
            if not secrets.compare_digest(key, CONFIG["ingest_key"]):
                return self.send_json(401, {"error": "Bad ingest key."})

        if route == "/api/register":
            body = self.read_json() or {}
            did = str(body.get("device_id", ""))[:80]
            name = str(body.get("name", ""))[:120] or did
            if not did:
                return self.send_json(400, {"error": "device_id required."})
            now = time.time()
            with db() as conn:
                conn.execute("""INSERT INTO devices(device_id,name,first_seen,last_seen) VALUES(?,?,?,?)
                    ON CONFLICT(device_id) DO UPDATE SET name=excluded.name, last_seen=excluded.last_seen""",
                             (did, name, now, now))
            return self.send_json(200, {"ok": True})

        if route == "/api/ingest":
            body = self.read_json() or {}
            did = str(body.get("device_id", ""))[:80]
            logs = body.get("logs")
            if not did or not isinstance(logs, list):
                return self.send_json(400, {"error": "device_id and logs[] required."})
            now = time.time()
            rows = []
            for item in logs[:500]:
                if not isinstance(item, dict):
                    continue
                line = item.get("line")
                rows.append((did, str(item.get("kind", "finding"))[:20], str(item.get("source", ""))[:30],
                             str(item.get("resource", ""))[:300], str(item.get("name", ""))[:120],
                             str(item.get("severity", ""))[:20], int(line) if isinstance(line, int) else None,
                             str(item.get("status", ""))[:20], str(item.get("fingerprint", ""))[:64],
                             str(item.get("action", ""))[:40],
                             float(item.get("ts")) if isinstance(item.get("ts"), (int, float)) else now, now))
            with db() as conn:
                conn.executemany("""INSERT INTO logs(device_id,kind,source,resource,name,severity,line,status,
                    fingerprint,action,ts,received) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
                conn.execute("""INSERT INTO devices(device_id,name,first_seen,last_seen,logs_count)
                    VALUES(?,?,?,?,?) ON CONFLICT(device_id) DO UPDATE SET last_seen=?, logs_count=logs_count+?""",
                             (did, did, now, now, len(rows), now, len(rows)))
            return self.send_json(200, {"ok": True, "stored": len(rows)})

        return self.send_json(404, {"error": "Not found."})


def main():
    init_db()
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    httpd.daemon_threads = True
    print(f"Nyxora Cloud listening on http://0.0.0.0:{PORT}  (admin console at /)")
    print("Devices push masked logs to /api/ingest ; the admin signs in at / .")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Nyxora Cloud.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
