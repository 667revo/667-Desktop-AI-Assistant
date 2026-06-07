"""Proaktif Davranış Motoru.

Jarvis gibi davranır: kullanıcının aktivitelerini (aktif pencere, pano,
ekran içeriği, boşta kalma süresi) analiz eder ve uygun gördüğünde
proaktif, kısa Türkçe öneriler üretir.

Aşırı konuşmayı önlemek için öneriler arasında minimum süre uygular.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional

from .logger import get_logger

log = get_logger("proactive")

PROACTIVE_SYSTEM_PROMPT = """{personality}

Sen proaktif bir asistansın. Sana kullanıcının o anki bilgisayar bağlamı
verilecek. Görevin: kullanıcıya GERÇEKTEN yararlı, KISA (en fazla 1-2 cümle),
Türkçe bir öneri sunmak — tıpkı Iron Man'deki Jarvis gibi.

Kurallar:
- Eğer söylenecek yararlı bir şey YOKSA, sadece "SESSIZ" yaz.
- Gereksiz, bariz veya rahatsız edici öneriler verme.
- Öneri kullanıcının şu anki işine uygun ve uygulanabilir olsun.
- Selamlaşma veya doldurma cümlesi kullanma, doğrudan öneriyi söyle.
"""


class ProactiveEngine:
    """Bağlamı analiz edip proaktif öneriler üretir."""

    def __init__(
        self,
        llm,
        personality: str,
        min_interval: int = 180,
        speak_callback: Optional[Callable[[str], None]] = None,
    ):
        self.llm = llm
        self.personality = personality
        self.min_interval = min_interval
        self.speak_callback = speak_callback
        self._last_suggestion_ts: float = 0.0
        self._last_context_key: str = ""

    # ------------------------------------------------------------------ #
    def maybe_suggest(self, context: Dict[str, Any], force: bool = False) -> Optional[str]:
        """Uygunsa bir öneri üretir ve (varsa) seslendirir."""
        now = time.time()
        if not force and (now - self._last_suggestion_ts) < self.min_interval:
            return None

        # Aynı bağlam için tekrar tekrar öneri üretme
        ctx_key = self._context_key(context)
        if not force and ctx_key == self._last_context_key:
            return None

        suggestion = self._generate(context)
        if suggestion and suggestion.strip().upper() != "SESSIZ":
            self._last_suggestion_ts = now
            self._last_context_key = ctx_key
            log.info("Proaktif öneri: %s", suggestion)
            if self.speak_callback:
                try:
                    self.speak_callback(suggestion)
                except Exception as exc:  # pragma: no cover
                    log.error("Öneri seslendirilemedi: %s", exc)
            return suggestion
        return None

    # ------------------------------------------------------------------ #
    def _generate(self, context: Dict[str, Any]) -> str:
        sys_prompt = PROACTIVE_SYSTEM_PROMPT.format(personality=self.personality)
        ctx_lines = []
        if context.get("active_window"):
            ctx_lines.append(f"Aktif pencere: {context['active_window']}")
        if context.get("open_windows"):
            ctx_lines.append("Açık pencereler: " + ", ".join(context["open_windows"][:8]))
        if context.get("clipboard"):
            ctx_lines.append(f"Pano içeriği: {str(context['clipboard'])[:200]}")
        if context.get("idle_seconds") is not None:
            ctx_lines.append(f"Boşta kalma: {context['idle_seconds']} sn")
        if context.get("screen_summary"):
            ctx_lines.append(f"Ekran özeti: {context['screen_summary']}")
        ctx = "\n".join(ctx_lines) or "(bağlam yok)"

        user_msg = (
            f"[KULLANICI BAĞLAMI]\n{ctx}\n\n"
            "Bu bağlama göre yararlı bir öneri var mı? Varsa kısaca söyle, "
            "yoksa sadece SESSIZ yaz."
        )
        try:
            return self.llm.ask(user_msg, system_prompt=sys_prompt)
        except Exception as exc:  # pragma: no cover
            log.error("Proaktif öneri üretilemedi: %s", exc)
            return "SESSIZ"

    @staticmethod
    def _context_key(context: Dict[str, Any]) -> str:
        return str(context.get("active_window", "")) + "|" + str(context.get("clipboard", ""))[:50]
