"""Sistem ve Pencere İzleme modülü.

- pygetwindow ile aktif pencere ve açık pencere başlıkları.
- psutil ile çalışan süreçler ve sistem kaynakları (CPU/RAM).
- Aktif uygulama değiştiğinde callback tetikler.
"""
from __future__ import annotations

import threading
from typing import Callable, Dict, List, Optional

from .logger import get_logger

log = get_logger("system")

try:
    import pygetwindow as gw  # type: ignore
    _HAS_GW = True
except Exception as exc:  # pragma: no cover
    gw = None  # type: ignore
    _HAS_GW = False
    log.warning("pygetwindow yüklenemedi: %s", exc)

try:
    import psutil  # type: ignore
    _HAS_PSUTIL = True
except Exception as exc:  # pragma: no cover
    psutil = None  # type: ignore
    _HAS_PSUTIL = False
    log.warning("psutil yüklenemedi: %s", exc)


class SystemMonitor:
    """Açık pencereleri ve sistem durumunu izler."""

    def __init__(self, poll_interval: int = 5):
        self.poll_interval = poll_interval
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._last_active_title: str = ""

    # ------------------------------------------------------------------ #
    # Pencere bilgileri
    # ------------------------------------------------------------------ #
    def get_active_window_title(self) -> str:
        """Şu anda odakta olan pencerenin başlığı."""
        if not _HAS_GW:
            return ""
        try:
            win = gw.getActiveWindow()
            if win is None:
                return ""
            # Sürüme göre str veya nesne dönebilir
            return getattr(win, "title", str(win)) or ""
        except Exception as exc:  # pragma: no cover
            log.debug("Aktif pencere alınamadı: %s", exc)
            return ""

    def get_open_window_titles(self) -> List[str]:
        """Boş olmayan tüm pencere başlıkları."""
        if not _HAS_GW:
            return []
        try:
            titles = [t for t in gw.getAllTitles() if t and t.strip()]
            # Tekrarları kaldır, sırayı koru
            seen, unique = set(), []
            for t in titles:
                if t not in seen:
                    seen.add(t)
                    unique.append(t)
            return unique
        except Exception as exc:  # pragma: no cover
            log.debug("Pencere listesi alınamadı: %s", exc)
            return []

    # ------------------------------------------------------------------ #
    # Süreç ve kaynak bilgileri
    # ------------------------------------------------------------------ #
    def get_running_apps(self, limit: int = 25) -> List[str]:
        """Çalışan uygulama isimleri (benzersiz)."""
        if not _HAS_PSUTIL:
            return []
        try:
            names = set()
            for proc in psutil.process_iter(["name"]):
                name = proc.info.get("name")
                if name:
                    names.add(name)
            return sorted(names)[:limit]
        except Exception as exc:  # pragma: no cover
            log.debug("Süreç listesi alınamadı: %s", exc)
            return []

    def get_system_stats(self) -> Dict[str, float]:
        """CPU ve RAM kullanımı."""
        if not _HAS_PSUTIL:
            return {}
        try:
            return {
                "cpu_percent": psutil.cpu_percent(interval=0.2),
                "ram_percent": psutil.virtual_memory().percent,
            }
        except Exception as exc:  # pragma: no cover
            log.debug("Sistem istatistiği alınamadı: %s", exc)
            return {}

    def snapshot(self) -> Dict[str, object]:
        """İzleme bağlamı için anlık sistem özeti."""
        return {
            "active_window": self.get_active_window_title(),
            "open_windows": self.get_open_window_titles()[:15],
            "running_apps": self.get_running_apps(),
            "stats": self.get_system_stats(),
        }

    # ------------------------------------------------------------------ #
    # Aktif uygulama değişimi izleme
    # ------------------------------------------------------------------ #
    def start_watching_active_window(
        self, on_change: Callable[[str, str], None]
    ) -> None:
        """Aktif pencere değiştiğinde on_change(eski, yeni) çağrılır."""
        if self._thread is not None:
            return

        def _loop():
            log.info("Aktif pencere izleme başladı.")
            while not self._stop.is_set():
                title = self.get_active_window_title()
                if title and title != self._last_active_title:
                    old = self._last_active_title
                    self._last_active_title = title
                    try:
                        on_change(old, title)
                    except Exception as exc:  # pragma: no cover
                        log.error("Pencere değişim callback hatası: %s", exc)
                self._stop.wait(self.poll_interval)

        self._stop.clear()
        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        log.info("Sistem izleme durduruldu.")
