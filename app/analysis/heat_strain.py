"""Heat-strain score (feature 1, approved Nov 29 2026): is he adapting to the heat?

After each hot session (outdoor, heat index 80°F+; app/analysis/heat_exposure.py)
the next night's resting HR and HRV (Oura) are compared with the 14 days before:

  rhr_rise   next-night resting HR minus the 14-day mean (bpm)
  hrv_drop   percent below the 14-day mean HRV
  score      10 x rhr_rise + 2 x hrv_drop, kept within 0-100. Lower is better:
             under 20 low strain, 20-50 moderate, over 50 high.

Adaptation shows as the score falling across the summer (the last 14 days vs
the first hot sessions). Coaching heuristic (grade D): heat adaptation lowers
exercise and resting heart rate, but nightly numbers are noisy, so it needs 3+
hot sessions before it says anything.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

MIN_SESSIONS = 3


def per_session(conn, since: date, until: date) -> list[dict]:
    hot = conn.execute("""select distinct local_date from activity_heat where heat_index_f >= 80
                          and local_date between %s and %s order by 1""", (since, until)).fetchall()
    out = []
    for h in hot:
        d = h["local_date"]
        night = conn.execute("select resting_hr, hrv_ms from recovery where day = %s", (d + timedelta(days=1),)).fetchone()
        base = conn.execute("""select avg(resting_hr) as rhr, avg(hrv_ms) as hrv from recovery
                               where day between %s and %s""", (d - timedelta(days=14), d - timedelta(days=1))).fetchone()
        if not night or night["resting_hr"] is None or not base["rhr"]:
            continue
        brhr, bhrv = float(base["rhr"]), float(base["hrv"]) if base["hrv"] else None
        rise = night["resting_hr"] - brhr
        drop = ((bhrv - night["hrv_ms"]) / bhrv * 100) if (bhrv and night["hrv_ms"]) else 0.0
        out.append({"date": d, "rhr_rise": round(rise, 1), "hrv_drop_pct": round(drop, 1),
                    "score": round(max(0.0, min(100.0, 10 * rise + 2 * drop)))})
    return out


def word(score: float) -> str:
    return "low" if score < 20 else "moderate" if score <= 50 else "high"


def summary(conn, today: date) -> dict | None:
    """The summer so far (from Jun 1): recent strain vs the first hot sessions."""
    start = date(today.year, 6, 1)
    if not 6 <= today.month <= 10:                 # a summer measure
        return None
    s = per_session(conn, start, today)
    if len(s) < MIN_SESSIONS:
        return {"sessions": len(s), "text": f"Heat strain: needs {MIN_SESSIONS}+ hot sessions with Oura data "
                                             f"({len(s)} so far)."}
    recent = [x["score"] for x in s if x["date"] > today - timedelta(days=14)] or [s[-1]["score"]]
    first = [x["score"] for x in s[:3]]
    now, then = mean(recent), mean(first)
    trend = "adapting" if now < then - 5 else "not adapting yet" if now > then + 5 else "steady"
    return {"sessions": len(s), "score": round(now), "first_score": round(then), "trend": trend,
            "text": f"Heat strain {round(now)} ({word(now)}), {trend} (first hot sessions: {round(then)})."}
