"""Summer heat exposure (approved Nov 29 2026; outside review Card 5).

Chattanooga in late September can be hot. Training through an Arlington July
and August acclimates him naturally, and acclimation fades within 1-2 weeks,
so it can't be banked early. This tracks it:

  hot session    an outdoor run or ride of 30+ min with a peak heat index of
                 80°F or more (indoor KICKR rides don't count)
  acclimated     6+ hot sessions in the last 14 days (coaching default, grade C:
                 most adaptation comes in 5-14 days of exposure)
  last 3 weeks   if he isn't acclimated in the 21 days before the race, the app
                 suggests sauna or a hot bath after easy sessions, 3-4 times a
                 week, 20-30 min (only then; never earlier).
Heat limits are not loosened for acclimation (the limits stay as they are).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

HOT_F = 80.0
MIN_MIN = 30
ACCLIMATED_SESSIONS = 6
WINDOW_DAYS = 14
INDOOR = ("indoor", "virtual", "treadmill")


def record_yesterday(conn, today: date, hours) -> int:
    """Store the peak heat index for yesterday's outdoor runs and rides."""
    from app.health.heat_illness import session_heat_index
    if not hours:
        return 0
    tz = hours[0].time.tzinfo
    rows = conn.execute(
        """select id, start_local, local_date, coalesce(moving_s, duration_s) as s,
                  lower(coalesce(raw->'activityType'->>'typeKey', raw->>'activityType', '')) as type
           from activities where local_date = %s and sport in ('run', 'bike')""",
        (today - timedelta(days=1),)).fetchall()
    n = 0
    for r in rows:
        if not r["s"] or r["s"] < MIN_MIN * 60 or any(w in r["type"] for w in INDOOR):
            continue
        hi = session_heat_index(hours, r["start_local"].replace(tzinfo=tz), r["s"] / 60)
        if hi is None:
            continue
        conn.execute("""insert into activity_heat (activity_id, local_date, heat_index_f, minutes)
                        values (%s, %s, %s, %s) on conflict (activity_id) do update
                        set heat_index_f = excluded.heat_index_f""", (r["id"], r["local_date"], hi, r["s"] / 60))
        n += 1
    return n


def status(conn, today: date) -> dict:
    rows = conn.execute("""select local_date, heat_index_f, minutes from activity_heat
                           where local_date between %s and %s and heat_index_f >= %s""",
                        (today - timedelta(days=WINDOW_DAYS - 1), today, HOT_F)).fetchall()
    return {"hot_sessions_14d": len(rows), "hot_minutes_14d": round(sum(r["minutes"] for r in rows)),
            "acclimated": len(rows) >= ACCLIMATED_SESSIONS}


def sauna_advice(conn, today: date, race_date: date | None, always: bool = False, days: int = 21) -> str | None:
    """In the ``days`` before a race: passive heat if not acclimated (Chattanooga, 21 days), or
    regardless with ``always`` (Happy Valley: the last 14 days, Patrick's choice Dec 2 2026)."""
    if not race_date or not (0 < (race_date - today).days <= days):
        return None
    s = status(conn, today)
    if always:
        if (race_date - today).days <= 2:
            return None                                # rest the last 2 days
        return ("Heat prep for race day: sauna or a hot bath (~40°C) for 20-30 min after easy sessions, 3-4 times "
                "this week. Drink and salt after; skip it if you feel unwell, and stop 2 days before the race.")
    if s["acclimated"]:
        return None
    return (f"Only {s['hot_sessions_14d']} hot sessions in the last 2 weeks: Chattanooga may be hot. Add sauna or a "
            "hot bath (~40°C) for 20-30 min after easy sessions, 3-4 times a week, until race week. Drink and salt "
            "after; skip it if you feel unwell.")
