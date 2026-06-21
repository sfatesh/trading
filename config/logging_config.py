"""Centralised logging configuration."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from config.settings import BASE_DIR

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging once, writing to stdout and a rotating log file."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_file: Path = BASE_DIR / "zentro_system.log"
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(stream_handler)
    root.addHandler(file_handler)

    # yfinance / urllib3 are noisy at INFO.
    logging.getLogger("yfinance").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger, ensuring logging is configured."""
    setup_logging()
    return logging.getLogger(f"zentro.{name}")
