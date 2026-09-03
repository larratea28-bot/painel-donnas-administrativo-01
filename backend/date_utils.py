"""BR-timezone date utilities shared by concursos + projects (deadline countdown)."""
from datetime import datetime, timezone, timedelta, date as date_type
from core import BR_TZ_OFFSET_HOURS


def br_today():
    """Return today's date in Brazil timezone (UTC-3, no DST)."""
    now_br = datetime.now(timezone.utc) + timedelta(hours=BR_TZ_OFFSET_HOURS)
    return now_br.date()


def days_to(deadline_str: str) -> int:
    """Days from BR today to deadline. Negative if past."""
    try:
        deadline = date_type.fromisoformat(deadline_str)
        return (deadline - br_today()).days
    except Exception:
        return 0
