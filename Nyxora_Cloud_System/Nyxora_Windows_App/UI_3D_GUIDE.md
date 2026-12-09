# Nyxora — Chromatic 3D edition

Your working application, with a colorful presentation layer built using React and React Three Fiber. This edition adds a three-stage entrance, actual camera zooms, and a portal flight into the dashboard.

## Start the app

1. Extract the entire ZIP to a folder.
2. Open `Nyxora_Windows_App`.
3. Double-click **`START_NYXORA.bat`**, or use the same launcher you used before.

The production interface is already built. You do **not** need Node.js, npm, a separate frontend server, or an internet connection for the interface. Existing optional monitoring dependencies and setup requirements are unchanged. Keep the launcher window open as before.

If an already-open dashboard still shows the previous design, close that tab, launch from the extracted folder, and refresh with **Ctrl+F5**. Open through the launcher so the existing authenticated dashboard session is established.

## The new experience

- A full-screen opening with an iridescent shield, rainbow orbital ribbon, colorful satellites, floating crystals, particles, and a deep portal tunnel. The geometry, materials, lights, and camera are rendered with **React Three Fiber and Three.js**.
- An automatic close-up-to-wide reveal. Scrolling then moves through **The reveal → The orbit → The arrival**: zoom out, explore the larger field, then zoom back in. Scroll upward to rewind.
- A portal entry animation: a brief camera pullback, acceleration through the tunnel, colored streaks, and a zoom into the dashboard.
- A **Play full sequence** button for an automatic presentation. It runs for approximately nine seconds from the beginning, including the final portal flight, and can be paused.
- A vivid violet, pink, mint, and peach palette throughout the dashboard, sources, settings, findings, charts, and dialogs.
- A 3D overview core that rotates and zooms with page scrolling. Dashboard panels subtly tilt and change depth as they move through the viewport.
- A luminous custom cursor with a following ring, hover expansion, and click feedback. Text fields and native dialogs retain usable standard pointers.
- Responsive layouts for smaller windows and touch devices.

The opening appears once per tab session. **Replay experience** in the sidebar or **Replay the 3D journey** in the overview opens it again.

## Entrance controls

| Control | Action |
| --- | --- |
| Scroll down / swipe upward | Advance through the 3D camera sequence |
| Scroll up / swipe downward | Rewind the camera sequence |
| The three chapter buttons | Jump to a scene |
| Arrow keys / Page Up / Page Down | Move through the scene using the keyboard |
| Play full sequence / Pause sequence | Start or pause the automatic tour |
| Enter Nyxora | Run the final portal flight and enter the app |
| Skip intro / Escape | Open the dashboard immediately |

The scene-position indicator describes only the visual experience. It is not a scan, loading, or protection status. The local-agent connection label still reflects the real backend connection.

## Visual modes

The small effects button in the top bar cycles through:

| Mode | Behavior |
| --- | --- |
| Cinematic | The default: more particles, smoother geometry, and a higher pixel-ratio limit on high-density displays. |
| Balanced | The same camera journey, with standard resolution and fewer particles. |
| Low motion | Static 3D, native cursor, no decorative camera movement or flashing transition. |

The preference is saved locally. An operating-system reduced-motion preference selects Low motion. 3D animation pauses when the canvas is offscreen or the tab is hidden. A CSS dimensional shield appears if WebGL is unavailable; the existing dashboard controls remain accessible.

For your presentation: launch the app and click **Play full sequence**. For another run, choose **Replay experience**. The animations do not generate findings or change monitoring settings. The existing safe demo can still be loaded explicitly from Settings.

## What stayed the same

All **44 original files outside `web/`** are byte-for-byte unchanged: Python backend, detector, OCR and typing/paste monitoring, popup alerts, security assistant, browser and IDE companions, launchers, requirements, configuration, original tests, and documentation.

The original dashboard controller is also preserved byte-for-byte in `frontend/src/legacy-dashboard.js`, and bundled into the new UI. Its endpoints, authentication, polling intervals, scan actions, source switches, pairing, exports, and dialogs remain the same. No source is enabled by the visual layer. The source-total label now correctly shows six available sources.

Only the four original presentation files in `web/` have been replaced. Additional files provide editable frontend source, build instructions, verification, and an original-UI backup. No changes were made to your saved monitoring data.

## Optional frontend editing

Node.js is needed only if you want to edit and rebuild the interface. Use Node.js **24.19.0** (the version used for this build), open a terminal in `frontend`, and run:

```sh
npm ci
npm run build
npm test
```

`npm ci` needs network access to install the pinned packages. The build emits one self-contained `web/app.js`, `web/style.css`, `web/index.html`, and `web/logo.svg`, using the existing server asset routes and content security policy. No external fonts, models, textures, or CDNs are required at runtime.

Useful source files:

| File | Purpose |
| --- | --- |
| `frontend/index.html` | Existing dashboard control markup and new layout |
| `frontend/src/style.css` | Stylesheet entry point |
| `frontend/src/chromatic.css` | Colorful theme, opening layout, depth effects, responsive styles |
| `frontend/src/foundation.css` | Shared dashboard and accessibility styles from the previous 3D edition |
| `frontend/src/scene.jsx` | React Three Fiber geometry, lights, materials, animation |
| `frontend/src/intro.jsx` | Three-stage entrance, wheel/swipe/keyboard controls, automatic tour |
| `frontend/src/cinematics.js` | Camera choreography for zooming, orbiting, and portal flight |
| `frontend/src/visual-layer.jsx` | Visual integration, cursor, quality controls |
| `frontend/src/enhancements.js` | Scroll depth, reveals, and card hover movement |
| `frontend/src/legacy-dashboard.js` | Unmodified original dashboard behavior |

## Restore the original appearance

Close the app. Copy `index.html`, `app.js`, `style.css`, and `logo.svg` from `ui_original_backup` into `web`, replacing the four files. Relaunch and refresh. This restores the original UI without touching the backend or monitoring data. Running the frontend build again restores the 3D edition.

## Validation

The production build and **12 automated checks** pass: eight DOM integration checks and four camera-choreography checks. They verify the unchanged original files, existing control IDs, authenticated requests, navigation, scanning, sources, pairing, folders, findings, assistant, OCR display, entrance/replay, reversible scrolling and swipes, keyboard controls, automatic tour/pause/completion, motion modes, and the WebGL fallback using an isolated simulated agent. Camera checks cover zoom-out, zoom-in, travel through the portal, valid perspective values, and reduced motion.

The Windows launchers, native WebView, and actual GPU/WebGL rendering could not be exercised in this environment. Check the presentation once on your Windows machine before the hackathon.
