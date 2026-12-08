"""Structured logging setup for GENESIS backend."""

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import get_settings


def setup_logging() -> logging.Logger:
    settings = get_settings()
    settings.ensure_storage_dirs()
    log_file = settings.storage_path / "logs" / "genesis.log"

    logger = logging.getLogger("genesis")
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_handler = RotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
