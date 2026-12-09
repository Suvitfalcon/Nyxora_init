"""SQLite stores sanitized metadata, never text bodies or matched values."""
from __future__ import annotations
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time
from .scanner import RULE_MAP, sanitize, validate_matches

def data_directory():
    base = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
    path = base / "Nyxora2"
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.chmod(0o700)
    return path

DEFAULTS = {"folders": [], "paused": False, "clipboard": False, "app_activity": False,
            "browser": False, "ide": False, "screen": False, "keystrokes": False, "popups": True,
            "freeze": True, "block_screenshots": False, "retention_days": 7}

class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = directory
        self.lock = threading.RLock()
        self.db = sqlite3.connect(directory / "nyxora.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
          PRAGMA journal_mode=WAL;
          PRAGMA secure_delete=ON;
          CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY,value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS findings (
            id TEXT PRIMARY KEY, document TEXT NOT NULL, source TEXT NOT NULL, resource TEXT NOT NULL,
            rule TEXT NOT NULL, line INTEGER NOT NULL, column_no INTEGER NOT NULL,
            status TEXT NOT NULL, first_seen REAL NOT NULL, last_seen REAL NOT NULL);
          CREATE INDEX IF NOT EXISTS document_idx ON findings(document);
          CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY, time REAL NOT NULL, source TEXT NOT NULL,
            action TEXT NOT NULL, resource TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS counters (key TEXT PRIMARY KEY,value INTEGER NOT NULL);
          CREATE TABLE IF NOT EXISTS clients (source TEXT PRIMARY KEY,last_seen REAL NOT NULL);
        ''')
        if not self.get("fingerprint_key"):
            self.set("fingerprint_key", secrets.token_hex(32))
        self.key = bytes.fromhex(self.get("fingerprint_key"))
        if os.name != "nt":
            (directory / "nyxora.db").chmod(0o600)
        self.prune()

    def get(self, key, default=None):
        with self.lock:
            row = self.db.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
            return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO config VALUES (?,?)", (key, json.dumps(value)))

    def settings(self):
        return {k: self.get(k, v) for k, v in DEFAULTS.items()}

    def digest(self, text):
        return hmac.new(self.key, text.encode(), hashlib.sha256).hexdigest()

    def pair(self, source):
        token = secrets.token_urlsafe(32)
        self.set(source+"_token_hash", hashlib.sha256(token.encode()).hexdigest())
        return token

    def check_token(self, source, token):
        known = self.get(source+"_token_hash", "")
        return bool(known) and hmac.compare_digest(known, hashlib.sha256(token.encode()).hexdigest())

    def revoke(self, source):
        self.set(source+"_token_hash", "")
        with self.lock, self.db:
            self.db.execute("DELETE FROM clients WHERE source=?", (source,))

    def seen(self, source):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO clients VALUES (?,?)", (source, time.time()))

    def event(self, source, action, resource="", count=0):
        with self.lock, self.db:
            self.db.execute("INSERT INTO activity(time,source,action,resource,count) VALUES (?,?,?,?,?)",
                            (time.time(), source, action, sanitize(resource)[:500], count))

    def apply(self, source, resource, context, matches, action="scanned"):
        matches = validate_matches(matches)
        safe_resource = sanitize(resource)[:500]
        document = self.digest(source + "\0" + context)
        now = time.time()
        new_ids = set()
        with self.lock, self.db:
            for m in matches:
                fid = self.digest(document + "\0" + m["rule"] + "\0" + m["fingerprint"] + "\0" + str(m["line"]) + ":" + str(m["column"]))
                new_ids.add(fid)
                self.db.execute('''INSERT INTO findings VALUES (?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen,resource=excluded.resource,
                    status=CASE WHEN findings.status='ignored' THEN 'ignored' ELSE 'open' END''',
                    (fid, document, source, safe_resource, m["rule"], m["line"], m["column"], "open", now, now))
            existing = self.db.execute("SELECT id FROM findings WHERE document=? AND status IN ('open','ignored')", (document,)).fetchall()
            for row in existing:
                if row["id"] not in new_ids:
                    self.db.execute("UPDATE findings SET status='resolved',last_seen=? WHERE id=?", (now, row["id"]))
            key = "demo_scans" if source == "demo" else "scans"
            self.db.execute("INSERT INTO counters VALUES (?,1) ON CONFLICT(key) DO UPDATE SET value=value+1", (key,))
            self.event(source, action, safe_resource, len(matches))
            self.seen(source)
        return len(matches)

    def ignore(self, fid, ignored):
        with self.lock, self.db:
            cur = self.db.execute("UPDATE findings SET status=? WHERE id=? AND status IN ('open','ignored')", ("ignored" if ignored else "open", fid))
        return cur.rowcount > 0

    def unmonitor(self, context):
        document = self.digest("files\0" + context)
        with self.lock, self.db:
            self.db.execute("UPDATE findings SET status='unmonitored' WHERE document=? AND status='open'", (document,))

    def snapshot(self):
        with self.lock:
            rows = self.db.execute("SELECT * FROM findings ORDER BY last_seen DESC LIMIT 2000").fetchall()
            findings = []
            for row in rows:
                r = dict(row)
                r.pop("document")
                rule = RULE_MAP[r["rule"]]
                r.update(name=rule["name"], severity=rule["severity"], advice=rule["advice"], masked="[REDACTED]")
                findings.append(r)
            counts = {r[0]:r[1] for r in self.db.execute("SELECT status,COUNT(*) FROM findings WHERE source!='demo' GROUP BY status")}
            critical_ids = [r["id"] for r in RULE_MAP.values() if r["severity"]=="critical"]
            critical = self.db.execute("SELECT COUNT(*) FROM findings WHERE status='open' AND source!='demo' AND rule IN (%s)" % ",".join("?" for _ in critical_ids), critical_ids).fetchone()[0]
            counters = {r[0]:r[1] for r in self.db.execute("SELECT * FROM counters")}
            activity = [dict(r) for r in self.db.execute("SELECT * FROM activity ORDER BY id DESC LIMIT 250")]
            clients = {r[0]:r[1] for r in self.db.execute("SELECT * FROM clients")}
            now = time.time()
            # Twelve five-minute windows; the last bar includes the current interval.
            bins = [0]*12
            for row in self.db.execute("SELECT time FROM activity WHERE action IN ('scanned','modified','created','edited','copied','typed','pasted') AND source!='demo' AND time>?", (now-3600,)):
                idx = min(11, int((row[0]-(now-3600))/300))
                bins[max(0,idx)] += 1
            total = self.db.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
        return {"findings":findings, "findings_total":total, "activity":activity, "clients":clients,
                "stats":{"open":counts.get("open",0),"critical":critical,"resolved":counts.get("resolved",0),"scans":counters.get("scans",0)},"trend":bins}

    def prune(self):
        cutoff = time.time()-self.get("retention_days",7)*86400
        with self.lock, self.db:
            self.db.execute("DELETE FROM activity WHERE time<? OR id NOT IN (SELECT id FROM activity ORDER BY id DESC LIMIT 20000)",(cutoff,))
            self.db.execute("DELETE FROM findings WHERE status IN ('resolved','unmonitored') AND last_seen<?",(cutoff,))

    def clear(self, demo_only=False):
        with self.lock, self.db:
            if demo_only:
                self.db.execute("DELETE FROM findings WHERE source='demo'")
                self.db.execute("DELETE FROM activity WHERE source='demo'")
                self.db.execute("DELETE FROM counters WHERE key='demo_scans'")
            else:
                self.db.execute("DELETE FROM findings")
                self.db.execute("DELETE FROM activity")
                self.db.execute("DELETE FROM counters")

    def close(self):
        with self.lock:
            self.db.close()
