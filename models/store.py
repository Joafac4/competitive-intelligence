"""StoreEntry dataclass for Phase 1 discovery results."""

from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class StoreEntry:
    """A discovered store URL with metadata for direct scraping."""

    platform: str           # "uber_eats", "rappi", "didi_food"
    restaurant_query: str   # original search query e.g. "McDonald's"
    restaurant_name: str    # actual name found e.g. "McDonald's Reforma"
    store_url: str          # direct URL to the store page
    address_query: str      # the delivery address used
    lat: float
    lng: float
    discovered_at: str      # ISO timestamp

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> StoreEntry:
        return cls(**data)
