# storage/cache.py

import json
import os
import time
from typing import Any


CACHE_DIR = "cache"


def ensure_cache_dir() -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)


def get_cache_path(key: str) -> str:
    safe_key = key.replace("/", "_").replace(":", "_")
    return os.path.join(CACHE_DIR, f"{safe_key}.json")


def load_cache(key: str, max_age_seconds: int) -> Any | None:
    ensure_cache_dir()
    path = get_cache_path(key)

    if not os.path.exists(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as file:
            payload = json.load(file)

        age = time.time() - payload.get("created_at", 0)

        if age > max_age_seconds:
            return None

        return payload.get("data")

    except Exception:
        return None


def save_cache(key: str, data: Any) -> None:
    ensure_cache_dir()
    path = get_cache_path(key)

    payload = {
        "created_at": time.time(),
        "data": data,
    }

    with open(path, "w", encoding="utf-8") as file:
        json.dump(payload, file)