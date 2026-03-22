"""Utility functions for saving/loading discovered store entries."""

from __future__ import annotations

import json
import os

from models.store import StoreEntry

DEFAULT_STORES_PATH = os.path.join("config", "stores.json")


def save_stores(stores: list[StoreEntry], path: str = DEFAULT_STORES_PATH) -> str:
    """Save a list of StoreEntry objects to a JSON file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = [s.to_dict() for s in stores]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(stores)} store entries -> {path}")
    return path


def load_stores(path: str = DEFAULT_STORES_PATH) -> list[StoreEntry]:
    """Load StoreEntry objects from a JSON file."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    stores = [StoreEntry.from_dict(d) for d in data]
    print(f"Loaded {len(stores)} store entries from {path}")
    return stores
