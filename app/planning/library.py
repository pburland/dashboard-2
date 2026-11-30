"""Chattanooga workout library (approved Nov 29 2026; step 3 of the rebuild).

The planner still builds each week from the period's template. This module
then turns some template sessions into Chattanooga-specific workouts, in two
passes so run volume and the 10% ramp see the real distances:

  before run sizing  hill repeats (the Thursday tempo, Build 1 and every other
                     Build 2 week), race-simulation brick runs (Jul and Aug)
  after sizing       rollers rides, the monthly hilly long run, monthly
                     open-water swims (May-Sep), rolling bricks, the 3 race
                     rehearsal rides (Jun, Jul, Aug), and the carbs-per-hour
                     target on every long session from January (gut training)

  rollers       the Wednesday bike in Build 1, Build 2 and Peak. KICKR: steady
                Z2 with 1-3 min surges to the low end of threshold, 6 surges
                rising to 12. Outdoors (W&OD west of Leesburg, Rock Creek):
                270-330 m of climbing per hour, the race's rate.
  hill repeats  Barton Avenue (~7%): 60-90 s uphill hard, jog down easy;
                6 repeats in Build 1 week 1, +1 a week, 10-12 in Build 2.
  hilly long    once a month (Build 1/2): the long run on a hilly route with
                2 climbs in the last third.
  open water    once a month May-Sep: the Friday endurance swim, sighting.
  rehearsals    the last eligible Saturday long ride of Jun, Jul and Aug:
                race-day fueling and kit; Jul and Aug are full simulations
                (4-5 h of rollers, then a 45-60 min hilly run).
Nothing here runs in a recovery week except the fueling target, and nothing
changes a session the health gate holds back (the planner drops those first).
"""
from __future__ import annotations

from datetime import date, timedelta

BUILD_IM = ("Build 1 (Ironman)", "Build 2 (Ironman)")
ROLLERS_PHASES = BUILD_IM + ("Peak (Ironman)",)
OPEN_WATER_MONTHS = (5, 6, 7, 8, 9)
REHEARSAL_MONTHS = (6, 7, 8)
SIMULATION_MONTHS = (7, 8)
CLIMB_M_PER_H = (270, 330)
HILL_ROUTES = "Military Road or the Glebe Road hills, the Custis Trail climbs, or a treadmill at 7%"
ROLLER_ROUTES = "W&OD west of Leesburg or Rock Creek"
SIM_BRICK_MI = 5.0          # ~45-60 min hilly run off the bike


def carbs_per_hour(d: date) -> int:
    """Gut training: the long-session carb target climbs to race rate by July."""
    if d < date(2027, 1, 1):
        return 0
    if d < date(2027, 3, 1):
        return 60
    if d < date(2027, 5, 1):
        return 70
    if d < date(2027, 7, 1):
        return 80
    return 90


def fuel_line(g: int, sport: str) -> str:
    if sport == "run":
        return (f"{g} g carbs/hour from 30 min in: a Maurten Gel 100 (25 g) every 20-25 min, CAF 100 for the "
                "last hour; water + PH 1000 for sodium. Note how your gut felt in the check-in.")
    return (f"{g} g carbs/hour from the first 20 min: Maurten Drink Mix 160 (40 g per bottle) + a Gel 100 "
            "every 30-40 min; PH 1000 for sodium. Practice with the race products; note your gut in the check-in.")


def _used_this_month(conn, tag: str, d: date, ws: date) -> bool:
    """Has a session with this library tag already been planned or done this month,
    in an earlier week? (This week is being re-planned, so it doesn't count.)"""
    first = d.replace(day=1)
    return conn.execute(
        """select 1 from planned_workouts where structure->>'library' = %s and plan_date >= %s and plan_date < %s
           and status in ('planned', 'done') limit 1""", (tag, first, ws)).fetchone() is not None


def _tag(x, tag: str, title: str, steps: list[str], zone: str | None = None) -> None:
    x.structure.update(library=tag, library_title=title, steps=steps)
    if zone:
        x.zone = zone


def pre_size(conn, drafts, ws: date, ph, recovery: bool, week_idx: int) -> None:
    """Kind changes and fixed distances that run sizing must see."""
    if recovery or ph.name not in ROLLERS_PHASES:
        return
    for x in drafts:
        if (x.sport == "run" and x.kind == "tempo" and ph.name in BUILD_IM
                and (ph.name == BUILD_IM[0] or week_idx % 2 == 0)):
            x.kind = "hills"
        if (x.sport == "run" and x.kind == "brick" and x.date.month in SIMULATION_MONTHS
                and x.date.weekday() == 5 and _rehearsal_week(conn, x.date, ws)):
            x.distance_mi = SIM_BRICK_MI


def _rehearsal_week(conn, d: date, ws: date) -> bool:
    """The rehearsal is the last Saturday of the month, or the one before if needed
    (first one that isn't already taken this month)."""
    last_sat = max(date(d.year, d.month, k) for k in range(22, 32)
                   if _valid(d.year, d.month, k) and date(d.year, d.month, k).weekday() == 5)
    if d not in (last_sat, last_sat - timedelta(days=7)) or _used_this_month(conn, "rehearsal", d, ws):
        return False
    return d == last_sat or _off_week(conn, last_sat)


def _valid(y: int, m: int, k: int) -> bool:
    try:
        date(y, m, k)
        return True
    except ValueError:
        return False


