from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass
class RestaurantMetrics:
    """Structured output for a single restaurant query."""

    platform: str
    restaurant_name: str
    address_query: str
    restaurant_query: str | None = None
    item_name: str | None = None
    item_price: float | None = None
    delivery_fee: float | None = None
    service_fee: float | None = None
    total_price: float | None = None
    eta_minutes: int | None = None
    promotions: list[str] = field(default_factory=list)
    currency: str = "MXN"
    available: bool = True
    error: str | None = None

    def compute_total(self) -> None:
        """Compute total_price = item_price + delivery_fee + service_fee."""
        if self.item_price is not None:
            self.total_price = self.item_price
            if self.delivery_fee is not None:
                self.total_price += self.delivery_fee
            if self.service_fee is not None:
                self.total_price += self.service_fee

    def to_dict(self) -> dict:
        self.compute_total()
        data = asdict(self)
        data["promotions"] = "; ".join(self.promotions) if self.promotions else ""
        if data.get("error"):
            data["error"] = data["error"].replace("\n", " ").replace("\r", "")
        return data
