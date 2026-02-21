"""
Logging setup for copy trading bot.
"""

import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str = "copy_trading_bot",
    log_file: str = "logs/bot.log",
    level: str = "INFO",
) -> logging.Logger:
    fmt = "%(asctime)s - %(levelname)s - %(message)s"
    formatter = logging.Formatter(fmt)
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not root.handlers:
        fh = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        fh.setFormatter(formatter)

        base, ext = os.path.splitext(log_file)
        important_log_file = f"{base}.important{ext or '.log'}"
        important_dir = os.path.dirname(important_log_file)
        if important_dir:
            os.makedirs(important_dir, exist_ok=True)
        important_handler = RotatingFileHandler(
            important_log_file,
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        important_handler.setLevel(logging.WARNING)
        important_handler.setFormatter(formatter)

        ch = logging.StreamHandler()
        ch.setFormatter(formatter)

        root.addHandler(fh)
        root.addHandler(important_handler)
        root.addHandler(ch)

    for http_logger_name in ("urllib3", "httpx", "httpcore", "requests"):
        logging.getLogger(http_logger_name).setLevel(logging.WARNING)

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger
