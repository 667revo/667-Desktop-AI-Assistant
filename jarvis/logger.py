"""Merkezi loglama yapılandırması.

Hem konsola hem de dönen (rotating) dosyaya yazar.
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_CONFIGURED = False


def setup_logging(log_dir: str = "logs", level: str = "INFO") -> logging.Logger:
    """Kök logger'ı yapılandırır ve 'jarvis' logger'ını döndürür."""
    global _CONFIGURED
    root = Path(__file__).resolve().parent.parent
    log_path = root / log_dir
    log_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("jarvis")
    if _CONFIGURED:
        return logger

    logger.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Konsol
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    logger.addHandler(console)

    # Dosya (5 MB x 3 yedek)
    file_handler = RotatingFileHandler(
        log_path / "jarvis.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    _CONFIGURED = True
    logger.info("Loglama başlatıldı. Log dizini: %s", log_path)
    return logger


def get_logger(name: str = "jarvis") -> logging.Logger:
    """Alt modüller için adlandırılmış logger döndürür."""
    if name == "jarvis":
        return logging.getLogger("jarvis")
    return logging.getLogger(f"jarvis.{name}")
