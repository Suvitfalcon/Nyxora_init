import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from nyxora import keyboard
from nyxora.keyboard import KeystrokeMonitor, KeyBuffer
from nyxora.storage import Store

SECRET = 'ghp_' + 'A1b2C3d4' * 5

class KeyboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        self.store.set('keystrokes', True)
        self.alerts = []
        self.km = KeystrokeMonitor(self.store, threading.RLock(),
                                   lambda src, m, app=None, cooldown=20: self.alerts.append((src, len(m), cooldown)))
        self.patches = [mock.patch.object(keyboard, 'foreground_app', lambda: 'notepad.exe')]
        for p in self.patches: p.start()
    def tearDown(self):
        for p in self.patches: p.stop()
        self.store.close(); self.tmp.cleanup()

    def type_text(self, text):
        for ch in text:
            self.km.buffer.add(ch)

    def test_buffer_backspace_and_limit(self):
        b = KeyBuffer(5); b.add('abcdefgh'); self.assertEqual(b.text, 'defgh')
        b.backspace(); self.assertEqual(b.text, 'defg')

    def test_typed_secret_alerts_once(self):
        self.type_text('token = "' + SECRET + '"')
        self.assertEqual(self.km.scan_typed(), 1)
        self.assertEqual(self.km.scan_typed(), 0)          # same secret, no repeat
        self.assertEqual(self.alerts[0][0], 'keystrokes')
        self.assertEqual(self.store.snapshot()['stats']['open'], 1)

    def test_nothing_when_disabled_or_paused(self):
        self.type_text(SECRET)
        self.store.set('keystrokes', False)
        self.assertEqual(self.km.scan_typed(), 0)
        self.store.set('keystrokes', True); self.store.set('paused', True)
        self.assertEqual(self.km.scan_typed(), 0)
        self.assertEqual(self.alerts, [])

    def test_paste_alerts_every_time(self):
        with mock.patch.object(keyboard, 'clipboard_text', lambda: 'x = ' + SECRET):
            self.assertEqual(self.km.scan_paste(), 1)
            self.assertEqual(self.km.scan_paste(), 1)
        self.assertEqual([a[0] for a in self.alerts], ['paste', 'paste'])

    def test_paste_clean_text_is_silent(self):
        with mock.patch.object(keyboard, 'clipboard_text', lambda: 'hello world'):
            self.assertEqual(self.km.scan_paste(), 0)

    def test_event_loop_end_to_end(self):
        self.km.enabled_flag = True
        t = threading.Thread(target=self.km._loop, daemon=True); t.start()
        for ch in 'api_key = "NyxoraSyntheticValue987654321"':
            self.km.events.put(('char', ch))
        time.sleep(keyboard.IDLE_SECONDS + 0.6)             # typing pause -> scan
        self.assertEqual([a[0] for a in self.alerts], ['keystrokes'])
        with mock.patch.object(keyboard, 'clipboard_text', lambda: SECRET):
            self.km.events.put(('paste',)); time.sleep(0.5)
        self.assertEqual([a[0] for a in self.alerts], ['keystrokes', 'paste'])
        self.km.shutdown(); t.join(2)

if __name__ == '__main__':
    unittest.main()
