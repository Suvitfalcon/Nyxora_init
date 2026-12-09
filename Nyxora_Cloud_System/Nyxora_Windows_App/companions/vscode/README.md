# Nyxora Local Guard

1. Start the Nyxora desktop app.
2. Install `companions/nyxora-vscode-2.0.0.vsix` using VS Code's **Extensions → … → Install from VSIX**. This is a locally built, unsigned extension; it is not Marketplace-verified.
3. Open a local project folder that you own and trust.
4. In the dashboard, open **Monitoring sources → Generate VS Code token**.
5. Press Ctrl+Shift+P → **Nyxora: Pair with local dashboard** and paste the token.
6. Run **Nyxora: Enable in this workspace**, then accept the visible consent prompt.
7. Type the fictional example from the project README. Wait about 700 ms after typing. Diagnostics and dashboard findings appear before saving.

Disable using **Nyxora: Disable in this workspace**. Turning off the VS Code source or pausing the dashboard stops ingestion; diagnostics are cleared on the next scan/heartbeat. Pairing tokens are held in VS Code SecretStorage, and enablement is stored per workspace. No source code or raw secret value is sent to the local agent. Only rule, location, masked metadata, and a keyed fingerprint are transmitted. Matching text is inspected in extension memory.

Supports trusted local file-backed workspaces. Untitled buffers, remote/virtual workspaces and notebook cell URIs are excluded. No keyboard hooks. VS Code document events drive detection. Findings resolve when the same document is scanned without that secret; closing a file does not assert that the secret was removed.
