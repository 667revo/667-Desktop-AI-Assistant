"""Türkçe Sesli Komut (STT) ve Sesli Yanıt (TTS) modülü.

- STT: speech_recognition + Google Web Speech API (tr-TR), mikrofon girişi.
- TTS: pyttsx3 (Windows SAPI5) ile offline Türkçe seslendirme.

Kütüphaneler yüklü değilse modül zarifçe devre dışı kalır (None döndürür)
ve uygulama çökmeden çalışmaya devam eder.
"""
from __future__ import annotations

import threading
from typing import Optional

from .logger import get_logger

log = get_logger("speech")

# --- İsteğe bağlı bağımlılıklar güvenli içe aktarma ---
try:
    import speech_recognition as sr  # type: ignore
    _HAS_SR = True
except Exception as exc:  # pragma: no cover
    sr = None  # type: ignore
    _HAS_SR = False
    log.warning("speech_recognition yüklenemedi: %s", exc)

try:
    import pyttsx3  # type: ignore
    _HAS_TTS = True
except Exception as exc:  # pragma: no cover
    pyttsx3 = None  # type: ignore
    _HAS_TTS = False
    log.warning("pyttsx3 yüklenemedi: %s", exc)


class TextToSpeech:
    """Türkçe metinden konuşmaya. Thread-safe seslendirme sırası kullanır."""

    def __init__(self, rate: int = 175, volume: float = 1.0, voice_hint: str = "turkish"):
        self.enabled = _HAS_TTS
        self._lock = threading.Lock()
        self._engine = None
        self.rate = rate
        self.volume = volume
        self.voice_hint = voice_hint.lower()
        if self.enabled:
            self._init_engine()

    def _init_engine(self) -> None:
        try:
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self.rate)
            self._engine.setProperty("volume", self.volume)
            self._select_turkish_voice()
            log.info("TTS motoru başlatıldı.")
        except Exception as exc:  # pragma: no cover
            log.error("TTS motoru başlatılamadı: %s", exc)
            self.enabled = False

    def _select_turkish_voice(self) -> None:
        """Sistemde Türkçe ses varsa onu seçer (örn. Microsoft Tolga)."""
        try:
            voices = self._engine.getProperty("voices")
            for voice in voices:
                meta = f"{voice.id} {getattr(voice, 'name', '')}".lower()
                langs = ""
                try:
                    langs = " ".join(
                        l.decode() if isinstance(l, bytes) else str(l)
                        for l in getattr(voice, "languages", [])
                    ).lower()
                except Exception:
                    langs = ""
                if (
                    "tr" in meta
                    or "turk" in meta
                    or "tolga" in meta
                    or self.voice_hint in meta
                    or "tr" in langs
                ):
                    self._engine.setProperty("voice", voice.id)
                    log.info("Türkçe ses seçildi: %s", getattr(voice, "name", voice.id))
                    return
            log.warning(
                "Türkçe ses bulunamadı; varsayılan ses kullanılacak. "
                "Windows Ayarlar > Zaman ve Dil > Konuşma'dan Türkçe ses ekleyin."
            )
        except Exception as exc:  # pragma: no cover
            log.error("Ses seçimi başarısız: %s", exc)

    def speak(self, text: str, block: bool = True) -> None:
        """Verilen metni seslendirir."""
        if not self.enabled or not text:
            log.info("[TTS devre dışı] %s", text)
            return

        def _run():
            with self._lock:
                try:
                    self._engine.say(text)
                    self._engine.runAndWait()
                except RuntimeError:
                    # runAndWait sırasında çakışma olursa motoru yeniden başlat
                    try:
                        self._init_engine()
                        self._engine.say(text)
                        self._engine.runAndWait()
                    except Exception as exc:  # pragma: no cover
                        log.error("TTS tekrar denemesi başarısız: %s", exc)
                except Exception as exc:  # pragma: no cover
                    log.error("Seslendirme hatası: %s", exc)

        if block:
            _run()
        else:
            threading.Thread(target=_run, daemon=True).start()


class SpeechToText:
    """Türkçe mikrofon girişini metne çevirir."""

    def __init__(self, language: str = "tr-TR", energy_threshold: int = 300):
        self.enabled = _HAS_SR
        self.language = language
        self.recognizer = None
        self.microphone = None
        if self.enabled:
            try:
                self.recognizer = sr.Recognizer()
                self.recognizer.energy_threshold = energy_threshold
                self.recognizer.dynamic_energy_threshold = True
                self.recognizer.pause_threshold = 0.8
                self.microphone = sr.Microphone()
                self._calibrate()
            except Exception as exc:  # pragma: no cover
                log.error("Mikrofon başlatılamadı: %s", exc)
                self.enabled = False

    def _calibrate(self) -> None:
        try:
            with self.microphone as source:
                log.info("Ortam gürültüsü kalibre ediliyor...")
                self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
        except Exception as exc:  # pragma: no cover
            log.warning("Gürültü kalibrasyonu başarısız: %s", exc)

    def listen(self, timeout: float = 5.0, phrase_time_limit: float = 8.0) -> Optional[str]:
        """Bir konuşma yakalar ve metne çevirir. Sessizlikte None döner."""
        if not self.enabled:
            return None
        try:
            with self.microphone as source:
                audio = self.recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=phrase_time_limit
                )
        except sr.WaitTimeoutError:
            return None
        except Exception as exc:  # pragma: no cover
            log.error("Dinleme hatası: %s", exc)
            return None

        try:
            text = self.recognizer.recognize_google(audio, language=self.language)
            log.info("Algılanan metin: %s", text)
            return text
        except sr.UnknownValueError:
            log.debug("Konuşma anlaşılamadı.")
            return None
        except sr.RequestError as exc:
            log.error("STT servis hatası: %s", exc)
            return None
