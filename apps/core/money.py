"""Money helpers. All amounts are whole Kenyan shillings (KES)."""

import math
from datetime import date, datetime
from zoneinfo import ZoneInfo

NAIROBI = ZoneInfo("Africa/Nairobi")
LATE_DAY_MULTIPLIER = 1.5  # Matches the live app: the daily rate times 1.5 for each late day.


def nairobi_day(value) -> date:
    if isinstance(value, datetime):
        return value.astimezone(NAIROBI).date()
    return value


def late_return_fee(return_date, daily_rate, now=None):
    """Return (days_late, fee_kes). The return day itself is free."""
    now = now or datetime.now(NAIROBI)
    days_late = max(0, (nairobi_day(now) - nairobi_day(return_date)).days)
    if days_late == 0 or daily_rate is None or daily_rate <= 0:
        return 0, 0
    return days_late, round(days_late * float(daily_rate) * LATE_DAY_MULTIPLIER)


def rental_days(start, end):
    """Whole days, rounded up, with a minimum of one day."""
    seconds = (end - start).total_seconds()
    return max(1, math.ceil(seconds / 86400))
