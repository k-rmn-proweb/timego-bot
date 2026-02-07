from __future__ import annotations
from decimal import Decimal


def tiyin_to_uzs(amount: int) -> Decimal:
    """Convert tiyin to UZS."""
    return Decimal(amount) / Decimal(100)


def uzs_to_tiyin(amount: int | float | Decimal) -> int:
    """Convert UZS to tiyin."""
    return int(Decimal(str(amount)) * Decimal(100))


def format_uzs(amount_tiyin: int) -> str:
    """Format amount in tiyin as UZS string. Example: 15000000 -> '150,000 UZS'"""
    uzs = amount_tiyin // 100
    return f"{uzs:,} UZS".replace(",", " ")
