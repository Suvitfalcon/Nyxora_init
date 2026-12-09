"""Cloud sync — push MASKED logs from this device to a central Nyxora Cloud service.

Opt-in and config-driven: it does nothing unless a cloud.json sits next to the app with
{"enabled": true, "cloud_url": "...", "ingest_key": "...", "device_id": "..."}.

What leaves the device: only masked finding/activity metadata — secret type, source, location,
a one-way fingerprint (the finding id, an HMAC digest), status and timestamps. Raw secret
values are never stored on the device and are never sent. Stdlib only (urllib).
"""
from __future__ import annotations
import json
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CloudSync:
    def __init__(self, store):
        self.store = store
        self.cfg = self._load()
        self.cloud_url = str(self.cfg.get("cloud_url", "")).rstrip("/")
        self.ingest_key = str(self.cfg.get("ingest_key", ""))
        self.device_id = str(self.cfg.get("device_id") or "nyxora-device")
        self.device_name = str(self.cfg.get("device_name") or self.device_id)
        self.interval = float(self.cfg.get("interval_seconds", 8))
        self.enabled = bool(self.cfg.get("enabled") and self.cloud_url and self.ingest_key)
        self.stop_event = threading.Event()
        self.thread = None
        self._last_fin = float(self.store.get("cloud_last_finding_sync", 0) or 0)
        self._last_act = int(self.store.get("cloud_last_activity_id", 0) or 0)

    def _load(self):
        p = ROOT / "cloud.json"
        try:
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {}

    def start(self):
        if not self.enabled:
            return
        self.thread = threading.Thread(target=self._run, daemon=True, name="nyxora-cloud")
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _post(self, path, payload):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(self.cloud_url + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json", "X-Ingest-Key": self.ingest_key})
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status

    def _run(self):
        try:
            self._post("/api/register", {"device_id": self.device_id, "name": self.device_name})
            self.store.event("system", "cloud connected", self.cloud_url)
        except Exception:
            self.store.event("system", "cloud unreachable", "will retry")
        while not self.stop_event.is_set():
            try:
                self._sync_once()
            except Exception:
                pass
            self.stop_event.wait(self.interval)

    def _sync_once(self):
        snap = self.store.snapshot()
        logs = []
        max_fin = self._last_fin
        for f in snap.get("findings", []):
            if f.get("source") == "demo":
                continue
            ls = float(f.get("last_seen", 0) or 0)
            if ls > self._last_fin:
                logs.append({"kind": "finding", "source": f.get("source", ""), "resource": f.get("resource", ""),
                             "name": f.get("name", ""), "severity": f.get("severity", ""), "line": f.get("line"),
                             "status": f.get("status", ""), "fingerprint": str(f.get("id", "")),
                             "action": "detected", "ts": ls})
                max_fin = max(max_fin, ls)
        max_act = self._last_act
        for a in snap.get("activity", []):
            aid = int(a.get("id", 0) or 0)
            if aid > self._last_act and a.get("source") != "demo":
                logs.append({"kind": "activity", "source": a.get("source", ""), "resource": a.get("resource", ""),
                             "name": a.get("action", ""), "severity": "", "line": None, "status": "",
                             "fingerprint": "", "action": a.get("action", ""), "ts": a.get("time", 0)})
                max_act = max(max_act, aid)
        if not logs:
            return
        self._post("/api/ingest", {"device_id": self.device_id, "logs": logs})
        self._last_fin = max_fin
        self._last_act = max_act
        self.store.set("cloud_last_finding_sync", max_fin)
        self.store.set("cloud_last_activity_id", max_act)
