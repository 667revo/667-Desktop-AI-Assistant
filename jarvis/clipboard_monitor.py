"""Pano (Clipboard) okuma/izleme modülü.

- pyperclip ile clipboard içeriğini okur ve yazar.
- İçerik değiştiğinde callback tetikleyebilir.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional

from .logger import get_logger

log = get_logger("clipboard")

try:
    import pyperclip  # type: ignore
    _HAS_PYPERCLIP = True
except Exception as exc:  # pragma: no cover
    pyperclip = None  # type: ignore
    _HAS_PYPERCLIP = False
    log.warning("pyperclip yüklenemedi: %s", exc)


class ClipboardMonitor:
    """Pano içeriğini okur ve değişimleri izler."""

    def __init__(self, poll_interval: int = 2):
        self.enabled = _HAS_PYPERCLIP
        self.poll_interval = poll_interval
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._last_content: str = ""

    def read(self) -> str:
        """Mevcut pano içeriğini döndürür."""
        if not self.enabled:
            return ""
        try:
            return pyperclip.paste() or ""
        except Exception as exc:  # pragma: no cover
            log.debug("Pano okunamadı: %s", exc)
            return ""

    def write(self, text: str) -> bool:
        """Panoya metin yazar."""
        if not self.enabled:
            return False
        try:
            pyperclip.copy(text)
            return True
        except Exception as exc:  # pragma: no cover
            log.error("Panoya yazılamadı: %s", exc)
            return False

    def start_watching(self, on_change: Callable[[str], None]) -> None:
        """Pano içeriği değiştiğinde on_change(yeni_içerik) çağrılır."""
        if not self.enabled or self._thread is not None:
            return
        self._last_content = self.read()

        def _loop():
            log.info("Pano izleme başladı.")
            while not self._stop.is_set():
                content = self.read()
                if content and content != self._last_content:
                    self._last_content = content
                    try:
                        on_change(content)
                    except Exception as exc:  # pragma: no cover
                        log.error("Pano callback hatası: %s", exc)
                self._stop.wait(self.poll_interval)

        self._stop.clear()
        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        log.info("Pano izleme durduruldu.")
