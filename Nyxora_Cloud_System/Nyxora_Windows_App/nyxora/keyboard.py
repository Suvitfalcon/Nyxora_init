"""Opt-in global keystroke + paste monitor (Windows).

What it does
  * Typing: a low-level keyboard hook feeds a small in-memory buffer of the characters typed on
    the current line. After a short typing pause (~0.7 s) the buffer is scanned with the normal
    rules. A hit is logged (masked) and raises the pop-up.
  * Paste: Ctrl+V / Shift+Insert are detected the instant they are pressed; the clipboard is read
    and scanned right then, so the pop-up appears when you PASTE - not only when you copy.

Privacy: the buffer lives in memory only (max 400 chars, cleared on Enter / cursor keys / app
change / after an alert / when the source is turned off or paused). Raw text is never written to
disk or sent anywhere - only rule id, position and an HMAC fingerprint are stored, as elsewhere.
The hook only exists while the "Keystrokes & paste" source is enabled.
"""
from __future__ import annotations
import os
import queue
import threading
import time

from .scanner import public_matches
from .system import clipboard_text, foreground_app

BUFFER_MAX = 400
IDLE_SECONDS = 0.7


class KeyBuffer:
    """Rolling text of what has been typed on the current line."""
    def __init__(self, limit=BUFFER_MAX):
        self.limit = limit
        self.chars = []

    def add(self, text):
        self.chars.extend(text)
        if len(self.chars) > self.limit:
            del self.chars[:len(self.chars) - self.limit]

    def backspace(self):
        if self.chars:
            self.chars.pop()

    def reset(self):
        self.chars.clear()

    @property
    def text(self):
        return ''.join(self.chars)


class KeystrokeMonitor:
    """Consumes key events from the platform hook and raises alerts via ``alert``.

    Events put on ``events``:  ('char', str) | ('back',) | ('break',) | ('paste',)
    """
    def __init__(self, store, control, alert):
        self.store = store
        self.control = control          # monitor RLock (keeps pause semantics identical)
        self.alert = alert              # alert(source, matches, app=None, cooldown=20)
        self.events = queue.Queue(maxsize=5000)
        self.buffer = KeyBuffer()
        self.alerted = set()            # fingerprints already announced for the current buffer
        self.last_app = None
        self.hook = None
        self.thread = None
        self.stop_event = threading.Event()
        self.enabled_flag = False
        self.issue = None

    # ---- lifecycle -------------------------------------------------------------------
    def available(self):
        return os.name == 'nt'

    def sync(self, enabled):
        """Called by the monitor loop: start/stop capture so it follows the setting."""
        if enabled and not self.enabled_flag and self.available():
            self.enabled_flag = True
            self.stop_event.clear()
            self.hook = WindowsHook(self.events)
            self.hook.start()
            self.thread = threading.Thread(target=self._loop, daemon=True, name='nyxora-keys')
            self.thread.start()
        elif not enabled and self.enabled_flag:
            self.enabled_flag = False
            self.shutdown()

    def shutdown(self):
        self.enabled_flag = False
        self.stop_event.set()
        if self.hook:
            self.hook.stop()
            self.hook = None
        self.buffer.reset()
        self.alerted.clear()
        while not self.events.empty():
            try:
                self.events.get_nowait()
            except queue.Empty:
                break

    # ---- processing ------------------------------------------------------------------
    def _active(self):
        s = self.store.settings()
        return s['keystrokes'] and not s['paused']

    def _loop(self):
        dirty = False
        while not self.stop_event.is_set():
            try:
                ev = self.events.get(timeout=IDLE_SECONDS)
            except queue.Empty:
                if dirty:
                    dirty = False
                    self.scan_typed()
                continue
            if not self._active():
                self.buffer.reset(); self.alerted.clear(); dirty = False
                continue
            kind = ev[0]
            if kind == 'char':
                self._check_app()
                self.buffer.add(ev[1]); dirty = True
            elif kind == 'back':
                self.buffer.backspace(); dirty = True
            elif kind == 'break':
                if dirty:
                    dirty = False
                    self.scan_typed()
                self.buffer.reset(); self.alerted.clear()
            elif kind == 'paste':
                self.scan_paste()

    def _check_app(self):
        app = foreground_app()
        if app != self.last_app:
            self.buffer.reset(); self.alerted.clear()
            self.last_app = app

    def scan_typed(self):
        if not self._active():
            return 0
        text = self.buffer.text
        if not text:
            return 0
        try:
            matches = public_matches(text, self.store.key)
        except ValueError:
            return 0
        fresh = [m for m in matches if m['fingerprint'] not in self.alerted]
        if not fresh:
            return 0
        app = self.last_app or foreground_app() or 'unknown app'
        with self.control:
            if not self._active():
                return 0
            self.store.apply('keystrokes', app + ' (typing)', 'keystrokes:' + app, matches, 'typed')
            self.alert('keystrokes', fresh, app=app)
        self.alerted.update(m['fingerprint'] for m in fresh)
        return len(fresh)

    def scan_paste(self):
        if not self._active():
            return 0
        time.sleep(0.05)                 # let the clipboard settle (e.g. app-side copy-on-paste)
        text = clipboard_text()
        if not text:
            return 0
        try:
            matches = public_matches(text, self.store.key)
        except ValueError:
            return 0
        del text
        if not matches:
            return 0
        app = foreground_app() or 'unknown app'
        with self.control:
            if not self._active():
                return 0
            self.store.apply('paste', app + ' (paste)', 'paste:' + app, matches, 'pasted')
            # short cooldown only: pasting the same secret again should warn again
            self.alert('paste', matches, app=app, cooldown=3)
        return len(matches)


