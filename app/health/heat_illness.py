"""Heat illness in the health check (Patrick, Nov 29 2026; outside review Card 5).

A heat illness is recorded (heat_events) when:
  * a check-in reports heat symptoms (dizzy, chills in the heat, stopped
    sweating, confused or sick in the heat), or
  * the morning after a hot session (heat index >= 85°F during a run or ride of
    30+ min) resting HR is >= baseline + 7 AND the ring temperature is >= +0.5°C.
What it does:
  * easy only (Z2 cap, no long-run growth) on the day and the next 2 (48 h);
  * the heat go/no-go limits drop 5°F for the rest of the season (300 days).
Thresholds are conservative defaults (grade D), not a diagnosis: real heat
stroke (confusion, collapse, hot dry skin) is an emergency, not an app flag.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from app import rules

BLOCK_DAYS = rules.value("heat_illness_block_days")
SEASON_DAYS = rules.value("heat_illness_season_days")
HOT_F = 85.0
RHR_RISE = 7
TEMP_RISE_C = 0.5


def record(conn, on: date, source: str, detail: str = "") -> bool:
    r = conn.execute("""insert into heat_events (event_on, source, detail) values (%s, %s, %s)
                        on conflict (event_on, source) do nothing returning id""", (on, source, detail)).fetchone()
    return r is not None


def events(conn, since: date, until: date) -> list[dict]:
    return conn.execute("select * from heat_events where event_on between %s and %s order by event_on",
                        (since, until)).fetchall()


def lowered(conn, d: date) -> bool:
    """True when the heat limits are 5°F lower: a heat illness earlier this season."""
    return bool(events(conn, d - timedelta(days=SEASON_DAYS), d))


def reason_for(conn, d: date) -> str | None:
    """Easy-only reason if a heat illness covers day ``d`` (its day and the next 2)."""
    hit = events(conn, d - timedelta(days=BLOCK_DAYS), d)
    if not hit:
        return None
    e = hit[-1]
    until = e["event_on"] + timedelta(days=BLOCK_DAYS)
    return (f"Heat illness {e['event_on']:%b %-d} ({e['detail'] or e['source']}): easy only through {until:%A}; "
            f"heat limits are {rules.value('heat_illness_offset_f'):g}°F lower for the rest of the season.")


def session_heat_index(hours, start: datetime, minutes: float) -> float | None:
    from app.analysis.heat import heat_index_f
    end = start + timedelta(minutes=minutes)
    w = [h for h in hours if h.time < end and h.time + timedelta(hours=1) > start]
    return max((heat_index_f(h.temp_f, h.rel_humidity) for h in w), default=None)


def detect(conn, today: date, hours) -> str | None:
    """Morning check: yesterday hot + today's RHR and temperature up -> record it.
    ``hours``: hourly weather covering yesterday (HourlyWeather, local time)."""
    rec = conn.execute("select resting_hr, temp_deviation_c from recovery where day = %s", (today,)).fetchone()
    base = (conn.execute("select resting_hr_baseline from profile where id = 1").fetchone() or {}).get(
        "resting_hr_baseline")
    if not rec or not base or rec["resting_hr"] is None or rec["temp_deviation_c"] is None:
        return None
    if rec["resting_hr"] < base + RHR_RISE or rec["temp_deviation_c"] < TEMP_RISE_C:
        return None
    acts = conn.execute("""select start_local, coalesce(moving_s, duration_s) as s, sport from activities
                           where local_date = %s and sport in ('run', 'bike')""", (today - timedelta(days=1),)).fetchall()
    tz = hours[0].time.tzinfo if hours else None
    for a in acts:
        if not a["s"] or a["s"] < 30 * 60:
            continue
        hi = session_heat_index(hours, a["start_local"].replace(tzinfo=tz), a["s"] / 60)
        if hi is not None and hi >= HOT_F:
            detail = (f"after a {hi:.0f}°F {a['sport']}: resting HR {rec['resting_hr']} "
                      f"(baseline {base}), temperature +{rec['temp_deviation_c']:.1f}°C")
            if record(conn, today - timedelta(days=1), "signals", detail):
                return detail
    return None
