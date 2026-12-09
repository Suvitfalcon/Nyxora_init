# Nyxora — with login + centralized cloud logging

This package has two parts:

```
   ┌─────────────────────────┐        masked logs         ┌──────────────────────┐        views          ┌──────────────┐
   │  Nyxora_Windows_App     │  ───── HTTP / JSON ─────▶   │  Nyxora_Cloud        │  ◀──── sign-in ─────   │  Admin        │
   │  (agent on each device) │   /api/register            │  (central service    │   admin console (/)    │  (one person) │
   │  + login page           │   /api/ingest              │   + SQLite database) │                        └──────────────┘
   └─────────────────────────┘                            └──────────────────────┘
```

**Only MASKED metadata ever leaves a device** — secret type, source, location, a one-way
fingerprint, status and timestamps. Raw secret values are never stored on the device and are
never sent to the cloud.

---

## 1) Nyxora_Windows_App  (the agent, one per user/device)

Same app and UI as before, now with a **login page**.

- Run `START_NYXORA.bat`. On the **first run** it prints a dashboard login
  (`user: admin`, a generated password) and also writes it to `NYXORA_LOGIN.txt`.
- The browser opens the **login page**; sign in to reach the dashboard. The dashboard itself
  is unchanged.

### Enable cloud logging (optional)
Copy `cloud.json.example` to `cloud.json` next to the app and fill it in:

```json
{
  "enabled": true,
  "cloud_url": "http://YOUR-CLOUD-SERVER:8900",
  "ingest_key": "PASTE-THE-INGEST-KEY-FROM-NYXORA-CLOUD",
  "device_id": "alice-laptop",
  "device_name": "Alice — Windows laptop"
}
```

Restart Nyxora. It registers with the cloud and pushes masked logs every few seconds.
Without `cloud.json` (or with `"enabled": false`) nothing is sent — the app stays fully local.

---

## 2) Nyxora_Cloud  (the central service + admin website, run once)

Stdlib only — no `pip install`.

- Run `START_CLOUD.bat` (or `python cloud_server.py`). On the **first run** it prints and saves
  (`CLOUD_CREDENTIALS.txt`) two things:
  - the **admin console** login (`user: admin`, a generated password), and
  - the **device ingest key** — put this in every device's `cloud.json`.
- The admin console opens at `http://127.0.0.1:8900/`. Sign in to see **Overview**,
  **Devices**, and the **Logs** stream across every connected Nyxora device, auto-refreshing.
- The database is `nyxora_cloud.db` (SQLite) next to the server.

To expose it to other machines, run it on a host the devices can reach and set each device's
`cloud_url` to that address (put it behind HTTPS / a reverse proxy for real deployments; the
ingest key and admin password are the access controls).

---

### Security notes
- Device → cloud auth: a shared **ingest key** (`X-Ingest-Key`). Admin → cloud auth: a
  **username + password** (PBKDF2-hashed, session tokens).
- The cloud stores only masked finding/activity metadata. Fingerprints are one-way HMAC digests;
  they identify a finding without revealing the secret.
- To rotate the admin password or ingest key, delete `cloud_config.json` and restart the cloud
  (new ones are generated). To reset a device's login, clear its local database and restart.
