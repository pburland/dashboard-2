"""Travel fatigue: automatic easy days after travel (feature 2, approved Nov 29 2026).

Easy only (Z2 cap, no long-run growth) on a day when:
  * yesterday was a no-training travel day, or he arrived yesterday by a long
    drive or a flight (travel.mode);
  * the time zone moved 3+ hours: easy for 1 day per 3 hours, at most 3 days;
  * he came back from altitude (a stop at 2,500 m or higher, e.g. Cotopaxi)
    within the last 5 days (approved: 5 easy days after, relapse watch on alert).
Coaching defaults (grade C/D). The relapse watch separately ignores RHR and HRV
for 3 days after a 5+ hour time-zone change and while at altitude.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ALTITUDE_M = 2500
ALTITUDE_EASY_DAYS = 5
TZ_HOURS_PER_DAY = 3
TZ_MAX_DAYS = 3


def _stop(stops, d: date) -> dict | None:
    return next((r for r in stops if r["start_date"] <= d <= r["end_date"]), None)


def _offset(stops, d: date, home_tz: str) -> float:
    r = _stop(stops, d)
    tz = r["tz_name"] if r else home_tz
    return datetime.combine(d, time(12), ZoneInfo(tz)).utcoffset().total_seconds() / 3600


def reason_for(conn, d: date) -> str | None:
    from app import travel
    from app.config import load_settings
    stops = travel.load(conn)
    today_stop = _stop(stops, d)
    if today_stop is not None and not today_stop["sports"]:
        return None                                          # a no-training day already
    # Back from altitude.
    for r in stops:
        if (r.get("altitude_m") or 0) >= ALTITUDE_M and r["end_date"] < d <= r["end_date"] + timedelta(days=ALTITUDE_EASY_DAYS):
            n = (d - r["end_date"]).days
            last = r["end_date"] + timedelta(days=ALTITUDE_EASY_DAYS)
            return (f"Back from altitude ({r['place']}) {n} day{'s' if n > 1 else ''} ago: easy only through "
                    f"{last:%a %b %-d}; the relapse watch is on alert.")
    y = d - timedelta(days=1)
    ystop = _stop(stops, y)
    if ystop is not None and not ystop["sports"]:
        return "Yesterday was a travel day: easy only today."
    arrived = next((r for r in stops if r["start_date"] == y and r.get("mode") in ("drive", "flight")), None)
    if arrived:
        how = "a long drive" if arrived["mode"] == "drive" else "a flight"
        return f"Arrived in {arrived['place']} yesterday after {how}: easy only today."
    home_tz = load_settings().tz_name
    for back in range(TZ_MAX_DAYS):
        day = d - timedelta(days=back)
        shift = abs(_offset(stops, day, home_tz) - _offset(stops, day - timedelta(days=1), home_tz))
        if shift >= TZ_HOURS_PER_DAY:
            days = min(TZ_MAX_DAYS, int(shift // TZ_HOURS_PER_DAY))
            if back < days:
                last = day + timedelta(days=days - 1)
                return f"{shift:g}-hour time-zone change: easy only through {last:%a %b %-d}."
    return None
