from __future__ import annotations
import datetime as dt
from zoneinfo import ZoneInfo

UZ_TZ = ZoneInfo("Asia/Tashkent")


def now_uz() -> dt.datetime:
    """Current datetime in Uzbekistan timezone."""
    return dt.datetime.now(tz=UZ_TZ)


def today_uz() -> dt.date:
    """Current date in Uzbekistan timezone."""
    return now_uz().date()
