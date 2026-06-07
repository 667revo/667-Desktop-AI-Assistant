"""Yapılandırma yükleyici.

config.json dosyasını okur, ortam değişkenlerini destekler ve
varsayılan değerlerle birleştirir. API anahtarı için öncelik sırası:
1) Ortam değişkeni  ABACUS_ROUTE_LLM_API_KEY  (veya ABACUS_API_KEY)
2) config.json -> api.api_key
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "api": {
        "base_url": "https://routellm.abacus.ai/v1",
        "api_key": "",
        "model": "route-llm",
        "vision_model": "route-llm",
        "max_tokens": 1024,
        "temperature": 0.6,
        "timeout_seconds": 60,
    },
    "assistant": {
        "name": "Jarvis",
        "wake_word": "jarvis",
        "language": "tr-TR",
        "tts_rate": 175,
        "tts_volume": 1.0,
        "tts_voice_hint": "turkish",
        "personality": (
            "Sen Jarvis adında kibar, zeki ve yetenekli bir Türkçe masaüstü "
            "asistanısın. Kısa, net ve yardımcı yanıtlar ver."
        ),
    },
    "hotkeys": {
        "toggle_active": "ctrl+shift+j",
        "push_to_talk": "ctrl+shift+space",
        "quit": "ctrl+shift+q",
    },
    "monitoring": {
        "screen_capture_interval_seconds": 15,
        "window_poll_interval_seconds": 5,
        "input_idle_threshold_seconds": 120,
        "enable_screen_monitor": True,
        "enable_window_monitor": True,
        "enable_input_monitor": True,
        "enable_clipboard_monitor": True,
        "screenshot_max_width": 1280,
    },
    "proactive": {
        "enabled": True,
        "min_seconds_between_suggestions": 180,
        "analyze_screen_on_app_switch": True,
        "speak_suggestions": True,
    },
    "security": {
        "allow_system_commands": True,
        "allow_file_operations": True,
        "confirm_destructive_actions": True,
        "command_whitelist_only": False,
        "allowed_commands": ["notepad", "calc", "explorer"],
    },
    "logging": {
        "level": "INFO",
        "log_dir": "logs",
        "log_inputs": False,
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """İki sözlüğü iç içe (recursive) birleştirir."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


class Config:
    """Asistan yapılandırmasını temsil eden sınıf."""

    def __init__(self, data: Dict[str, Any], path: Path | None = None):
        self._data = data
        self.path = path

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "Config":
        """config.json dosyasını yükler. Bulunamazsa varsayılanları kullanır."""
        if path is None:
            # Proje kök dizinindeki config.json
            root = Path(__file__).resolve().parent.parent
            path = root / "config.json"
        path = Path(path)

        data = DEFAULT_CONFIG
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    user_data = json.load(fh)
                data = _deep_merge(DEFAULT_CONFIG, user_data)
            except (json.JSONDecodeError, OSError) as exc:
                print(f"[config] config.json okunamadı ({exc}); varsayılanlar kullanılıyor.")

        cfg = cls(data, path)
        cfg._apply_env_overrides()
        return cfg

    def _apply_env_overrides(self) -> None:
        """API anahtarını ortam değişkenlerinden alır (öncelikli)."""
        env_key = (
            os.getenv("ABACUS_ROUTE_LLM_API_KEY")
            or os.getenv("ROUTE_LLM_API_KEY")
            or os.getenv("ABACUS_API_KEY")
        )
        if env_key:
            self._data["api"]["api_key"] = env_key

        env_base = os.getenv("ROUTE_LLM_BASE_URL")
        if env_base:
            self._data["api"]["base_url"] = env_base

    def get(self, *keys: str, default: Any = None) -> Any:
        """İç içe anahtarlara güvenli erişim: cfg.get('api', 'model')."""
        node: Any = self._data
        for key in keys:
            if isinstance(node, dict) and key in node:
                node = node[key]
            else:
                return default
        return node

    @property
    def data(self) -> Dict[str, Any]:
        return self._data

    def is_api_configured(self) -> bool:
        key = self.get("api", "api_key", default="")
        return bool(key) and "BURAYA" not in key.upper()
