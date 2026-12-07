from datetime import date, timedelta
try:
    from .guests import current_guest_key
except ImportError:
    from guests import current_guest_key


def tracking_owner(user: dict | None) -> str:
    return f"user:{user['id']}" if user else f"guest:{current_guest_key()}"


def read_tracking(connection, user: dict | None) -> dict:
    row = connection.execute(
        "SELECT mode, last_period_date, cycle_resume_date FROM tracking_settings WHERE owner_key = ?",
        (tracking_owner(user),),
    ).fetchone()
    return dict(row) if row else {
        "mode": "cycle", "last_period_date": None, "cycle_resume_date": None
    }


def pregnancy_details(last_period_date: str, on_date: date) -> dict:
    start = date.fromisoformat(last_period_date)
    elapsed = (on_date - start).days
    return {
        "last_period_date": last_period_date,
        "due_date": (start + timedelta(days=280)).isoformat(),
        "weeks": max(0, elapsed) // 7,
        "days": max(0, elapsed) % 7,
        "trimester": 1 if elapsed < 98 else 2 if elapsed < 196 else 3,
        "elapsed_days": elapsed,
    }
