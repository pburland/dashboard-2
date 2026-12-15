"""Corrections to recorded activities (Patrick, Dec 15 2026: "Today's swim is recorded inaccurately
by Garmin. It was completed in full at an average of 1:58/100 yd").

Garmin keeps its own record; the dashboard keeps the corrected numbers in activity_corrections and
re-applies them after every Garmin sync (the sync re-writes activities from Garmin each time), so
compliance, weekly volume and trends use the real swim. Coach can record one from chat
(tool correct_activity)."""
from __future__ import annotations

from datetime import date

YD = 0.9144


def apply(conn, activity_id: int | None = None) -> int:
    """Re-apply stored corrections (all, or one activity's). Returns rows changed."""
    q = """update activities a set distance_m = coalesce(c.distance_m, a.distance_m),
                                   moving_s = coalesce(c.moving_s, a.moving_s),
                                   duration_s = coalesce(c.duration_s, a.duration_s)
           from activity_corrections c
           where c.provider = a.provider and c.external_id = a.external_id"""
    if activity_id is not None:
        return conn.execute(q + " and a.id = %s", (activity_id,)).rowcount
    return conn.execute(q).rowcount


def planned_yards(conn, day: date) -> int | None:
    """The yards of the structured set planned for that day's swim."""
    from app.planning import swim_sets
    row = conn.execute("""select * from planned_workouts where plan_date = %s and sport = 'swim'
                          and status <> 'superseded' order by id limit 1""", (day,)).fetchone()
    if not row:
        return None
    swim_sets.load_context(conn)
    sw = swim_sets.for_session(dict(row), swim_sets.current_css())
    return int(sw["total"]) if sw and sw.get("unit") == "yd" else None


def correct(conn, day: date, sport: str, *, as_planned: bool = False, distance_yd: float | None = None,
            distance_mi: float | None = None, pace_s_per_100yd: float | None = None,
            pace_s_per_mi: float | None = None, moving_min: float | None = None,
            rest_s: float | None = None, note: str = "") -> dict:
    """Correct the day's recorded activity of one sport. Distance comes from the plan (as_planned, swims)
    or is given; moving time from the pace (or given); elapsed time is moving time plus rest_s (or the
    recorded elapsed time, if that is longer)."""
    act = conn.execute("""select * from activities where local_date = %s and sport = %s
                          order by duration_s desc nulls last limit 1""", (day, sport)).fetchone()
    if not act:
        return {"error": f"no {sport} recorded on {day}"}
    if as_planned and sport == "swim" and distance_yd is None:
        distance_yd = planned_yards(conn, day)
        if distance_yd is None:
            return {"error": f"no planned swim set on {day} to take the distance from"}
    dist_m = distance_yd * YD if distance_yd else (distance_mi * 1609.344 if distance_mi else None)
    moving = moving_min * 60 if moving_min else None
    if moving is None and dist_m and pace_s_per_100yd:
        moving = dist_m / YD / 100 * pace_s_per_100yd
    if moving is None and dist_m and pace_s_per_mi:
        moving = dist_m / 1609.344 * pace_s_per_mi
    elapsed = None
    if moving:
        elapsed = max(moving + (rest_s or 0), act["duration_s"] or 0)
    conn.execute(
        """insert into activity_corrections (provider, external_id, distance_m, moving_s, duration_s, note)
           values (%s, %s, %s, %s, %s, %s)
           on conflict (provider, external_id) do update set distance_m = excluded.distance_m,
             moving_s = excluded.moving_s, duration_s = excluded.duration_s, note = excluded.note""",
        (act["provider"], act["external_id"], dist_m, moving, elapsed, note or None))
    apply(conn, act["id"])
    conn.commit()
    return {"corrected": True, "date": str(day), "sport": sport,
            "was": {"distance_m": act["distance_m"], "duration_s": act["duration_s"]},
            "now": {"distance_m": round(dist_m, 1) if dist_m else None,
                    "moving_s": round(moving) if moving else None, "duration_s": round(elapsed) if elapsed else None}}
