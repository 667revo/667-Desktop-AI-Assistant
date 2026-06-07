"""Jarvis Eylem Ajanı (Agent).

Kullanıcının sesli/yazılı komutunu alır, sistem bağlamıyla birlikte
Route LLM'e gönderir ve LLM'in JSON biçiminde döndürdüğü bir EYLEM ile
yanıt vermesini ister. Ardından eylemi SystemController üzerinden çalıştırır.

RouteLLM'in yapısal tool-calling desteği değişken olabildiği için, burada
güvenilir bir "JSON eylem protokolü" kullanıyoruz: LLM her zaman tek bir
JSON nesnesi döndürür:

{
  "speak": "Kullanıcıya söylenecek Türkçe yanıt",
  "action": "none | open_app | close_app | run_command | open_url |
             list_dir | read_file | write_file | create_folder |
             delete_path | move_path | power | clipboard_write | screenshot_analyze",
  "params": { ... eyleme özgü parametreler ... }
}
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from .logger import get_logger

log = get_logger("agent")

ACTION_SYSTEM_PROMPT = """{personality}

Sen kullanıcının Windows 11 bilgisayarını yönetebilen bir asistansın.
Kullanıcının komutunu ve sistem bağlamını analiz et. SADECE ve SADECE
aşağıdaki şemaya uygun TEK BİR JSON nesnesi döndür. JSON dışında hiçbir
metin, açıklama veya markdown kod bloğu yazma.

Şema:
{{
  "speak": "<kullanıcıya Türkçe, kısa ve doğal yanıt>",
  "action": "<eylem adı>",
  "params": {{ <parametreler> }}
}}

Geçerli eylemler ve parametreleri:
- "none": sadece konuş. params: {{}}
- "open_app": uygulama aç. params: {{"app": "notepad"}}
- "close_app": uygulama kapat. params: {{"process": "notepad"}}
- "run_command": kabuk komutu. params: {{"command": "ipconfig"}}
- "open_url": web aç. params: {{"url": "https://google.com"}}
- "list_dir": klasör listele. params: {{"path": "C:/Users"}}
- "read_file": dosya oku. params: {{"path": "C:/a.txt"}}
- "write_file": dosya yaz. params: {{"path": "C:/a.txt", "content": "...", "append": false}}
- "create_folder": klasör oluştur. params: {{"path": "C:/Yeni"}}
- "delete_path": sil. params: {{"path": "C:/a.txt", "confirmed": false}}
- "move_path": taşı. params: {{"src": "...", "dst": "..."}}
- "power": güç işlemi. params: {{"action": "lock|sleep|shutdown|restart", "confirmed": false}}
- "clipboard_write": panoya yaz. params: {{"text": "..."}}
- "screenshot_analyze": ekranı analiz et ve açıkla. params: {{}}

Kurallar:
- Silme, kapatma, shutdown/restart gibi yıkıcı işlemlerde önce kullanıcıdan
  sözlü onay iste (action="none") VEYA confirmed alanını false bırak.
