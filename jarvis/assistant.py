"""Jarvis Asistanı - Ana Orkestratör.

Tüm modülleri bir araya getirir:
- Sesli komut dinleme (wake word: "Jarvis")
- Hotkey'ler (aktif/pasif, bas-konuş, çıkış)
- Sürekli izleme (ekran, pencere, girdi, pano)
- Proaktif öneriler
- Eylem ajanı (sistem kontrolü)
- System tray entegrasyonu
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, Optional

from .agent import JarvisAgent
from .clipboard_monitor import ClipboardMonitor
from .config import Config
from .input_monitor import InputMonitor
from .llm_client import RouteLLMClient
from .logger import get_logger, setup_logging
from .proactive import ProactiveEngine
from .screen_monitor import ScreenMonitor
from .speech import SpeechToText, TextToSpeech
from .system_control import SystemController
from .system_monitor import SystemMonitor
from .tray import TrayIcon

try:
    import keyboard  # type: ignore
    _HAS_KEYBOARD = True
except Exception:
    keyboard = None  # type: ignore
    _HAS_KEYBOARD = False


class JarvisAssistant:
    """Masaüstü asistanının merkezi denetleyicisi."""

    def __init__(self, config: Optional[Config] = None):
        self.cfg = config or Config.load()
        self.log = setup_logging(
            log_dir=self.cfg.get("logging", "log_dir", default="logs"),
            level=self.cfg.get("logging", "level", default="INFO"),
        )

        self.name = self.cfg.get("assistant", "name", default="Jarvis")
        self.wake_word = self.cfg.get("assistant", "wake_word", default="jarvis").lower()
        self.personality = self.cfg.get("assistant", "personality", default="")

        # Durum bayrakları
        self.active = True              # asistan aktif mi (proaktif + wake-word)
        self._running = True
        self._stop_event = threading.Event()

        # --- Bileşenleri kur ---
        self._init_components()

    # ------------------------------------------------------------------ #
    def _init_components(self) -> None:
        api = self.cfg.data["api"]
        self.llm = RouteLLMClient(
            api_key=api.get("api_key", ""),
            base_url=api.get("base_url"),
            model=api.get("model", "route-llm"),
            vision_model=api.get("vision_model", "route-llm"),
            max_tokens=api.get("max_tokens", 1024),
            temperature=api.get("temperature", 0.6),
            timeout=api.get("timeout_seconds", 60),
        )

        a = self.cfg.data["assistant"]
        self.tts = TextToSpeech(
            rate=a.get("tts_rate", 175),
            volume=a.get("tts_volume", 1.0),
            voice_hint=a.get("tts_voice_hint", "turkish"),
        )
        self.stt = SpeechToText(language=a.get("language", "tr-TR"))

        mon = self.cfg.data["monitoring"]
        self.screen = ScreenMonitor(
            max_width=mon.get("screenshot_max_width", 1280),
            capture_interval=mon.get("screen_capture_interval_seconds", 15),
        )
        self.system = SystemMonitor(
            poll_interval=mon.get("window_poll_interval_seconds", 5)
        )
        self.inputs = InputMonitor(
            log_inputs=self.cfg.get("logging", "log_inputs", default=False)
        )
        self.clipboard = ClipboardMonitor()

        self.controller = SystemController(security=self.cfg.data.get("security", {}))

        self.agent = JarvisAgent(
            llm=self.llm,
            controller=self.controller,
            screen_monitor=self.screen,
            clipboard=self.clipboard,
            personality=self.personality,
        )

        prox = self.cfg.data["proactive"]
        self.proactive_enabled = prox.get("enabled", True)
        self.proactive = ProactiveEngine(
            llm=self.llm,
            personality=self.personality,
            min_interval=prox.get("min_seconds_between_suggestions", 180),
            speak_callback=(self.speak if prox.get("speak_suggestions", True) else None),
        )

        # Tepsi simgesi
        self.tray = TrayIcon(
            name=self.name,
            on_toggle=self.toggle_active,
            on_analyze=self.analyze_screen_now,
            on_status=self.announce_status,
            on_quit=self.shutdown,
            is_active_getter=lambda: self.active,
        )

    # ------------------------------------------------------------------ #
    # Konuşma yardımcıları
    # ------------------------------------------------------------------ #
    def speak(self, text: str, block: bool = False) -> None:
        if not text:
            return
        self.log.info("[JARVIS] %s", text)
        self.tts.speak(text, block=block)

    # ------------------------------------------------------------------ #
    # Bağlam toplama
    # ------------------------------------------------------------------ #
    def gather_context(self, include_clipboard: bool = True) -> Dict[str, Any]:
        ctx = self.system.snapshot()
        if include_clipboard:
            ctx["clipboard"] = self.clipboard.read()[:300]
        ctx["idle_seconds"] = round(self.inputs.idle_seconds(), 1)
        ctx["activity"] = self.inputs.activity_summary()
        return ctx

    # ------------------------------------------------------------------ #
    # Komut işleme
    # ------------------------------------------------------------------ #
    def process_command(self, text: str) -> None:
        """Bir kullanıcı komutunu işler ve yanıtı seslendirir."""
        if not text:
            return
        self.log.info("[KULLANICI] %s", text)
        cleaned = self._strip_wake_word(text)

        # Yerleşik hızlı komutlar
        low = cleaned.lower().strip()
        if low in ("kapat kendini", "çık", "kapan", "uyu"):
            self.speak("Görüşmek üzere efendim.", block=True)
            self.shutdown()
            return

        context = self.gather_context()
        try:
            reply = self.agent.handle(cleaned, context)
        except Exception as exc:
            self.log.error("Komut işleme hatası: %s", exc)
            reply = "Üzgünüm efendim, komutu işlerken bir sorun oluştu."
        self.speak(reply)

    def _strip_wake_word(self, text: str) -> str:
        low = text.lower()
        if self.wake_word in low:
            idx = low.find(self.wake_word)
            return text[idx + len(self.wake_word):].strip(" ,.!?") or text
        return text

    # ------------------------------------------------------------------ #
    # Sesli komut döngüsü (wake word)
    # ------------------------------------------------------------------ #
    def _voice_loop(self) -> None:
        if not self.stt.enabled:
            self.log.warning("STT devre dışı; sesli komut döngüsü başlatılmadı.")
            return
        self.log.info("Sesli komut döngüsü başladı. Uyandırma kelimesi: '%s'", self.wake_word)
        while not self._stop_event.is_set():
            if not self.active:
                self._stop_event.wait(1.0)
                continue
            text = self.stt.listen(timeout=4.0, phrase_time_limit=6.0)
            if not text:
                continue
            low = text.lower()
            if self.wake_word in low:
                self.speak("Efendim?", block=True)
                command = self.stt.listen(timeout=6.0, phrase_time_limit=10.0)
                if command:
                    self.process_command(command)
                else:
                    self.speak("Sizi duyamadım efendim.")

    def listen_once_ptt(self) -> None:
        """Bas-konuş: tek seferlik komut dinler (wake word gerekmez)."""
        if not self.stt.enabled:
            self.speak("Mikrofon kullanılamıyor efendim.")
            return
        self.speak("Dinliyorum.", block=True)
        command = self.stt.listen(timeout=6.0, phrase_time_limit=10.0)
        if command:
            self.process_command(command)
        else:
            self.speak("Bir şey duyamadım efendim.")

    # ------------------------------------------------------------------ #
    # Proaktif izleme döngüsü
    # ------------------------------------------------------------------ #
    def _on_active_window_change(self, old: str, new: str) -> None:
        self.log.info("Aktif pencere değişti: %r -> %r", old, new)
        if not (self.active and self.proactive_enabled):
            return
        if self.cfg.get("proactive", "analyze_screen_on_app_switch", default=True):
            ctx = self.gather_context()
            # Hafif: pencere/pano bağlamıyla öneri dene
            threading.Thread(
                target=self.proactive.maybe_suggest, args=(ctx,), daemon=True
            ).start()

    def _proactive_loop(self) -> None:
        """Periyodik olarak bağlamı değerlendirir."""
        interval = max(30, self.cfg.get("proactive", "min_seconds_between_suggestions", default=180) // 2)
        while not self._stop_event.is_set():
            self._stop_event.wait(interval)
            if self._stop_event.is_set():
                break
            if self.active and self.proactive_enabled and self.cfg.is_api_configured():
                try:
                    ctx = self.gather_context()
                    self.proactive.maybe_suggest(ctx)
                except Exception as exc:  # pragma: no cover
                    self.log.error("Proaktif döngü hatası: %s", exc)

    # ------------------------------------------------------------------ #
    # Tepsi/hotkey eylemleri
    # ------------------------------------------------------------------ #
    def toggle_active(self) -> None:
        self.active = not self.active
        state = "aktif" if self.active else "pasif"
        self.log.info("Durum değişti: %s", state)
        self.speak(f"{self.name} {state} moda geçti.")
        if self.tray:
            self.tray.update_icon()

    def analyze_screen_now(self) -> None:
        self.speak("Ekranı inceliyorum efendim.", block=True)
        result = self.agent._analyze_screen()
        self.speak(result)

    def announce_status(self) -> None:
        stats = self.system.get_system_stats()
        active_win = self.system.get_active_window_title()
        msg = (
            f"Durum: {'aktif' if self.active else 'pasif'}. "
            f"CPU yüzde {stats.get('cpu_percent', '?')}, "
            f"RAM yüzde {stats.get('ram_percent', '?')}. "
            f"Aktif pencere: {active_win or 'bilinmiyor'}."
        )
        self.speak(msg)

    # ------------------------------------------------------------------ #
    # Hotkey kaydı
    # ------------------------------------------------------------------ #
    def _register_hotkeys(self) -> None:
        if not _HAS_KEYBOARD:
            self.log.warning("keyboard kütüphanesi yok; hotkey'ler devre dışı.")
            return
        hk = self.cfg.data["hotkeys"]
        try:
            keyboard.add_hotkey(hk.get("toggle_active", "ctrl+shift+j"), self.toggle_active)
            keyboard.add_hotkey(hk.get("push_to_talk", "ctrl+shift+space"),
                                lambda: threading.Thread(target=self.listen_once_ptt, daemon=True).start())
            keyboard.add_hotkey(hk.get("quit", "ctrl+shift+q"), self.shutdown)
            self.log.info(
                "Hotkey'ler kaydedildi: aktif/pasif=%s, bas-konuş=%s, çıkış=%s",
                hk.get("toggle_active"), hk.get("push_to_talk"), hk.get("quit"),
            )
        except Exception as exc:  # pragma: no cover
            self.log.error("Hotkey kaydı başarısız (yönetici hakkı gerekebilir): %s", exc)

    # ------------------------------------------------------------------ #
    # Başlat / durdur
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        self.log.info("=== %s başlatılıyor ===", self.name)

        if not self.cfg.is_api_configured():
            self.log.warning(
                "API anahtarı yapılandırılmamış! config.json -> api.api_key "
                "veya ABACUS_ROUTE_LLM_API_KEY ortam değişkenini ayarlayın."
            )

        # İzleyicileri başlat
        mon = self.cfg.data["monitoring"]
        if mon.get("enable_input_monitor", True):
            self.inputs.start()
        if mon.get("enable_clipboard_monitor", True):
            self.clipboard.start_watching(self._on_clipboard_change)
        if mon.get("enable_window_monitor", True):
            self.system.start_watching_active_window(self._on_active_window_change)

        # Hotkey'ler
        self._register_hotkeys()

        # Arka plan döngüleri
        threading.Thread(target=self._voice_loop, daemon=True).start()
        threading.Thread(target=self._proactive_loop, daemon=True).start()

        # Karşılama
        self.speak(f"{self.name} hizmetinizde efendim. Beni 'Jarvis' diyerek çağırabilirsiniz.")

        # Tepsi simgesi (bloklayıcı) — ana thread'de çalışır
        if self.tray.enabled:
            self.tray.run()
        else:
            # Tepsi yoksa konsol modunda bekle
            self.log.info("Tepsi simgesi yok; konsol modunda çalışıyor. Çıkış için Ctrl+C.")
            try:
                while self._running and not self._stop_event.is_set():
                    time.sleep(1)
            except KeyboardInterrupt:
                self.shutdown()

    def _on_clipboard_change(self, content: str) -> None:
        self.log.debug("Pano değişti (%d karakter).", len(content))

    def shutdown(self) -> None:
        if not self._running:
            return
        self.log.info("=== %s kapatılıyor ===", self.name)
        self._running = False
        self._stop_event.set()
        try:
            self.screen.stop()
            self.system.stop()
            self.inputs.stop()
            self.clipboard.stop()
        except Exception:
            pass
        if _HAS_KEYBOARD:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass
        try:
            self.tray.stop()
        except Exception:
            pass
