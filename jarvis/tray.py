"""System Tray (Sistem Tepsisi) modülü.

pystray ile arka planda çalışan bir tepsi simgesi ve sağ tık menüsü sağlar.
Menü: Aktif/Pasif geçiş, Ekranı analiz et, Durumu göster, Çıkış.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional

from .logger import get_logger

log = get_logger("tray")

try:
    import pystray  # type: ignore
    from pystray import MenuItem as Item, Menu  # type: ignore
    from PIL import Image, ImageDraw  # type: ignore
    _HAS_TRAY = True
except Exception as exc:  # pragma: no cover
    pystray = None  # type: ignore
    _HAS_TRAY = False
    log.warning("pystray/Pillow yüklenemedi, tepsi simgesi devre dışı: %s", exc)


def _make_icon_image(active: bool = True):
    """Basit bir daire ikon oluşturur (aktif: camgöbeği, pasif: gri)."""
    size = 64
    img = Image.new("RGB", (size, size), (15, 17, 26))
    draw = ImageDraw.Draw(img)
    color = (0, 200, 255) if active else (110, 110, 110)
    draw.ellipse((8, 8, size - 8, size - 8), fill=color)
    draw.ellipse((22, 22, size - 22, size - 22), fill=(15, 17, 26))
    return img


class TrayIcon:
    """Tepsi simgesini yönetir."""

    def __init__(
        self,
        name: str = "Jarvis",
        on_toggle: Optional[Callable[[], None]] = None,
        on_analyze: Optional[Callable[[], None]] = None,
        on_status: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
        is_active_getter: Optional[Callable[[], bool]] = None,
    ):
        self.name = name
        self.on_toggle = on_toggle
        self.on_analyze = on_analyze
        self.on_status = on_status
        self.on_quit = on_quit
        self.is_active_getter = is_active_getter or (lambda: True)
        self._icon = None
        self.enabled = _HAS_TRAY

    def _build_menu(self):
        def active_text(_item):
            return "● Aktif (tıkla: pasif yap)" if self.is_active_getter() else "○ Pasif (tıkla: aktif yap)"

        return Menu(
            Item(active_text, self._handle_toggle),
            Item("Ekranı Analiz Et", self._handle_analyze),
            Item("Durumu Göster", self._handle_status),
            Menu.SEPARATOR,
            Item("Çıkış", self._handle_quit),
        )

    # --- Menü işleyiciler ---
    def _handle_toggle(self, icon, item):
        if self.on_toggle:
            self.on_toggle()
        self.update_icon()

    def _handle_analyze(self, icon, item):
        if self.on_analyze:
            threading.Thread(target=self.on_analyze, daemon=True).start()

    def _handle_status(self, icon, item):
        if self.on_status:
            threading.Thread(target=self.on_status, daemon=True).start()

    def _handle_quit(self, icon, item):
        if self.on_quit:
            self.on_quit()
        try:
            icon.stop()
        except Exception:
            pass

    # --- Yaşam döngüsü ---
    def update_icon(self) -> None:
        if self._icon is not None:
            try:
                self._icon.icon = _make_icon_image(self.is_active_getter())
                self._icon.title = f"{self.name} - {'Aktif' if self.is_active_getter() else 'Pasif'}"
                self._icon.update_menu()
            except Exception:
                pass

    def run(self) -> None:
        """Bloklayıcı: tepsi döngüsünü başlatır (ana thread'de çağrılmalı)."""
        if not self.enabled:
            log.warning("Tepsi simgesi kullanılamıyor.")
            return
        self._icon = pystray.Icon(
            self.name,
            icon=_make_icon_image(self.is_active_getter()),
            title=self.name,
            menu=self._build_menu(),
        )
        log.info("Tepsi simgesi çalışıyor.")
        self._icon.run()

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass

    def notify(self, message: str, title: Optional[str] = None) -> None:
        """Tepsi bildirimi gösterir (destekleniyorsa)."""
        if self._icon is not None:
            try:
                self._icon.notify(message, title or self.name)
            except Exception:
                pass
