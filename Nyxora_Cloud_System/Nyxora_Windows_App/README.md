# Nyxora 2.0 — Local Secret Exposure Monitor

A Windows application with a dashboard for detecting possible API keys, tokens, passwords in configuration, and private-key headers. This upgrades the earlier saved-file-only Nyxora app with opt-in VS Code, browser, clipboard and application activity sources.

**This project is a functioning local prototype, not an enterprise DLP product.** It reports possible exposure; it does not verify whether a key works, automatically rotate keys, edit files, or block network traffic or form submissions.

## Start on Windows

1. Install **Python 3.11 or 3.12** from [python.org](https://www.python.org/downloads/windows/). Enable **Add Python to PATH**.
2. Extract the entire ZIP to a normal folder, such as `Documents\Nyxora`. Do not run from inside the ZIP.
3. Open `Nyxora_Windows_App` and double-click **`start_windows.bat`**. The first run installs optional packages and opens a desktop window. The desktop renderer uses Microsoft Edge WebView2; if it is unavailable, the dashboard opens in your browser.
4. Open **Monitoring sources → Add folder**. Paste a project folder path, for example `C:\Users\SATWIK\Projects\my-app`.
5. Keep Nyxora running. Save a supported file in that folder. Scans normally begin on the next two-second polling cycle, followed by the dashboard refresh.

The dashboard is served only at `127.0.0.1:8765`. Always launch it using the provided launcher: a plain URL opened by hand does not have the dashboard session token. Port 8765 must be free. No administrator privileges, cloud account, database installation, Node.js, Docker or paid API are required to run the core app.

**Quick fallback:** double-click `start_browser_windows.bat` to run the core app without installing any packages. PDF/DOCX extraction needs their optional packages. Keep the launcher window open; press **Ctrl+C** to stop it. Closing a browser tab does not stop the local agent. Closing the native desktop window stops it.

## What gets monitored

| Source | What appears on the dashboard | How to enable |
| --- | --- | --- |
| Selected project folders | File create, modify, delete and scan events; masked findings with file and line | Add an absolute project folder path |
| VS Code unsaved text | Masked findings and edit-scan events after a 700 ms typing pause | Install companion, pair, and enable each trusted workspace |
| Browser text fields | Masked findings and edit-scan events for the explicitly enabled tab | Load companion, pair, enable the chosen tab |
| Windows clipboard | Clipboard-change scan metadata and masked findings | Turn on Clipboard in Monitoring sources |
| Typing & paste (any app) | Pop-up and masked findings when a secret is typed, or pasted with Ctrl+V / Shift+Insert | Turn on Keystrokes & paste in Monitoring sources |
| Active Windows application | Executable name when application focus changes | Enable Active application events in Settings |
| System health | CPU and RAM usage, calculated locally | Displayed while the app runs |
| Manual quick scan | Masked findings from a pasted snippet | Click Quick scan |

Typing and paste detection is an opt-in source (**Keystrokes & paste**, Windows only, off by default). It uses a global keyboard hook but keeps only the current line (max 400 characters) in memory, never on disk. Pasting is checked the moment you press Ctrl+V / Shift+Insert (right-click paste in menus is not detected; the clipboard-copy check still covers it). Nyxora cannot tell password boxes apart, so typed text there is also scanned. Other IDEs are covered **when files are saved**. Unsaved edits require an integration. Terminal commands, browser address-bar typing, screenshots, password inputs, login forms, notebooks and protected application surfaces are not captured.

Pause stops automatic ingestion and local file/clipboard/application scanning. Companions check the agent's status before reading text for a new scan. An already running local scan may finish, but its findings are discarded if ingestion is paused. Manual quick scans and system health metrics remain available. Turn off a source, disable a companion in its own UI, revoke its pairing, or close Nyxora to end monitoring.

## Set up VS Code before-save detection

1. Start Nyxora and open a local project folder in VS Code.
2. VS Code → **Extensions** → **…** → **Install from VSIX** → select `companions\nyxora-vscode-2.0.0.vsix`.
3. The package is locally built and unsigned, not Marketplace verified. Review its included source if prompted about trust.
4. Dashboard → **Monitoring sources → Generate VS Code token** → Copy token.
5. VS Code → **Ctrl+Shift+P** → **Nyxora: Pair with local dashboard** → paste the token.
6. Run **Nyxora: Enable in this workspace** and choose **Enable**. This preference applies only to that workspace.
7. Open a saved, file-backed document in that trusted workspace and type the fictional example below. You do not need to save the edit. Wait for the debounce interval.

The status bar shows the connection state; matching text receives a diagnostic. The companion computes detections and HMAC fingerprints locally before sending metadata to the agent. Pairing tokens use VS Code SecretStorage. Untitled files, virtual/remote workspaces, notebook cells and excluded dependency directories are not scanned.

Run **Nyxora: Disable in this workspace** to stop. A global pause/source toggle clears diagnostics on the next scan or heartbeat, at most about 30 seconds for an idle editor. Reopening a file or running **Nyxora: Scan current document** scans the latest content. The app must be running for live companion scans.

## Set up Chrome or Edge

1. Start Nyxora.
2. Open `chrome://extensions` or `edge://extensions`.
3. Enable **Developer mode**, choose **Load unpacked**, and select `companions\browser`.
4. Dashboard → **Monitoring sources → Generate browser token** → Copy token.
5. Open the extension popup, paste the token, and click **Pair with local agent**.
6. On a website tab you want to inspect, open the popup and click **Enable on this tab**. A visible Nyxora indicator appears on the page and the extension badge says ON.
7. Type into a normal input, textarea or supported contenteditable field. Only the top frame is inspected. Wait about 700 ms after typing pauses.

Navigation or reload ends that tab's opt-in session; enable again on the new page. The extension does not request access to all website contents at installation: `activeTab` supplies temporary access to the tab you select. Its fixed host permission is for communicating with the loopback agent. Pairing is stored in extension local storage, restricted to trusted extension contexts. No raw matches are transmitted to the agent; matching values exist transiently inside the extension to calculate keyed fingerprints.

**Excluded:** password/email/tel fields, recognizable username/sign-in/OTP/payment fields, forms containing password inputs, browser chrome/address bar, restricted browser pages, iframes, shadow-root editors and some rich-text editors. This is advisory detection, not a submission blocker. A user can submit before the debounce check; background tabs may be throttled by the browser.

### Test the browser companion locally

Open a terminal in `demo_project` and run:

```powershell
py -3 -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/browser_test.html`, enable the companion for that tab and enter the fictional example. The Nyxora dashboard itself, on port 8765, is excluded.

## Safe demonstration

Use fictional credentials only:

```python
API_KEY = "NyxoraSyntheticValue987654321"
```

- **Dashboard-only demo:** Settings → Load demo findings. Demo rows are explicitly labeled and excluded from the overview's exposure totals and scan counts. Clear them using Clear demo.
- **Saved file demo:** add the included `demo_project` folder. Its `sample_config.py` produces one real file-source finding for the fictional value.
- **Unsaved VS Code demo:** type the example into a file in an enabled workspace, then wait for the alert before saving.
- **Browser demo:** type the example into a normal field in an enabled tab. Avoid real login/password fields.
- **Clipboard demo:** enable Clipboard, then copy the example text. Disable Clipboard afterwards if you no longer want inspection.
- **Resolution demo:** replace the hardcoded assignment with `API_KEY = os.environ["MY_API_KEY"]`. A new clean scan of the same source/context resolves its earlier finding. Save for the file source, or edit for the companion source.

Different sources count as separate exposures. A browser field, clipboard and file containing the same secret produce separate findings. Closing a browser tab or editor file is not evidence that a credential was removed; its previous finding remains with its last-seen time. Removing a watched folder changes its active file findings to Unmonitored on the next monitoring cycle.

## Detection and supported files

Eleven rule families cover private-key headers, GitHub tokens, AWS access key IDs, OpenAI-style keys, Anthropic-style keys, Stripe secrets, Slack tokens, Google API keys, JWT-shaped tokens, database URI passwords and generic credential assignments. Patterns are heuristics, not a provider key validator. An AWS access key ID alone does not authenticate. Environment references and common placeholders are excluded. Ordinary passwords not labeled as a credential, unknown token formats and values shorter than the rule threshold may be missed.

The canonical rules live in `shared/rules.json`; Python and JavaScript use the same pattern definitions. Provider-specific detections take precedence over the generic assignment rule. Generic assignments detect code, `.env` text and quoted JSON keys. No external LLM or API receives your data.

Supported files include common source/config formats, `.env*`, TXT, Markdown, JSON, YAML, PEM/KEY files, text-based PDF and DOCX. PDF/DOCX extraction is optional. PDFs are scanned as extracted text; images need OCR, which is not included. Password-protected PDFs and legacy binary `.doc` files are not supported. DOCX extraction covers normal paragraphs, table cells and section header/footer paragraphs; embedded objects, images, tracked-deletion content and text boxes are not guaranteed. PDF/DOCX locations refer to extracted text lines, not page coordinates.

Limits: 20 non-overlapping roots, 5,000 eligible files per cycle, 1 MB per text file, 5 MB per PDF/DOCX, 100 PDF pages, 20 MB expanded DOCX contents, 256,000 text characters per scan, 200 findings per scan. A scan reaching 200 findings is bounded and may omit additional matches. Dependency/build directories and symlink/junction directories are excluded. Errors, missing folders and oversized files never automatically mean that an old finding was fixed. Choose smaller project roots when the dashboard reports a file limit.

## Storage, authentication and export

- Data is stored locally under `%LOCALAPPDATA%\Nyxora2`. This version uses a separate database from the earlier Nyxora app; reselect your folders.
- SQLite stores source labels, paths, line/column positions, rule IDs, statuses, timestamps and keyed finding identifiers. It does not store inspected text, snippets or original matched values. Redaction is a constant `[REDACTED]`, not a revealed suffix.
- Full selected folder paths are stored as configuration so the monitor can reopen those directories. Browser sources retain only the website scheme and hostname; no browsing history, URL path, query, login or page title is collected.
- The agent binds to loopback. Dashboard APIs require a random per-launch session token; companion APIs use separately revocable credentials that cannot read the dashboard or change settings. The agent stores only hashes of pairing tokens. Dashboard session tokens are placed in the URL fragment at launch, moved into tab sessionStorage, and removed from the address bar.
- HMAC is used for secret fingerprints; hashing is not encryption. The local database is not encrypted, and local administrator/malware access is outside this prototype's protection boundary.
- Activity retention is 1, 7 or 30 days, plus a 20,000-event cap. Pruning runs at startup and periodically while running. Open/ignored findings are kept; old resolved/unmonitored findings expire with the selected retention. The UI displays the latest 250 events and 2,000 findings. Exports include the latest 2,000 findings across all sources/statuses, not the current filter. CSV cells are protected against common spreadsheet formula injection.
- Clear history removes findings and activity, preserving settings and pairing. Current exposures can be rediscovered on a later scan. Browser fields and editor buffers re-report on their next scan/edit. Companions do not queue or persist text when the agent is offline.

## Run manually

```powershell
cd path\to\Nyxora_Windows_App
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Use `main.py --browser` for a browser window or `main.py --headless` for agent-only use. Headless mode deliberately does not print a dashboard login token. Existing paired companions can connect to it. The core backend also runs on Linux for development, but clipboard/focus sources are Windows-only.

## Build an EXE

On Windows, run `build_exe_windows.bat` after the first successful launch. Output is `dist\Nyxora\Nyxora.exe`; distribute the whole `dist\Nyxora` directory. The browser and VS Code companions remain separate. This ZIP contains source and build scripts, **not a prebuilt or signed Windows EXE**. Windows EXE packaging and native desktop/clipboard/focus execution were not testable in the Linux development environment.

## Development and tests

```powershell
py -3 -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_detector.js
py -3 tools/build_companions.py
```

Node.js is required only for JavaScript development tests. `tools/build_companions.py` syncs the shared JavaScript scanner/rules into both companions and rebuilds the VSIX. Re-run it after detector/rule changes. VSIX is packaged using the standard extension manifest layout; the final install still needs testing in VS Code on your machine.

See `VALIDATION.md` for the test results and remaining platform verification. All final behavior should be checked on Windows before a presentation or deployment. Optional pip dependencies need internet access on first setup; subsequent core scans work without network access.

## Project structure

| Location | Purpose |
| --- | --- |
| `main.py` | Desktop/browser launcher and local server lifecycle |
| `nyxora/server.py` | Authenticated loopback API and source controls |
| `nyxora/scanner.py` | Python detector and safe metadata conversion |
| `nyxora/storage.py` | SQLite findings, audit events and configuration |
| `nyxora/monitor.py` | Selected-folder polling and optional Windows sources |
| `nyxora/system.py` | CPU/RAM and opt-in clipboard/foreground executable readers |
| `nyxora/documents.py` | Bounded source/PDF/DOCX text extraction |
| `web/` | Responsive dashboard, source setup, filters and exports |
| `shared/` | Canonical detection rules and JavaScript engine |
| `companions/browser/` | Chrome/Edge unpacked extension |
| `companions/vscode/` | VS Code extension source |
| `companions/nyxora-vscode-2.0.0.vsix` | Installable local VS Code extension package |
| `demo_project/` | Fictional demo file and browser test page |
| `tests/` | Detection, privacy, HTTP, file lifecycle and browser consent tests |

## Technical references

- [VS Code document change API](https://code.visualstudio.com/api/references/vscode-api#workspace.onDidChangeTextDocument)
- [VS Code Workspace Trust](https://code.visualstudio.com/api/extension-guides/workspace-trust)
- [Install from VSIX](https://code.visualstudio.com/docs/configure/extensions/extension-marketplace#_install-from-a-vsix)
- [Chrome activeTab permission](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab)
- [Chrome extension permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions)
- [pywebview API and download settings](https://pywebview.flowrl.com/api/)
- [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)
