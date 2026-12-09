# Validation — Nyxora 2.0

Validated in a Linux development container with Python 3.12 and Node.js 24. All test credentials were fictional.

## Automated results

- **23 Python tests passed.** Actual loopback HTTP requests tested authentication, Host/Origin restrictions, scoped companion credentials, revocation, pause, stale-update rejection, manual scans, masked export and browser-origin sanitization. Scanner tests covered provider patterns, quoted JSON, generic assignments, runtime environment references, redaction, size limits and positions. File tests covered save/fix/delete behavior, exclusions, symlink skipping, UTF-16, overlapping roots, DOCX extraction and image-only PDF skipping. Persistence tests checked deduplication, resolution/reopening, ignore handling, demo separation and absence of a synthetic raw secret in database bytes and serialized records.
- **9 JavaScript tests passed.** Covered detector behavior, bounds, shared-rule consistency and browser content-script activation, password/login exclusions, disabling and pause-before-text-read behavior with a mocked extension/DOM environment.
- All dashboard and companion JavaScript files passed `node --check`.
- Python modules compiled successfully.
- Python and JavaScript detector outputs agreed on six additional shared fixtures.
- Main dashboard HTML IDs were checked for uniqueness.

## Verification limits

- No Windows host was available. Native WebView2 window, Windows clipboard APIs, foreground application APIs, batch-file execution and PyInstaller EXE build have not been executed on Windows.
- No supported interactive browser testing surface was available. Visual layout has not been verified in a real browser. Chrome/Edge extension installation, activeTab permissions, real contenteditable sites and native download dialogs require an end-to-end check.
- No installed VS Code host was available. VSIX has been packaged, but VSIX installation, trust prompts, SecretStorage and real editor integration require a Windows smoke test.
- Core Python API/scanning/persistence checks are real execution tests. Mocked companion checks are not a substitute for an actual browser or VS Code run.
- No claim is made that every token type or every system action can be detected. This is an opt-in local monitoring prototype, with coverage limits documented in README.md.

## First Windows smoke test

1. Start with `start_windows.bat`; confirm the dashboard connects. If the renderer fails, use `start_browser_windows.bat`.
2. Add `demo_project`; confirm the fictional file finding appears and the source is Project files.
3. Edit the assignment to an environment reference and save; confirm the finding resolves.
4. Install/pair/enable the VS Code companion in that workspace. Enter the fictional assignment without saving; verify a VS Code finding appears.
5. Serve the local browser demo on port 8000. Pair/enable the browser companion on that tab; type the sample into its textarea. Confirm an alert. Check that typing into the password field creates no event.
6. Pause the dashboard and edit the same sources; confirm no new automatic findings appear. Resume and edit again.
7. Enable clipboard scanning, copy the fictional assignment, confirm a masked finding, then disable clipboard scanning.
8. Enable application activity, switch between applications, and verify only executable names are shown.
9. Export JSON/CSV and confirm raw values are absent. Revoke companion tokens and verify they stop submitting.
