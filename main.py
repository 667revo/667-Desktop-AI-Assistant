#!/usr/bin/env python3
"""Jarvis Masaüstü Asistanı - Giriş Noktası.

Kullanım:
    python main.py                 # Tam asistanı başlat (tepsi + ses + izleme)
    python main.py --test-api      # Sadece Route LLM API bağlantısını test et
    python main.py --console       # Konsoldan yazarak komut dene (sesli mod kapalı)
    python main.py --config yol    # Özel config.json yolu

Windows 11'de en iyi sonuç için yönetici olarak çalıştırın
(global hotkey ve klavye izleme için gerekebilir).
"""
from __future__ import annotations

import argparse
import sys

from jarvis.assistant import JarvisAssistant
from jarvis.config import Config


def parse_args():
    parser = argparse.ArgumentParser(description="Jarvis Türkçe Masaüstü Asistanı")
    parser.add_argument("--config", help="config.json yolu", default=None)
    parser.add_argument("--test-api", action="store_true", help="Route LLM API bağlantısını test et")
    parser.add_argument("--console", action="store_true", help="Konsol modunda yazarak komut dene")
    return parser.parse_args()


def run_test_api(assistant: JarvisAssistant) -> int:
    print("Route LLM API bağlantısı test ediliyor...")
    if not assistant.cfg.is_api_configured():
        print("HATA: API anahtarı ayarlanmamış. config.json -> api.api_key "
              "veya ABACUS_ROUTE_LLM_API_KEY ortam değişkenini doldurun.")
        return 1
    ok = assistant.llm.test_connection()
    print("Sonuç:", "BAŞARILI ✓" if ok else "BAŞARISIZ ✗")
    return 0 if ok else 1


def run_console(assistant: JarvisAssistant) -> int:
    """Mikrofon olmadan, klavyeden komut girerek test etmeyi sağlar."""
    print(f"=== {assistant.name} Konsol Modu ===")
    print("Komut yazın ('çıkış' ile kapatın). Ses kapalıdır, yanıtlar ekrana yazılır.\n")
    # Konsol modunda yanıtları sadece yazdır
    assistant.tts.enabled = False
    while True:
        try:
            text = input("Siz > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text.lower() in ("çıkış", "cikis", "exit", "quit"):
            break
        ctx = assistant.gather_context()
        reply = assistant.agent.handle(text, ctx)
        print(f"{assistant.name} > {reply}\n")
    return 0


def main() -> int:
    args = parse_args()
    config = Config.load(args.config)
    assistant = JarvisAssistant(config)

    if args.test_api:
        return run_test_api(assistant)
    if args.console:
        return run_console(assistant)

    try:
        assistant.start()
    except KeyboardInterrupt:
        assistant.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
