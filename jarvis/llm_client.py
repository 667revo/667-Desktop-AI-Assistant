"""Abacus AI Route LLM API istemcisi.

OpenAI uyumlu /v1/chat/completions uç noktasını kullanır.
Hem metin hem de görüntü (vision) destekli sohbet sağlar.

Base URL : https://routellm.abacus.ai/v1
Auth     : Authorization: Bearer <API_KEY>
Model    : route-llm  (otomatik model yönlendirme)
"""
from __future__ import annotations

import base64
import json
from typing import Any, Dict, List, Optional

import requests

from .logger import get_logger

log = get_logger("llm")


class RouteLLMClient:
    """Route LLM API ile konuşmak için ince bir sarmalayıcı (wrapper)."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://routellm.abacus.ai/v1",
        model: str = "route-llm",
        vision_model: str = "route-llm",
        max_tokens: int = 1024,
        temperature: float = 0.6,
        timeout: int = 60,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.vision_model = vision_model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
        self._session = requests.Session()

    # ------------------------------------------------------------------ #
    # Yardımcılar
    # ------------------------------------------------------------------ #
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def encode_image_bytes(image_bytes: bytes, mime: str = "image/jpeg") -> str:
        """Görüntü baytlarını OpenAI vision formatında data-url'e çevirir."""
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        return f"data:{mime};base64,{b64}"

    # ------------------------------------------------------------------ #
    # Ana API
    # ------------------------------------------------------------------ #
    def chat(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Mesaj listesi gönderir ve metin yanıtı döndürür.

        messages: OpenAI biçiminde [{"role": "system"/"user"/"assistant", "content": ...}]
        """
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": self.temperature if temperature is None else temperature,
        }
        try:
            resp = self._session.post(
                url, headers=self._headers(), json=payload, timeout=self.timeout
            )
            if resp.status_code != 200:
                log.error("API hatası %s: %s", resp.status_code, resp.text[:500])
                return self._friendly_error(resp.status_code)
            data = resp.json()
            return self._extract_text(data)
        except requests.Timeout:
            log.error("API zaman aşımına uğradı (%s sn).", self.timeout)
            return "Üzgünüm efendim, sunucu yanıt vermedi. Lütfen tekrar deneyin."
        except requests.RequestException as exc:
            log.error("API bağlantı hatası: %s", exc)
            return "Bağlantı kurulamadı efendim. İnternet bağlantınızı kontrol edin."
        except (ValueError, KeyError) as exc:
            log.error("API yanıtı çözümlenemedi: %s", exc)
            return "Yanıt çözümlenemedi efendim."

    def ask(
        self,
        user_text: str,
        system_prompt: str = "",
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """Tek satırlık soru-cevap kolaylık fonksiyonu."""
        messages: List[Dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_text})
        return self.chat(messages)

    def analyze_image(
        self,
        image_bytes: bytes,
        prompt: str,
        system_prompt: str = "",
        mime: str = "image/jpeg",
    ) -> str:
        """Bir görüntüyü (örn. ekran görüntüsü) LLM'e gönderip analiz aldırır."""
        image_url = self.encode_image_bytes(image_bytes, mime=mime)
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]
        messages: List[Dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": content})
        return self.chat(messages, model=self.vision_model)

    # ------------------------------------------------------------------ #
    # İç yardımcılar
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_text(data: Dict[str, Any]) -> str:
        try:
            choice = data["choices"][0]
            message = choice.get("message", {})
            content = message.get("content", "")
            if isinstance(content, list):
                # Bazı modeller içerik parçaları döndürebilir
                parts = [p.get("text", "") for p in content if isinstance(p, dict)]
                return "".join(parts).strip()
            return str(content).strip()
        except (KeyError, IndexError, TypeError):
            return ""

    @staticmethod
    def _friendly_error(status: int) -> str:
        if status == 401:
            return "API anahtarı geçersiz efendim. Lütfen config.json dosyasını kontrol edin."
        if status == 429:
            return "İstek sınırına ulaşıldı efendim. Biraz sonra tekrar deneyelim."
        return f"Sunucu {status} hatası verdi efendim."

    def test_connection(self) -> bool:
        """Basit bir bağlantı testi yapar."""
        reply = self.ask("Sadece 'bağlantı tamam' yaz.", system_prompt="Kısa cevap ver.")
        log.info("Bağlantı testi yanıtı: %s", reply[:80])
        return bool(reply) and "geçersiz" not in reply.lower()
