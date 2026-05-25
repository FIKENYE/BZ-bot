# api/hypixel_bazaar.py

import requests

from storage.cache import load_cache, save_cache


HYPIXEL_BAZAAR_URL = "https://api.hypixel.net/v2/skyblock/bazaar"

# Cache for 60 seconds.
# Bazaar prices move fast, but refreshing every second is unnecessary.
CACHE_SECONDS = 60


def fetch_bazaar_data(force_refresh: bool = False) -> dict:
    if not force_refresh:
        cached = load_cache("hypixel_bazaar_all_products", CACHE_SECONDS)

        if cached is not None:
            return cached

    response = requests.get(HYPIXEL_BAZAAR_URL, timeout=10)
    response.raise_for_status()

    data = response.json()

    if not data.get("success"):
        raise RuntimeError("Hypixel API returned success=false")

    save_cache("hypixel_bazaar_all_products", data)

    return data