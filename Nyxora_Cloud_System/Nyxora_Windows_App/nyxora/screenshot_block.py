"""Block the OS screenshot hotkeys while enabled (Windows only, opt-in).

This is a data-loss-prevention control for the user's own machine: when the "Block screenshots"
setting is on, a low-level keyboard hook swallows the common screen-capture shortcuts so a
screenshot of sensitive content cannot be taken that way, and clears the clipboard right after a
Print Screen in case anything slipped through.

Suppressed shortcuts:
  * Print Screen            (VK_SNAPSHOT, 0x2C) — plain, Alt+, Ctrl+
  * Win + Print Screen      (save-to-file capture)
  * Win + Shift + S         (Snipping Tool / Snip & Sketch)

It runs its own thread with a message loop, exactly like the keystroke hook, and is a safe no-op
on any non-Windows platform or if the hook cannot be installed. It never records what is typed.
"""
from __future__ import annotations
import os
import threading


class ScreenshotBlocker:
    """Starts/stops a WH_KEYBOARD_LL hook that suppresses screenshot shortcuts."""
    WH_KEYBOARD_LL = 13
    WM_KEYDOWN, WM_SYSKEYDOWN, WM_QUIT = 0x100, 0x104, 0x12
    VK_SNAPSHOT, VK_LWIN, VK_RWIN, VK_SHIFT, VK_S = 0x2C, 0x5B, 0x5C, 0x10, 0x53

    def __init__(self):
        self.thread = None
        self.thread_id = None
        self.ready = threading.Event()
        self._enabled = False
        self._proc = None  # keep a reference so the callback isn't garbage-collected

    def available(self) -> bool:
        return os.name == 'nt'

    def sync(self, enabled: bool):
        """Turn the block on or off to match the setting."""
        enabled = bool(enabled) and self.available()
        if enabled and not self._enabled:
            self._enabled = True
            self.thread = threading.Thread(target=self._run, daemon=True, name='nyxora-shot-block')
            self.thread.start()
            self.ready.wait(2)
        elif not enabled and self._enabled:
            self.stop()

    def stop(self):
        self._enabled = False
        if self.thread_id:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self.thread_id, self.WM_QUIT, 0, 0)
            except Exception:
                pass
        if self.thread:
            self.thread.join(timeout=2)
        self.thread = None
        self.thread_id = None
        self.ready.clear()

    def _clear_clipboard(self):
        try:
            import ctypes
            u = ctypes.windll.user32
            if u.OpenClipboard(0):
                try:
                    u.EmptyClipboard()
                finally:
                    u.CloseClipboard()
        except Exception:
            pass

    def _run(self):
        try:
            import ctypes
            from ctypes import wintypes
        except Exception:
            self.ready.set(); return
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        LRESULT = ctypes.c_ssize_t

        class KBDLL(ctypes.Structure):
            _fields_ = [('vk', wintypes.DWORD), ('scan', wintypes.DWORD), ('flags', wintypes.DWORD),
                        ('time', wintypes.DWORD), ('extra', ctypes.c_size_t)]

        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        down = lambda vk: bool(user32.GetAsyncKeyState(vk) & 0x8000)

        def callback(code, wparam, lparam):
            try:
                if code == 0 and wparam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
                    vk = ctypes.cast(lparam, ctypes.POINTER(KBDLL)).contents.vk
                    win = down(self.VK_LWIN) or down(self.VK_RWIN)
                    shift = down(self.VK_SHIFT)
                    if vk == self.VK_SNAPSHOT:
                        self._clear_clipboard()
                        return 1          # swallow Print Screen (plain / Alt+ / Win+)
                    if vk == self.VK_S and win and shift:
                        return 1          # swallow Win+Shift+S (Snip & Sketch)
            except Exception:
                pass
            return user32.CallNextHookEx(None, code, wparam, lparam)

        self._proc = HOOKPROC(callback)
        self.thread_id = kernel32.GetCurrentThreadId()
        handle = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, self._proc,
                                          kernel32.GetModuleHandleW(None), 0)
        self.ready.set()
        if not handle:
            return
        try:
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            user32.UnhookWindowsHookEx(handle)