- Emin değilsen action="none" kullan ve soru sor.
- "speak" alanı her zaman dolu ve Türkçe olmalı.
"""


class JarvisAgent:
    """Komutları LLM ile yorumlayıp eylemleri yürütür."""

    def __init__(self, llm, controller, screen_monitor, clipboard, personality: str):
        self.llm = llm
        self.controller = controller
        self.screen = screen_monitor
        self.clipboard = clipboard
        self.personality = personality
        self.history: List[Dict[str, str]] = []
        self._max_history = 8

    # ------------------------------------------------------------------ #
    def handle(self, user_text: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Kullanıcı komutunu işler, eylemi yürütür, seslendirilecek metni döndürür."""
        sys_prompt = ACTION_SYSTEM_PROMPT.format(personality=self.personality)
        ctx_str = self._format_context(context or {})
        user_msg = f"[SİSTEM BAĞLAMI]\n{ctx_str}\n\n[KULLANICI KOMUTU]\n{user_text}"

        messages: List[Dict[str, Any]] = [{"role": "system", "content": sys_prompt}]
        messages.extend(self.history[-self._max_history:])
        messages.append({"role": "user", "content": user_msg})

        raw = self.llm.chat(messages)
        decision = self._parse_decision(raw)

        speak = decision.get("speak") or "Tamam efendim."
        action = (decision.get("action") or "none").strip()
        params = decision.get("params") or {}

        result = self._execute(action, params)

        # Geçmişi güncelle
        self.history.append({"role": "user", "content": user_text})
        self.history.append({"role": "assistant", "content": speak})
        self.history = self.history[-self._max_history:]

        if result and action not in ("none", "screenshot_analyze"):
            log.info("Eylem sonucu: %s", result[:200])
        # screenshot_analyze sonucu doğrudan konuşulacak metni içerir
        if action == "screenshot_analyze" and result:
            return result
        return speak

    # ------------------------------------------------------------------ #
    def _execute(self, action: str, params: Dict[str, Any]) -> str:
        try:
            if action == "none":
                return ""
            if action == "open_app":
                return self.controller.open_application(params.get("app", ""))
            if action == "close_app":
                return self.controller.close_application(params.get("process", ""))
            if action == "run_command":
                return self.controller.run_command(params.get("command", ""))
            if action == "open_url":
                return self.controller.open_url(params.get("url", ""))
            if action == "list_dir":
                return self.controller.list_directory(params.get("path", "."))
            if action == "read_file":
                return self.controller.read_file(params.get("path", ""))
            if action == "write_file":
                return self.controller.write_file(
                    params.get("path", ""),
                    params.get("content", ""),
                    bool(params.get("append", False)),
                )
            if action == "create_folder":
                return self.controller.create_folder(params.get("path", ""))
            if action == "delete_path":
                return self.controller.delete_path(
                    params.get("path", ""), bool(params.get("confirmed", False))
                )
            if action == "move_path":
                return self.controller.move_path(
                    params.get("src", ""), params.get("dst", "")
                )
            if action == "power":
                return self.controller.system_power(
                    params.get("action", ""), bool(params.get("confirmed", False))
                )
            if action == "clipboard_write":
                ok = self.clipboard.write(params.get("text", ""))
                return "Panoya kopyalandı." if ok else "Panoya yazılamadı."
            if action == "screenshot_analyze":
                return self._analyze_screen()
            log.warning("Bilinmeyen eylem: %s", action)
            return ""
        except Exception as exc:  # pragma: no cover
            log.error("Eylem yürütme hatası (%s): %s", action, exc)
            return f"Eylem sırasında hata oluştu: {exc}"

    def _analyze_screen(self) -> str:
        if self.screen is None or not self.screen.enabled:
            return "Ekran analizi şu an kullanılamıyor efendim."
        data = self.screen.capture()
        if not data:
            return "Ekran görüntüsü alınamadı efendim."
        prompt = (
            "Bu bir Windows 11 masaüstü ekran görüntüsü. Kısaca, Türkçe olarak "
            "kullanıcının ne yaptığını ve ekranda ne olduğunu özetle. "
            "Gerekirse yardımcı bir öneri sun."
        )
        return self.llm.analyze_image(data, prompt, system_prompt=self.personality)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _format_context(context: Dict[str, Any]) -> str:
        if not context:
            return "(bağlam yok)"
        lines = []
        if context.get("active_window"):
            lines.append(f"Aktif pencere: {context['active_window']}")
        if context.get("open_windows"):
            lines.append("Açık pencereler: " + ", ".join(context["open_windows"][:8]))
        if context.get("clipboard"):
            clip = str(context["clipboard"])[:200]
            lines.append(f"Pano: {clip}")
        if context.get("stats"):
            s = context["stats"]
            if s:
                lines.append(
                    f"CPU: %{s.get('cpu_percent', '?')}, RAM: %{s.get('ram_percent', '?')}"
                )
        return "\n".join(lines) or "(bağlam yok)"

    @staticmethod
    def _parse_decision(raw: str) -> Dict[str, Any]:
        """LLM yanıtından JSON nesnesini güvenle ayıklar."""
        if not raw:
            return {"speak": "Üzgünüm efendim, yanıt alamadım.", "action": "none"}
        text = raw.strip()
        # Markdown kod bloğunu temizle
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
        # İlk { ... son } arasını yakala
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = text[start : end + 1]
            try:
                obj = json.loads(candidate)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                pass
        # JSON çıkmadıysa, ham metni konuşma olarak kullan
        return {"speak": text, "action": "none", "params": {}}
