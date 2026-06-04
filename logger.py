# logger.py — система логирования действий пользователей

import logging
import os
from datetime import datetime
from pathlib import Path

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)


def setup_logger() -> logging.Logger:
    """Настройка логгера: вывод в консоль + файл."""
    logger = logging.getLogger("AssistBot")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Консоль
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Файл (ротация по дате)
    log_file = LOG_DIR / f"bot_{datetime.now().strftime('%Y-%m-%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def log_action(user_id: int, action: str):
    """Записать действие пользователя в отдельный файл actions.log."""
    logger = logging.getLogger("AssistBot")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Запись в основной лог
    logger.info(f"User {user_id} → {action}")

    # Запись в файл действий
    action_log = LOG_DIR / "actions.log"
    with open(action_log, "a", encoding="utf-8") as f:
        f.write(f"{timestamp} | user_id={user_id} | action={action}\n")
