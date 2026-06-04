# user_memory.py — хранение данных пользователей (имя, статистика)

import json
from pathlib import Path
from typing import Optional, Dict, Any


DATA_FILE = Path("data/users.json")


class UserMemory:
    """
    Простое хранилище данных пользователей в JSON.
    Структура: { "user_id": { "name": "...", "stats": {...} } }
    """

    def __init__(self):
        DATA_FILE.parent.mkdir(exist_ok=True)
        self._data: Dict[str, Any] = {}
        self._load()

    def _load(self):
        if DATA_FILE.exists():
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._data = {}

    def _save(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def _user(self, user_id: int) -> dict:
        key = str(user_id)
        if key not in self._data:
            self._data[key] = {"name": None, "stats": {}}
        return self._data[key]

    # ── Имя ──────────────────────────────────────────────────────────────────

    def set_name(self, user_id: int, name: str):
        self._user(user_id)["name"] = name
        self._save()

    def get_name(self, user_id: int) -> Optional[str]:
        return self._user(user_id).get("name")

    # ── Статистика ────────────────────────────────────────────────────────────

    def increment_stat(self, user_id: int, key: str, amount: int = 1):
        stats = self._user(user_id).setdefault("stats", {})
        stats[key] = stats.get(key, 0) + amount
        self._save()

    def get_stats(self, user_id: int) -> dict:
        return self._user(user_id).get("stats", {})
