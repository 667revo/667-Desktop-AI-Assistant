"""Ekran İzleme modülü.

- mss ile hızlı ekran görüntüsü alır.
- Pillow ile yeniden boyutlandırır ve JPEG baytlarına çevirir (API'ye göndermek için).
- Belirli aralıklarla arka planda ekran görüntüsü alır (thread).
- LLM görsel analizi için yardımcı sunar.
"""
from __future__ import annotations

import io
import threading
import time
from typing import Callable, Optional

from .logger import get_logger

log = get_logger("screen")

try:
    import mss  # type: ignore
    _HAS_MSS = True
except Exception as exc:  # pragma: no cover
    mss = None  # type: ignore
    _HAS_MSS = False
    log.warning("mss yüklenemedi: %s", exc)

try:
    from PIL import Image  # type: ignore
    _HAS_PIL = True
except Exception as exc:  # pragma: no cover
    Image = None  # type: ignore
    _HAS_PIL = False
    log.warning("Pillow yüklenemedi: %s", exc)


class ScreenMonitor:
    """Ekran görüntüsü alma ve periyodik izleme."""

    def __init__(self, max_width: int = 1280, capture_interval: int = 15):
        self.enabled = _HAS_MSS and _HAS_PIL
        self.max_width = max_width
        self.capture_interval = capture_interval
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._last_capture_ts: float = 0.0
        if not self.enabled:
            log.warning("Ekran izleme devre dışı (mss/Pillow eksik).")

    # ------------------------------------------------------------------ #
    def capture(self, monitor_index: int = 0) -> Optional[bytes]:
        """Tek bir ekran görüntüsü alır ve JPEG baytları döndürür.

        monitor_index=0 -> tüm ekranlar (birleşik). 1 -> birincil ekran.
        """
        if not self.enabled:
            return None
        try:
            with mss.mss() as sct:
                monitors = sct.monitors
                idx = monitor_index if monitor_index < len(monitors) else 0
                raw = sct.grab(monitors[idx])
                img = Image.frombytes("RGB", raw.size, raw.rgb)
                img = self._resize(img)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=70)
                self._last_capture_ts = time.time()
                return buf.getvalue()
        except Exception as exc:  # pragma: no cover
            log.error("Ekran görüntüsü alınamadı: %s", exc)
            return None

    def capture_to_file(self, path: str, monitor_index: int = 0) -> bool:
        """Ekran görüntüsünü dosyaya kaydeder."""
        data = self.capture(monitor_index)
        if data is None:
            return False
        try:
            with open(path, "wb") as fh:
                fh.write(data)
            return True
        except OSError as exc:
            log.error("Görüntü dosyaya yazılamadı: %s", exc)
            return False

    def _resize(self, img):
        """Görüntüyü max_width'e göre orantılı küçültür."""
        w, h = img.size
        if w > self.max_width:
            ratio = self.max_width / float(w)
            img = img.resize((self.max_width, int(h * ratio)))
        return img

    # ------------------------------------------------------------------ #
    # Periyodik arka plan izleme
    # ------------------------------------------------------------------ #
    def start_periodic(self, on_capture: Callable[[bytes], None]) -> None:
        """Belirli aralıklarla ekran görüntüsü alıp callback'e iletir."""
        if not self.enabled or self._thread is not None:
            return

        def _loop():
            log.info("Periyodik ekran izleme başladı (%s sn).", self.capture_interval)
            while not self._stop.is_set():
                data = self.capture()
                if data is not None:
                    try:
                        on_capture(data)
                    except Exception as exc:  # pragma: no cover
                        log.error("Ekran callback hatası: %s", exc)
                self._stop.wait(self.capture_interval)

        self._stop.clear()
        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        log.info("Ekran izleme durduruldu.")