def _off_week(conn, d: date) -> bool:
    """The second-last Saturday stands in when the last one falls in a recovery, taper or
    race week (recovery: every 3rd week of a base or build period, as the planner counts)."""
    from app import db, rules
    from app.periodization.phases import NoPhaseDefined, phase_for
    try:
        ph = phase_for(db.load_phases(conn), d)
    except NoPhaseDefined:
        return True
    if ph.kind in ("race", "transition"):
        return True
    every = rules.value("recovery_every_weeks")
    ws = d - timedelta(days=d.weekday())
    return ph.kind in ("base", "build") and ((ws - ph.start_date).days // 7) % every == every - 1


def post_size(conn, drafts, ws: date, ph, recovery: bool, week_idx: int, stops) -> None:
    from app import travel
    for x in drafts:
        if x.sport in ("run", "bike") and x.is_long and (g := carbs_per_hour(x.date)):
            mins = x.duration_min or 0
            if (x.sport == "bike" and mins >= 90) or (x.sport == "run" and mins >= 75):
                x.structure["fuel"] = fuel_line(g, x.sport)
    if recovery:
        return
    away = {x.date: travel.place_for(stops, x.date).away for x in drafts}
    sats = [x for x in drafts if x.date.weekday() == 5 and x.sport == "bike" and x.label == "brick"]
    rehearsal_week = bool(sats) and sats[0].date.month in REHEARSAL_MONTHS and ph.name in ROLLERS_PHASES \
        and _rehearsal_week(conn, sats[0].date, ws)
    for x in drafts:
        if x.sport == "bike" and x.kind == "threshold" and ph.name in ROLLERS_PHASES:
            _rollers(x, ph, week_idx)
        elif x.sport == "run" and x.kind == "hills":
            _hills(x, ph, week_idx)
        elif (x.sport == "run" and x.kind == "long" and ph.name in BUILD_IM and not away[x.date]
              and not rehearsal_week and not _used_this_month(conn, "hilly_long", x.date, ws)):
            _tag(x, "hilly_long", "Long run (hilly)",
                 ["Hilly route: put 2 solid climbs in the last third, like Barton Avenue late in the race.",
                  "Easy effort everywhere else; walk the steepest bits if HR runs away.",
                  "Run the downhills relaxed and short-striding (the downhill load counts toward your shin cap)."])
        elif (x.sport == "swim" and x.kind == "easy" and x.date.month in OPEN_WATER_MONTHS and x.date.weekday() in (3, 4)
              and not away[x.date] and not _used_this_month(conn, "open_water", x.date, ws)):
            spot = _pref(conn, "open_water_spot")
            x.kind = "open_water"
            _tag(x, "open_water", "Open-water swim (sighting)",
                 [f"Where: {spot}." if spot else "Where: pick your spot (tell Coach, e.g. \"open water at Lake Anna\").",
                  "Never alone: a buddy, a lifeguarded beach or a group swim, and a bright buoy.",
                  "Sight every 6-8 strokes; practise a few deep-water starts and swimming straight to a buoy.",
                  "Wear what you'll race in (swimskin or wetsuit) to test fit and chafing."])
    _bricks_and_rehearsals(conn, drafts, ws, ph)


def _rollers(x, ph, week_idx: int) -> None:
    n = min(12, 6 + week_idx) if ph.name != "Peak (Ironman)" else 10
    x.kind = "rollers"
    x.duration_min = max(x.duration_min or 60, 75)
    lo, hi = CLIMB_M_PER_H
    _tag(x, "rollers", "Rollers ride", [
        "15 min easy to warm up.",
        f"KICKR: {n} surges of 1-3 min to the low end of threshold (like a roller), each followed by 3-4 min "
        "steady Z2. Stay seated on some, stand on some.",
        f"Outdoors instead ({ROLLER_ROUTES}): aim for {lo}-{hi} m of climbing per hour, push the climbs to "
        "threshold heart rate and recover over the top.",
        "10 min easy to finish."], zone="Z3")


def _hills(x, ph, week_idx: int) -> None:
    n = min(10, 6 + week_idx) if ph.name == BUILD_IM[0] else min(12, 10 + week_idx // 2)
    x.duration_min = max(x.duration_min or 0, 25 + 3 * n)        # warm-up, reps with the jog down, cool-down
    _tag(x, "hills", "Hill repeats (Barton Avenue)", [
        "15 min easy to warm up.",
        f"{n} × 60-90 s up a 6-8% hill, hard but controlled (about threshold heart rate, RPE 8).",
        "Jog or walk down easy every time; that's the recovery. Short strides downhill to spare the shins.",
        f"Where: {HILL_ROUTES}.",
        "10 min easy to finish."], zone="Z4")


def _bricks_and_rehearsals(conn, drafts, ws: date, ph) -> None:
    if ph.name not in ROLLERS_PHASES:
        return
    sat = [x for x in drafts if x.date.weekday() == 5]
    ride = next((x for x in sat if x.sport == "bike" and x.label == "brick"), None)
    run = next((x for x in sat if x.sport == "run" and x.kind == "brick"), None)
    if not ride or not run:
        return
    d = ride.date
    rehearsal = d.month in REHEARSAL_MONTHS and _rehearsal_week(conn, d, ws)
    if rehearsal:
        sim = d.month in SIMULATION_MONTHS
        if sim:
            ride.duration_min = min(300, max(ride.duration_min or 0, 240))
        g = carbs_per_hour(d)
        _tag(ride, "rehearsal", "Race rehearsal ride" + (" (race simulation)" if sim else ""), [
            "Race-day morning: the breakfast you'll eat in Chattanooga, 3 h before; race kit and race bottles.",
            f"Rollers route ({ROLLER_ROUTES}) or KICKR rollers: race effort, never above threshold HR on the climbs.",
            f"Full race fueling: {g} g carbs/hour with Maurten + PH 1000, exactly as planned for the race.",
            "Afterwards: write down what you ate, how your gut felt, and your heart rate in the last hour."])
        _tag(run, "rehearsal", "Brick: race-pace run off the bike" if sim else "Brick: run off the bike (hilly)", [
            ("45-60 min on a hilly route, at your planned Ironman run effort; walk the steepest climb like "
             "Barton Avenue." if sim else "Run off the bike, with one hill in the middle."),
            "Keep fueling on the run: a gel every 20-25 min."])
    else:
        _tag(run, "rolling_brick", "Brick: run off the bike (one hill)", [
            "Straight off the bike: settle in for 5 min, then include one hill in the middle (Barton-style).",
            "Easy effort; the point is running well on tired legs over a climb."])


def _pref(conn, key: str):
    prefs = (conn.execute("select user_prefs from profile where id = 1").fetchone() or {}).get("user_prefs") or {}
    return prefs.get(key)
