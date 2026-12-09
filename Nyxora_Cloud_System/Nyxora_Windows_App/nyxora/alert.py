"""Stand-alone pop-up alert window for Nyxora.

Run as its own process:  pythonw -m nyxora.alert <payload.json>
It shows an always-on-top warning when a secret is detected, with the masked finding and the
RAG next-step guidance. Kept separate so the agent can simply spawn it; Tkinter then owns its
own main loop in that process (no threading issues with the web server).

The payload JSON has: {title, body, findings:[...], guidance, seconds, freeze_hwnd}
It never contains a raw secret.

When freeze_hwnd is present, the window the secret is in is frozen (all input blocked, which
stops Enter and further typing) until this alert is dismissed, then released. Windows only;
a safe no-op elsewhere.
"""
import atexit
import json
import sys


def _set_enabled(hwnd, enabled):
    if not hwnd or sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.IsWindow.argtypes = [wintypes.HWND]; user32.IsWindow.restype = wintypes.BOOL
        user32.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
        h = wintypes.HWND(int(hwnd))
        if not user32.IsWindow(h):
            return False
        user32.EnableWindow(h, bool(enabled))
        return True
    except Exception:
        return False


def main():
    if len(sys.argv) < 2:
        return
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return

    try:
        import tkinter as tk
    except Exception:
        # No GUI available (e.g. headless); nothing to pop.
        return

    # Freeze the window the secret is in (blocks Enter and all input) until this alert closes.
    hwnd = int(data.get("freeze_hwnd") or 0)
    frozen = _set_enabled(hwnd, False) if hwnd else False
    released = {"done": not frozen}

    def release():
        if frozen and not released["done"]:
            released["done"] = True
            _set_enabled(hwnd, True)

    atexit.register(release)   # always release, even on an unexpected exit

    INK = "#060805"; CARD = "#0e120a"; VIOLET = "#ffb224"; DANGER = "#ff5d6c"
    TEXT = "#f4f8ea"; MUTED = "#9aa98a"; SAFE = "#8dff6a"

    root = tk.Tk()
    root.title("Nyxora — Secret detected")
    root.configure(bg=INK)
    w, h = 520, 420
    root.update_idletasks()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    # bottom-right corner, like a toast
    x, y = sw - w - 24, sh - h - 64
    root.geometry(f"{w}x{h}+{max(0,x)}+{max(0,y)}")
    root.resizable(False, False)
    try:
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.98)
    except Exception:
        pass
    try:
        root.overrideredirect(False)
    except Exception:
        pass

    pad = 22
    header = tk.Frame(root, bg=INK)
    header.pack(fill="x", padx=pad, pady=(pad, 6))
    tk.Label(header, text="⚠", bg=INK, fg=DANGER, font=("Segoe UI", 22, "bold")).pack(side="left")
    tk.Label(header, text="  Nyxora", bg=INK, fg=TEXT, font=("Segoe UI Semibold", 15)).pack(side="left")
    tk.Label(header, text="SECRET DETECTED", bg=INK, fg=DANGER,
             font=("Segoe UI", 9, "bold")).pack(side="right", pady=6)

    tk.Label(root, text=data.get("title", "A secret was detected on your screen."),
             bg=INK, fg=TEXT, font=("Segoe UI Semibold", 13), wraplength=w - 2 * pad,
             justify="left", anchor="w").pack(fill="x", padx=pad, pady=(2, 2))
    tk.Label(root, text=data.get("body", ""), bg=INK, fg=MUTED, font=("Segoe UI", 10),
             wraplength=w - 2 * pad, justify="left", anchor="w").pack(fill="x", padx=pad, pady=(0, 10))

    # findings chips
    finds = data.get("findings", [])
    if finds:
        fbox = tk.Frame(root, bg=CARD, highlightthickness=1, highlightbackground="#2a2448")
        fbox.pack(fill="x", padx=pad, pady=(0, 10))
        for f in finds[:5]:
            row = tk.Frame(fbox, bg=CARD)
            row.pack(fill="x", padx=12, pady=5)
            tk.Label(row, text="●", bg=CARD, fg=DANGER, font=("Segoe UI", 8)).pack(side="left")
            tk.Label(row, text="  " + f, bg=CARD, fg=TEXT, font=("Segoe UI", 10),
                     anchor="w").pack(side="left")

    # RAG guidance
    g = data.get("guidance", "")
    if g:
        tk.Label(root, text="What to do (Nyxora assistant)", bg=INK, fg=SAFE,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", padx=pad, pady=(2, 4))
        gt = tk.Text(root, bg="#120f24", fg="#d9d4ff", font=("Segoe UI", 9), wrap="word",
                     height=7, relief="flat", padx=10, pady=8, highlightthickness=1,
                     highlightbackground="#2a2448")
        gt.pack(fill="both", expand=True, padx=pad, pady=(0, 10))
        gt.insert("1.0", g)
        gt.configure(state="disabled")

    def close():
        release()
        try:
            root.destroy()
        except Exception:
            pass
    root.protocol("WM_DELETE_WINDOW", close)

    footer = tk.Frame(root, bg=INK)
    footer.pack(fill="x", padx=pad, pady=(0, pad))
    btn = tk.Button(footer, text="Got it", command=close, bg=VIOLET, fg="#0a0c05",
                    font=("Segoe UI Semibold", 10), relief="flat", padx=18, pady=7,
                    activebackground="#e69e1f", activeforeground="#0a0c05", cursor="hand2")
    btn.pack(side="right")
    tk.Label(footer, text="Masked & logged · nothing sent anywhere", bg=INK, fg=MUTED,
             font=("Segoe UI", 8)).pack(side="left", pady=8)

    seconds = int(data.get("seconds", 15))
    if seconds > 0:
        root.after(seconds * 1000, close)
    # Safety cap: never leave a window frozen longer than this, whatever happens.
    root.after(max(seconds, 30) * 1000, close)
    try:
        root.lift()
        root.focus_force()
    except Exception:
        pass
    root.mainloop()


if __name__ == "__main__":
    main()
