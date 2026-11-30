"""Downhill load and the shin-load guardrail (Patrick, Nov 29 2026).

Shins go first for him, and downhill running loads them hardest (eccentric
work), so two numbers are tracked from his Garmin runs:

  descent     metres of running descent per week (Garmin's elevation loss; for
              an activity without it, its elevation gain, as most runs are loops)
  cap         the last 3 weeks' average descent + 15%, never below 200 m. It
              rises slowly as his legs adapt; going over it is a warning.
  both jump   run miles AND descent each more than 10% above the last 3 weeks'
              average in the same week: a warning to keep the rest of the
              week's runs flat and easy.

Week to date is compared against the full cap (a warning once already over).
Coaching defaults (grades C/D), not a diagnosis; pain still goes through check-ins.
"""
from __future__ import annotations

from datetime import date, timedelta

from app import rules
from app.analysis.flags import Flag, Severity

FLOOR_M = rules.value("downhill_cap_floor_m")
RAMP = rules.value("downhill_cap_ramp")
BOTH = rules.value("shin_both_jump")
M_PER_MI = 1609.344


def week(conn, ws: date, until: date | None = None) -> dict:
    """Run miles and descent (m) for the week starting ``ws`` (to ``until``, inclusive)."""
    end = min(ws + timedelta(days=6), until) if until else ws + timedelta(days=6)
    r = conn.execute(
        """select coalesce(sum(distance_m), 0) as m,
                  coalesce(sum(coalesce(nullif(raw->>'elevationLoss', '')::real, elevation_gain_m, 0)), 0) as down
           from activities where sport = 'run' and local_date between %s and %s""", (ws, end)).fetchone()
    return {"miles": round(r["m"] / M_PER_MI, 1), "descent_m": round(r["down"])}


def check(conn, today: date) -> dict:
    """This week so far against the last 3 full weeks."""
    ws = today - timedelta(days=today.weekday())
    now = week(conn, ws, today)
    prev = [week(conn, ws - timedelta(weeks=k)) for k in (1, 2, 3)]
    avg_mi = sum(p["miles"] for p in prev) / 3
    avg_down = sum(p["descent_m"] for p in prev) / 3
    cap = max(FLOOR_M, round(avg_down * (1 + RAMP)))
    out = {"week_start": ws, **now, "cap_m": cap, "avg_miles": round(avg_mi, 1), "avg_descent_m": round(avg_down),
           "flags": []}
    if now["descent_m"] > cap:
        out["flags"].append(Flag("downhill_load", Severity.WARN,
                                 f"Downhill load this week {now['descent_m']} m, over the {cap} m cap: keep the "
                                 "rest of this week's runs flat (shins).",
                                 {"descent_m": now["descent_m"], "cap_m": cap}))
    if avg_mi and avg_down and now["miles"] > avg_mi * (1 + BOTH) and now["descent_m"] > avg_down * (1 + BOTH):
        out["flags"].append(Flag("shin_load", Severity.WARN,
                                 f"Run miles ({now['miles']:g}) and downhill ({now['descent_m']} m) both jumped "
                                 f"this week (3-week average {avg_mi:.1f} mi, {avg_down:.0f} m). Shins go first: "
                                 "flat and easy for the rest of the week.",
                                 {"miles": now["miles"], "descent_m": now["descent_m"]}))
    return out


def markdown(c: dict) -> str:
    return (f"**Downhill load**: {c['descent_m']} m this week (cap {c['cap_m']} m; 3-week average "
            f"{c['avg_descent_m']} m), {c['miles']:g} run miles (average {c['avg_miles']:g}).")
