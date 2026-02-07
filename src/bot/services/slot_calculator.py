"""Core slot calculation algorithm.

Computes available booking time slots for a given master, service, and date.
Takes into account: weekly schedule templates, breaks, exceptions, and existing bookings.
Supports overnight schedules (e.g., 22:00 - 06:00).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.constants import SLOT_STEP_MINUTES
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.schedule_repo import ScheduleExceptionRepository, ScheduleRepository
from src.bot.utils.time_utils import today_uz


@dataclass(frozen=True)
class TimeSlot:
    start: dt.time
    end: dt.time


@dataclass(frozen=True)
class WorkingHours:
    start: dt.time
    end: dt.time
    breaks: list[tuple[dt.time, dt.time]]
    is_overnight: bool  # True if end < start (crosses midnight)


async def get_working_hours_for_date(
    session: AsyncSession,
    master_id: int,
    target_date: dt.date,
) -> WorkingHours | None:
    """Get working hours for a specific date, considering exceptions."""
    exception_repo = ScheduleExceptionRepository(session)
    exception = await exception_repo.get_for_date(master_id, target_date)

    if exception:
        if exception.is_day_off:
            return None
        if exception.start_time and exception.end_time:
            is_overnight = exception.end_time < exception.start_time
            return WorkingHours(
                start=exception.start_time,
                end=exception.end_time,
                breaks=[],
                is_overnight=is_overnight,
            )
        return None

    schedule_repo = ScheduleRepository(session)
    day_of_week = target_date.weekday()  # 0=Monday
    template = await schedule_repo.get_day_template(master_id, day_of_week)

    if not template or not template.is_working:
        return None

    breaks = [(b.start_time, b.end_time) for b in template.breaks]
    is_overnight = template.end_time < template.start_time

    return WorkingHours(
        start=template.start_time,
        end=template.end_time,
        breaks=breaks,
        is_overnight=is_overnight,
    )


def _time_to_minutes(t: dt.time) -> int:
    """Convert time to minutes since midnight."""
    return t.hour * 60 + t.minute


def _minutes_to_time(minutes: int) -> dt.time:
    """Convert minutes since midnight to time. Handles overflow past 24h."""
    minutes = minutes % (24 * 60)
    return dt.time(hour=minutes // 60, minute=minutes % 60)


def _generate_all_slots(
    working: WorkingHours,
    duration_minutes: int,
    step: int = SLOT_STEP_MINUTES,
) -> list[TimeSlot]:
    """Generate all possible slots within working hours."""
    start_min = _time_to_minutes(working.start)
    end_min = _time_to_minutes(working.end)

    if working.is_overnight:
        # e.g., 22:00 - 06:00 → total_minutes = 24*60 - 22*60 + 6*60 = 480
        total_minutes = (24 * 60 - start_min) + end_min
    else:
        total_minutes = end_min - start_min

    slots: list[TimeSlot] = []
    cursor = 0  # offset from start_min

    while cursor + duration_minutes <= total_minutes:
        slot_start_min = (start_min + cursor) % (24 * 60)
        slot_end_min = (start_min + cursor + duration_minutes) % (24 * 60)

        slot_start = _minutes_to_time(slot_start_min)
        slot_end = _minutes_to_time(slot_end_min)

        slots.append(TimeSlot(start=slot_start, end=slot_end))
        cursor += step

    return slots


def _slot_overlaps_break(
    slot: TimeSlot,
    break_start: dt.time,
    break_end: dt.time,
    is_overnight: bool,
) -> bool:
    """Check if a slot overlaps with a break period."""
    # Convert to minutes for easier comparison
    s_start = _time_to_minutes(slot.start)
    s_end = _time_to_minutes(slot.end)
    b_start = _time_to_minutes(break_start)
    b_end = _time_to_minutes(break_end)

    # Handle slot wrapping midnight
    if s_end <= s_start:
        s_end += 24 * 60

    # Handle break wrapping midnight (unlikely but possible)
    if b_end <= b_start:
        b_end += 24 * 60

    # If working hours are overnight and slot starts before midnight,
    # normalize
    if is_overnight and s_start < _time_to_minutes(dt.time(12, 0)):
        s_start += 24 * 60
        s_end += 24 * 60

    # Standard overlap check
    return s_start < b_end and s_end > b_start


def _slot_overlaps_booking(
    slot: TimeSlot,
    booking_start: dt.time,
    booking_end: dt.time,
    is_overnight: bool,
) -> bool:
    """Check if a slot overlaps with an existing booking."""
    s_start = _time_to_minutes(slot.start)
    s_end = _time_to_minutes(slot.end)
    b_start = _time_to_minutes(booking_start)
    b_end = _time_to_minutes(booking_end)

    # Handle wrapping
    if s_end <= s_start:
        s_end += 24 * 60
    if b_end <= b_start:
        b_end += 24 * 60

    # If working hours are overnight and times are before noon, normalize to >24h
    if is_overnight:
        noon = _time_to_minutes(dt.time(12, 0))
        if s_start < noon:
            s_start += 24 * 60
            s_end += 24 * 60
        if b_start < noon:
            b_start += 24 * 60
            b_end += 24 * 60

    return s_start < b_end and s_end > b_start


def _compute_slots_for_date(
    working: WorkingHours,
    duration_minutes: int,
    bookings: list[tuple[dt.time, dt.time, int]],
    exclude_booking_id: int | None = None,
) -> list[dt.time]:
    """Pure computation of available slots for a date (no DB access).

    ``bookings`` is a list of (start_time, end_time, booking_id) tuples.
    """
    all_slots = _generate_all_slots(working, duration_minutes, step=duration_minutes)

    # Filter out slots overlapping breaks
    after_breaks: list[TimeSlot] = []
    for slot in all_slots:
        overlaps = False
        for b_start, b_end in working.breaks:
            if _slot_overlaps_break(slot, b_start, b_end, working.is_overnight):
                overlaps = True
                break
        if not overlaps:
            after_breaks.append(slot)

    # Filter out slots overlapping existing bookings
    available: list[TimeSlot] = []
    for slot in after_breaks:
        overlaps = False
        for b_start, b_end, b_id in bookings:
            if exclude_booking_id and b_id == exclude_booking_id:
                continue
            if _slot_overlaps_booking(slot, b_start, b_end, working.is_overnight):
                overlaps = True
                break
        if not overlaps:
            available.append(slot)

    return [slot.start for slot in available]


async def get_available_slots(
    session: AsyncSession,
    master_id: int,
    service_id: int,
    target_date: dt.date,
    duration_minutes: int,
    exclude_booking_id: int | None = None,
) -> list[dt.time]:
    """Compute available booking start times for a master/service/date."""
    working = await get_working_hours_for_date(session, master_id, target_date)
    if working is None:
        return []

    booking_repo = BookingRepository(session)
    bookings_raw = await booking_repo.get_active_for_date(master_id, target_date)
    bookings = [(b.start_time, b.end_time, b.id) for b in bookings_raw]

    return _compute_slots_for_date(working, duration_minutes, bookings, exclude_booking_id)


async def get_available_dates(
    session: AsyncSession,
    master_id: int,
    service_id: int,
    duration_minutes: int,
    days_ahead: int = 14,
    exclude_booking_id: int | None = None,
) -> set[dt.date]:
    """Get dates that have at least one available slot in the next N days.

    Uses batch loading: 3 DB queries instead of 4×N.
    """
    from collections import defaultdict

    today = today_uz()
    date_from = today + dt.timedelta(days=1)
    date_to = today + dt.timedelta(days=days_ahead)

    # Batch load: 3 queries total
    schedule_repo = ScheduleRepository(session)
    exception_repo = ScheduleExceptionRepository(session)
    booking_repo = BookingRepository(session)

    templates = await schedule_repo.get_weekly_schedule(master_id)
    exceptions = await exception_repo.get_range(master_id, date_from, date_to)
    bookings_raw = await booking_repo.get_active_for_range(master_id, date_from, date_to)

    # Build lookup structures
    template_by_dow: dict[int, WorkingHours] = {}
    for t in templates:
        if t.is_working:
            breaks = [(b.start_time, b.end_time) for b in t.breaks]
            is_overnight = t.end_time < t.start_time
            template_by_dow[t.day_of_week] = WorkingHours(
                start=t.start_time, end=t.end_time,
                breaks=breaks, is_overnight=is_overnight,
            )

    exception_by_date: dict[dt.date, WorkingHours | None] = {}
    for exc in exceptions:
        if exc.is_day_off:
            exception_by_date[exc.exception_date] = None
        elif exc.start_time and exc.end_time:
            is_overnight = exc.end_time < exc.start_time
            exception_by_date[exc.exception_date] = WorkingHours(
                start=exc.start_time, end=exc.end_time,
                breaks=[], is_overnight=is_overnight,
            )
        else:
            exception_by_date[exc.exception_date] = None

    bookings_by_date: dict[dt.date, list[tuple[dt.time, dt.time, int]]] = defaultdict(list)
    for b in bookings_raw:
        bookings_by_date[b.booking_date].append((b.start_time, b.end_time, b.id))

    # Pure computation loop — no DB calls
    available_dates: set[dt.date] = set()
    for i in range(1, days_ahead + 1):
        target_date = today + dt.timedelta(days=i)

        # Resolve working hours: exception overrides template
        if target_date in exception_by_date:
            working = exception_by_date[target_date]
        else:
            working = template_by_dow.get(target_date.weekday())

        if working is None:
            continue

        bookings = bookings_by_date.get(target_date, [])
        slots = _compute_slots_for_date(
            working, duration_minutes, bookings, exclude_booking_id,
        )
        if slots:
            available_dates.add(target_date)

    return available_dates
