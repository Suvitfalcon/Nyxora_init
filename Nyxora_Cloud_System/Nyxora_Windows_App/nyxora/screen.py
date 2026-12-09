"""Screen OCR source.

Captures the visible screen, extracts the on-screen text with an OCR engine, and hands that
text to the local scanner. The screenshot and the extracted text are discarded immediately;
only masked findings (type, location, one-way fingerprint) are ever kept, exactly like every
other Nyxora source. Nothing leaves the machine.

OCR backends, in order of preference:
  1. rapidocr  -> rapidocr-onnxruntime: a self-contained, cross-platform OCR engine that installs
                  with one plain `pip install rapidocr-onnxruntime` (no Windows runtime, no separate
                  program, models bundled, works fully offline). This is the default.
  2. winocr    -> the OCR built into Windows (pip install winocr).
  3. pytesseract -> the Tesseract engine (install Tesseract, then pip install pytesseract).

If no OCR backend is present, the source reports what to install and stays idle instead of
failing. Screen capture additionally needs `mss`; the uploaded-screenshot guard does not.
"""
from __future__ import annotations
import importlib


class ScreenReader:
    def __init__(self):
        self.mss = None
        self.backend = None          # 'rapidocr' | 'winocr' | 'tesseract' | None
        self._rapid = None           # RapidOCR instance, built lazily on first use
        self._rapid_cls = None
        self._winocr = None
        self._pt = None
        self._reason = ""
        self._detect()

    def _detect(self):
        try:
            self.mss = importlib.import_module("mss")
        except Exception:
            self.mss = None
        # 1) Prefer the self-contained, cross-platform engine (one pip install, no system binaries).
        try:
            mod = importlib.import_module("rapidocr_onnxruntime")
            self._rapid_cls = getattr(mod, "RapidOCR")
            self.backend = "rapidocr"
        except Exception:
            self._rapid_cls = None
            # 2) Windows built-in OCR.
            try:
                self._winocr = importlib.import_module("winocr")
                self.backend = "winocr"
            except Exception:
                self._winocr = None
                # 3) Tesseract.
                try:
                    self._pt = importlib.import_module("pytesseract")
                    self._pt.get_tesseract_version()   # raises if the Tesseract program is missing
                    self.backend = "tesseract"
                except Exception:
                    self._pt = None
                    self.backend = None
        if not self.backend:
            self._reason = ("Screen OCR needs an engine. Install the bundled one with:  "
                            "pip install rapidocr-onnxruntime   (works on any OS, nothing else needed).")
        elif not self.mss:
            # An OCR engine is present; only live screen capture needs mss. The screenshot-upload
            # guard works without it.
            self._reason = ("Live screen capture also needs the mss package:  pip install mss  "
                            "(the screenshot-upload guard already works).")
        else:
            self._reason = ""

    def available(self) -> bool:
        return bool(self.mss and self.backend)

    def reason(self) -> str:
        return self._reason

    def _capture(self):
        """Grab the primary monitor as a PIL image."""
        from PIL import Image
        with self.mss.mss() as sct:
            monitor = sct.monitors[1]            # [0] is the virtual all-screens box; [1] is primary
            shot = sct.grab(monitor)
            return Image.frombytes("RGB", shot.size, shot.rgb)

    def ocr_image(self, img) -> str:
        """Run OCR on a PIL image. Used by read(), the screenshot guard, and the tests."""
        if self.backend == "rapidocr":
            try:
                import numpy as np
                if self._rapid is None:
                    self._rapid = self._rapid_cls()        # loads bundled models once
                arr = np.array(img.convert("RGB"))
                result, _ = self._rapid(arr)
                if not result:
                    return ""
                return "\n".join(line[1] for line in result if len(line) > 1)
            except Exception:
                return ""
        if self.backend == "tesseract":
            # Grayscale + sparse-text page mode (psm 11) is noticeably faster than the default
            # on a full screenshot, with little accuracy loss on the lines we care about.
            try:
                gray = img.convert("L")
            except Exception:
                gray = img
            try:
                return self._pt.image_to_string(gray, config="--oem 1 --psm 11")
            except Exception:
                return self._pt.image_to_string(gray)
        if self.backend == "winocr":
            # winocr exposes a synchronous helper; fall back to the async API if needed.
            try:
                result = self._winocr.recognize_pil_sync(img, lang="en")
            except AttributeError:
                import asyncio
                result = asyncio.run(self._winocr.recognize_pil(img, lang="en"))
            if isinstance(result, dict):
                return result.get("text", "")
            return getattr(result, "text", "") or str(result)
        return ""

    def read(self) -> str:
        """Capture the screen and return the extracted text. Returns '' if unavailable."""
        if not self.available():
            return ""
        img = None
        try:
            img = self._capture()
            return self.ocr_image(img)
        except Exception:
            return ""
        finally:
            del img
