from __future__ import annotations
from src.bot.constants import MASTER_LINK_PREFIX


def generate_master_link(bot_username: str, slug: str) -> str:
    return f"https://t.me/{bot_username}?start={MASTER_LINK_PREFIX}{slug}"


def parse_deep_link(payload: str) -> tuple[str, str] | None:
    """Parse deep link payload. Returns (type, value) or None."""
    if payload.startswith(MASTER_LINK_PREFIX):
        slug = payload[len(MASTER_LINK_PREFIX) :]
        if slug:
            return ("master", slug)
    return None
