"""Rollers readiness (feature 3, approved Nov 29 2026): ready for Chattanooga's bike?

From rides of 2 h+ in the last 28 days, against the race's demand (116 miles of
continuous rollers, ~270-330 m of climbing per hour):

  climbing    best outdoor climbing rate vs 300 m/h            up to 35 points
  duration    longest ride vs 5.5 h (a ~116-mile race ride)      up to 35 points
  durability  pace:HR decoupling on that longest ride: 5% or
              less full marks, 10% or more none                  up to 30 points
              (15 if decoupling isn't measured on that ride)
Score 0-100. A rough readiness guide (grade D), not a prediction.
"""
from __future__ import annotations

from datetime import date, timedelta

RACE_CLIMB = 300.0
RACE_HOURS = 5.5


def score(conn, today: date) -> dict | None:
    rides = conn.execute(
        """select local_date, title, coalesce(moving_s, duration_s) as s, elevation_gain_m, decoupling,
                  lower(coalesce(raw->'activityType'->>'typeKey', '')) as type
           from activities where sport = 'bike' and local_date between %s and %s
             and coalesce(moving_s, duration_s) >= 7200 order by local_date""",
        (today - timedelta(days=27), today)).fetchall()
    if not rides:
        return None
    outdoor = [r for r in rides if not any(w in r["type"] for w in ("indoor", "virtual")) and r["elevation_gain_m"]]
    best_climb = max((r["elevation_gain_m"] / (r["s"] / 3600) for r in outdoor), default=0.0)
    longest = max(rides, key=lambda r: r["s"])
    hours = longest["s"] / 3600
    climb_pts = 35 * min(1.0, best_climb / RACE_CLIMB)
    dur_pts = 35 * min(1.0, hours / RACE_HOURS)
    dec = longest["decoupling"]
    if dec is None:
        dur_note, dura_pts = "decoupling not measured", 15.0
    else:
        dura_pts = 30 * max(0.0, min(1.0, (0.10 - abs(dec)) / 0.05))
        dur_note = f"decoupling {abs(dec) * 100:.1f}%"
    total = round(climb_pts + dur_pts + dura_pts)
    return {"score": total, "best_climb_m_per_h": round(best_climb), "longest_h": round(hours, 1),
            "decoupling": dec,
            "text": f"Rollers readiness {total}/100: best climbing {best_climb:.0f} m/h (race ~{RACE_CLIMB:.0f}), "
                    f"longest ride {hours:.1f} h (race ~{RACE_HOURS:g}), {dur_note}."}
