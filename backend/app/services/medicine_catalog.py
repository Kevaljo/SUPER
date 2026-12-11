"""Read-only medicine lookup used to suggest well-known names to discharge staff."""

from __future__ import annotations

import json
from functools import lru_cache

from app.config import DATA_DIR


@lru_cache(maxsize=1)
def _catalog() -> tuple[dict, ...]:
    raw = json.loads((DATA_DIR / "medical_dictionary.json").read_text(encoding="utf-8"))
    return tuple(
        {
            "key": key,
            "display": entry.get("display", key),
            "purpose": entry.get("purpose", ""),
        }
        for key, entry in raw.get("medicines", {}).items()
    )


def suggest(query: str, limit: int = 8) -> list[dict]:
    """Prefix matches first, then substring matches, on key or display name."""
    needle = (query or "").strip().lower()
    if len(needle) < 2:
        return []
    catalog = _catalog()
    starts = [
        item
        for item in catalog
        if item["key"].startswith(needle) or item["display"].lower().startswith(needle)
    ]
    rest = [
        item
        for item in catalog
        if item not in starts and (needle in item["key"] or needle in item["display"].lower())
    ]
    return (starts + rest)[:limit]


def resolve(name: str) -> dict | None:
    needle = (name or "").strip().lower()
    if not needle:
        return None
    for item in _catalog():
        if item["key"] == needle or item["display"].lower() == needle:
            return item
    return None