# ---------------------------------------------------------------------------------------------
class WindowsHook:
    """WH_KEYBOARD_LL hook running its own message loop. The callback only translates the key and
    enqueues it, so it returns immediately (Windows removes slow hooks)."""
    WH_KEYBOARD_LL = 13
    WM_KEYDOWN, WM_SYSKEYDOWN, WM_QUIT = 0x100, 0x104, 0x12

    def __init__(self, events):
        self.events = events
        self.thread = None
        self.thread_id = None
        self.ready = threading.Event()
        self._proc = None

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name='nyxora-hook')
        self.thread.start()
        self.ready.wait(2)

    def stop(self):
        if self.thread_id:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, self.WM_QUIT, 0, 0)
        if self.thread:
            self.thread.join(timeout=2)

    def _put(self, ev):
        try:
            self.events.put_nowait(ev)
        except queue.Full:
            pass

    def _run(self):
        import ctypes
        from ctypes import wintypes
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
        user32.GetKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
        user32.GetKeyboardLayout.restype = ctypes.c_void_p
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.ToUnicodeEx.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.LPWSTR,
                                       ctypes.c_int, wintypes.UINT, ctypes.c_void_p]
        user32.ToUnicodeEx.restype = ctypes.c_int
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        down = lambda vk: bool(user32.GetAsyncKeyState(vk) & 0x8000)
        BREAKERS = {0x09, 0x0D, 0x1B, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2E}

        def translate(vk, scan):
            state = (ctypes.c_ubyte * 256)()
            if down(0x10): state[0x10] = 0x80
            if down(0x11): state[0x11] = 0x80
            if down(0x12): state[0x12] = 0x80
            if user32.GetKeyState(0x14) & 1: state[0x14] = 1
            tid = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
            hkl = user32.GetKeyboardLayout(tid)
            buf = ctypes.create_unicode_buffer(8)
            n = user32.ToUnicodeEx(vk, scan, state, buf, 8, 0x4, hkl)  # 0x4: don't disturb dead-key state
            return buf.value[:n] if n > 0 else ''

        def callback(code, wparam, lparam):
            try:
                if code == 0 and wparam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
                    info = ctypes.cast(lparam, ctypes.POINTER(KBDLL)).contents
                    vk = info.vk
                    ctrl, alt, shift, win = down(0x11), down(0x12), down(0x10), down(0x5B) or down(0x5C)
                    if (ctrl and vk == 0x56 and not alt) or (shift and vk == 0x2D and not ctrl):
                        self._put(('paste',))                       # Ctrl+V / Shift+Insert
                    elif vk == 0x08:
                        self._put(('back',))
                    elif vk in BREAKERS:
                        self._put(('break',))
                    elif win or (ctrl and not alt) or (alt and not ctrl):
                        pass                                       # shortcuts, not text (Ctrl+Alt = AltGr is text)
                    else:
                        text = translate(vk, info.scan)
                        if text and all(c >= ' ' for c in text):
                            self._put(('char', text))
            except Exception:
                pass
            return user32.CallNextHookEx(None, code, wparam, lparam)

        self._proc = HOOKPROC(callback)                            # keep a reference alive
        hook = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        self.thread_id = kernel32.GetCurrentThreadId()
        self.ready.set()
        if not hook:
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        user32.UnhookWindowsHookEx(hook)
