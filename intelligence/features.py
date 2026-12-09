"""Category, location and time compatibility features (each in 0..1)."""
from __future__ import annotations

from datetime import datetime

CATEGORY_FAMILIES = {
    "electronics": "tech",
    "bags": "carry", "clothing": "carry", "water_bottle": "carry",
    "wallets_cards": "personal_docs", "id_documents": "personal_docs",
    "keys": "small_accessories", "jewellery_watch": "small_accessories", "eyewear": "small_accessories",
    "books_stationery": "study",
    "other": "other",
}
CATEGORIES = tuple(CATEGORY_FAMILIES)


def category_compatibility(a: str | None, b: str | None) -> float:
    if not a or not b:
        return 0.5  # unknown: neutral
    if a == b:
        return 1.0
    if "other" in (a, b):
        return 0.3
    if CATEGORY_FAMILIES.get(a) == CATEGORY_FAMILIES.get(b):
        return 0.5
    return 0.0


def location_compatibility(a_id, a_zone, b_id, b_zone) -> float:
    if a_id and b_id and a_id == b_id:
        return 1.0
    if a_zone and b_zone:
        return 0.6 if a_zone == b_zone else 0.1
    if a_id is None or b_id is None:
        return 0.5
    return 0.2


def time_compatibility(lost_at: datetime | None, found_at: datetime | None) -> tuple[float, str]:
    """Found time should follow the (approximate) loss time."""
    if lost_at is None or found_at is None:
        return 0.5, "time unknown"
    hours = (found_at - lost_at).total_seconds() / 3600
    if hours < -6:
        return 0.0, "item found well before the reported loss time (contradiction)"
    if hours < 0:
        return 0.8, "found within the approximate loss window"
    if hours <= 168:
        return round(1 - (hours / 168) * 0.6, 4), f"found about {hours:.0f} h after loss"
    return 0.3, "found more than 7 days after loss"
