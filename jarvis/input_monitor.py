"""Klavye ve Mouse aktivite izleme modülü.

- keyboard ve mouse kütüphaneleriyle global aktivite sayaçları tutar.
- Gizlilik için tuş içeriği (keylog) VARSAYILAN OLARAK kaydedilmez;
  yalnızca aktivite zaman damgaları ve sayaçlar tutulur.
- Boşta kalma (idle) süresini hesaplar -> proaktif davranış için kullanılır.

NOT: Windows'ta global klavye kancaları için uygulamanın YÖNETİCİ olarak
çalıştırılması gerekebilir.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

from .logger import get_logger

log = get_logger("input")

try:
    import keyboard  # type: ignore
    _HAS_KEYBOARD = True
except Exception as exc:  # pragma: no cover
    keyboard = None  # type: ignore
    _HAS_KEYBOARD = False
    log.warning("keyboard yüklenemedi: %s", exc)

try:
    import mouse  # type: ignore
    _HAS_MOUSE = True
except Exception as exc:  # pragma: no cover
    mouse = None  # type: ignore
    _HAS_MOUSE = False
    log.warning("mouse yüklenemedi: %s", exc)


class InputMonitor:
    """Klavye/mouse aktivitesini izler (gizlilik dostu)."""

    def __init__(self, log_inputs: bool = False):
        self.log_inputs = log_inputs
        self._lock = threading.Lock()
        self._last_activity: float = time.time()
        self.key_count: int = 0
        self.click_count: int = 0
        self.scroll_count: int = 0
        self._hooked = False

    # ------------------------------------------------------------------ #
    def _on_key(self, event) -> None:
        with self._lock:
            self._last_activity = time.time()
            self.key_count += 1
        if self.log_inputs:
            # Yalnızca açıkça etkinleştirilirse — tuş adını DEBUG seviyesinde yaz
            try:
                log.debug("Tuş: %s", getattr(event, "name", "?"))
            except Exception:
                pass

    def _on_click(self, *args, **kwargs) -> None:
        with self._lock:
            self._last_activity = time.time()
            self.click_count += 1

    def _on_scroll(self, *args, **kwargs) -> None:
        with self._lock:
            self._last_activity = time.time()
            self.scroll_count += 1

    # ------------------------------------------------------------------ #
    def start(self) -> None:
        """Global dinleyicileri başlatır."""
        if self._hooked:
            return
        try:
            if _HAS_KEYBOARD:
                keyboard.on_press(self._on_key)
            if _HAS_MOUSE:
                mouse.on_click(self._on_click)
                mouse.on_scroll(self._on_scroll)
            self._hooked = True
            log.info("Girdi izleme başladı (keylog=%s).", self.log_inputs)
        except Exception as exc:  # pragma: no cover
            log.error("Girdi izleme başlatılamadı (yönetici hakkı gerekebilir): %s", exc)

    def stop(self) -> None:
        try:
            if _HAS_KEYBOARD:
                keyboard.unhook_all()
            if _HAS_MOUSE:
                mouse.unhook_all()
        except Exception:  # pragma: no cover
            pass
        self._hooked = False
        log.info("Girdi izleme durduruldu.")

    # ------------------------------------------------------------------ #
    def idle_seconds(self) -> float:
        """Son aktiviteden bu yana geçen saniye."""
        with self._lock:
            return time.time() - self._last_activity

    def activity_summary(self) -> dict:
        """Sayaç özetini döndürür."""
        with self._lock:
            return {
                "keys": self.key_count,
                "clicks": self.click_count,
                "scrolls": self.scroll_count,
                "idle_seconds": round(time.time() - self._last_activity, 1),
            }

    def reset_counts(self) -> None:
        with self._lock:
            self.key_count = 0
            self.click_count = 0
            self.scroll_count = 0
