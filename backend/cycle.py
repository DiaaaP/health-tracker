from calendar import monthrange
from datetime import date, timedelta

try:
    from .tracking import pregnancy_details
except ImportError:
    from tracking import pregnancy_details


DEFAULT_CYCLE_LENGTH = 28
DEFAULT_PERIOD_LENGTH = 5


def _date_range(start: date, end: date) -> list[date]:
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def build_calendar(
    periods,
    year: int,
    month: int,
    today: date | None = None,
    preferred_cycle_length: int | None = None,
    preferred_period_length: int | None = None,
    tracking: dict | None = None,
) -> dict:
    today = today or date.today()
    month_start = date(year, month, 1)
    month_end = date(year, month, monthrange(year, month)[1])

    parsed = []
    for period in periods:
        start = date.fromisoformat(period["start_date"])
        complete = bool(period["end_date"])
        end = date.fromisoformat(period["end_date"]) if complete else start
        parsed.append((start, max(start, end), complete))
    parsed.sort()

    tracking = tracking or {'mode': 'cycle'}
    resume = tracking.get('cycle_resume_date')
    active_periods = [p for p in parsed if not resume or p[0].isoformat() >= resume]
    starts = sorted({start for start, _, _ in active_periods})
    gaps = [
        (current - previous).days
        for previous, current in zip(starts, starts[1:])
        if 21 <= (current - previous).days <= 45
    ]
    lengths = [
        (end - start).days + 1
        for start, end, complete in active_periods
        if complete and 1 <= (end - start).days + 1 <= 10
    ]
    cycle_length = (
        preferred_cycle_length
        or (round(sum(gaps) / len(gaps)) if gaps else DEFAULT_CYCLE_LENGTH)
    )
    period_length = (
        preferred_period_length
        or (round(sum(lengths) / len(lengths)) if lengths else DEFAULT_PERIOD_LENGTH)
    )
    calculation_source = (
        "settings"
        if preferred_cycle_length or preferred_period_length
        else "history" if gaps or lengths else "default"
    )

    recorded_dates = {
        day.isoformat()
        for start, end, _ in parsed
        for day in _date_range(start, end)
        if month_start <= day <= month_end
    }
    result = {
        "tracking_mode": tracking['mode'],
        "pregnancy": None,
        "pregnancy_dates": [],
        "cycle_resume_date": resume,
        "year": year,
        "month": month,
        "has_data": bool(starts),
        "cycle_length": cycle_length,
        "period_length": period_length,
        "current_cycle_day": None,
        "current_phase": "unknown",
        "next_period_start": None,
        "expected_period_start": None,
        "late_days": 0,
        "is_late": False,
        "calculation_source": calculation_source,
        "next_fertile_start": None,
        "next_fertile_end": None,
        "recorded_period_dates": sorted(recorded_dates),
        "predicted_period_dates": [],
        "fertile_dates": [],
        "ovulation_dates": [],
    }
    if tracking['mode'] == 'pregnancy':
        details = pregnancy_details(tracking['last_period_date'], today)
        start = max(month_start, date.fromisoformat(details['last_period_date']))
        end = min(month_end, date.fromisoformat(details['due_date']))
        result.update(
            has_data=False, cycle_length=None, period_length=None,
            current_phase='pregnancy', pregnancy=details,
            pregnancy_dates=[d.isoformat() for d in _date_range(start, end)],
        )
        return result
    if not starts:
        return result

    anchor = starts[-1]
    next_period = anchor + timedelta(days=cycle_length)
    late_days = max(0, (today - next_period).days)

    elapsed = (today - anchor).days
    if elapsed >= 0:
        current_cycle_day = elapsed + 1
        ovulation = anchor + timedelta(days=max(0, cycle_length - 14))
        fertile_start = ovulation - timedelta(days=5)
        fertile_end = ovulation + timedelta(days=1)
        if late_days:
            current_phase = "late"
        elif current_cycle_day <= period_length:
            current_phase = "period"
        elif fertile_start <= today <= fertile_end:
            current_phase = "ovulation" if today == ovulation else "fertile"
        elif today < fertile_start:
            current_phase = "follicular"
        else:
            current_phase = "luteal"
        result["current_cycle_day"] = current_cycle_day
        result["current_phase"] = current_phase

    fertile_cycle_start = next_period
    next_ovulation = fertile_cycle_start - timedelta(days=14)
    next_fertile_start = next_ovulation - timedelta(days=5)
    next_fertile_end = next_ovulation + timedelta(days=1)
    if next_fertile_end < today:
        fertile_cycle_start += timedelta(days=cycle_length)
        next_ovulation = fertile_cycle_start - timedelta(days=14)
        next_fertile_start = next_ovulation - timedelta(days=5)
        next_fertile_end = next_ovulation + timedelta(days=1)

    result["next_period_start"] = next_period.isoformat()
    result["expected_period_start"] = next_period.isoformat()
    result["late_days"] = late_days
    result["is_late"] = bool(late_days)
    result["next_fertile_start"] = None if late_days else next_fertile_start.isoformat()
    result["next_fertile_end"] = None if late_days else next_fertile_end.isoformat()

    predicted_period_dates: set[str] = set()
    fertile_dates: set[str] = set()
    ovulation_dates: set[str] = set()
    cycle_start = anchor
    search_end = month_end + timedelta(days=cycle_length)
    while cycle_start <= search_end:
        if cycle_start > anchor:
            for day in _date_range(
                cycle_start, cycle_start + timedelta(days=period_length - 1)
            ):
                if month_start <= day <= month_end:
                    predicted_period_dates.add(day.isoformat())

        ovulation = cycle_start + timedelta(days=max(0, cycle_length - 14))
        fertile_start = ovulation - timedelta(days=5)
        fertile_end = ovulation + timedelta(days=1)
        for day in _date_range(fertile_start, fertile_end):
            if month_start <= day <= month_end:
                fertile_dates.add(day.isoformat())
        if month_start <= ovulation <= month_end:
            ovulation_dates.add(ovulation.isoformat())
        cycle_start += timedelta(days=cycle_length)

    # Do not invent new cycles while the expected period has not been recorded.
    visible = lambda dates: {d for d in dates if not late_days or d <= today.isoformat()}
    result["predicted_period_dates"] = sorted(visible(predicted_period_dates - recorded_dates))
    result["fertile_dates"] = sorted(visible(fertile_dates) - recorded_dates)
    result["ovulation_dates"] = sorted(visible(ovulation_dates) - recorded_dates)
    return result
