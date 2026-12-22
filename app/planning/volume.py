"""Friel's season rules (Training Bible, Ch. 7; Patrick approved Dec 8 2026): weekly hours,
recovery cadence, Ironman base length after Happy Valley, and the taper weeks.

1. Weekly hours follow Friel's Table 7.5 (docs/research/friel_ch07_digest.md): the 500-hour
   column until the Chattanooga build starts, then the 600-hour column. Hours include lifting.
   The plan's sessions are lengthened toward the target (easy rides first, then swims); runs
   keep their own 10% ramp and the long ride its ladder. The hours themselves rise at most 10%
   a week over the last 3 weeks' biggest, so the new target is reached gradually.
2. Recovery cadence: a lighter week every 3rd week; from Feb 1 2027, base periods go to every
   4th week once resting HR and HRV are stable (checked from the Jan 31 checkpoint on, then
   locked). Build stays every 3rd week.
3. Ironman base after Happy Valley: 3 weeks if aerobic fitness held, up to 6 (Build 1 shorter)
   if the run faded, decided from the race-file analysis.
4. Taper weeks are Friel's peak weeks: a race-like session every 3-4 days, otherwise easy;
   weekly hours capped by Table 7.5's peak rows; the long ride and long run shrink.
"""
from __future__ import annotations

from datetime import date, timedelta

from app import rules

# Table 7.5 (three columns). Base and build rows: weeks 1, 2, 3 and the recovery week (4th).
FRIEL_HOURS = {
    500: {"prep": 8.5, "base1": (10.0, 12.0, 13.5, 7.0), "base2": (10.5, 12.5, 14.0, 7.0),
          "base3": (11.0, 13.5, 15.0, 7.0), "build1": (12.5, 12.5, 12.5, 7.0),
          "build2": (12.0, 12.0, 12.0, 7.0), "peak": (10.5, 8.5), "race": 7.0},
    600: {"prep": 10.0, "base1": (12.0, 14.5, 16.0, 8.5), "base2": (12.5, 15.0, 17.0, 8.5),
          "base3": (13.5, 16.0, 18.0, 8.5), "build1": (15.5, 15.5, 15.5, 8.5),
          "build2": (14.5, 14.5, 14.5, 8.5), "peak": (13.0, 10.0), "race": 8.5},
    700: {"prep": 12.0, "base1": (14.0, 16.5, 18.5, 10.0), "base2": (14.5, 17.5, 19.5, 10.0),
          "base3": (15.5, 18.5, 20.5, 10.0), "build1": (17.5, 17.5, 17.5, 10.0),
          "build2": (16.5, 16.5, 16.5, 10.0), "peak": (14.5, 11.5), "race": 10.0},
}
IM_BUILD_PHASE = "Build 1 (Ironman)"
RACE_SPECIFIC = "Race-specific block (Ironman)"      # was "Peak (Ironman)": Friel's Build 2 in load
HOURS_RAMP = 1.10
# Session ceilings when lengthening toward the weekly hours (minutes).
FILL_MAX = {"bike": 90, "swim": 60}
STRENGTH_MIN = {"base": 60, "prep": 60}             # per lifting session; 45 otherwise

BASE_CADENCE_FROM = date(2027, 2, 1)
CADENCE_CHECK_FROM = date(2027, 1, 31)
# Taper weeks (Friel's peak weeks): long ride in minutes and the long run's ceiling.
TAPER_LONG_BIKE = {1: 240, 2: 150}                  # Ironman step-down (~3 weeks out) and taper (~2)
TAPER_LONG_RUN_MAX_MIN = 75                         # the week before race week


# ── 1. weekly hours ──────────────────────────────────────────────────────
def column(conn, d: date) -> int:
    """500 until the Chattanooga build starts, then 600 (both rules, so they can change)."""
    from app import db
    start = next((p.start_date for p in db.load_phases(conn) if p.name == IM_BUILD_PHASE), None)
    return int(rules.value("annual_hours_im_build" if start and d >= start else "annual_hours"))


def peak_week(name: str) -> int | None:
    """1 or 2 for Friel's peak weeks (our race prep / step-down, then the taper), else None."""
    n = name.lower()
    if "taper" in n and "reverse" not in n:
        return 2
    if "step-down" in n or "race prep" in n:
        return 1
    return None


def row(name: str, kind: str) -> str | None:
    if peak_week(name):
        return "peak"
    if kind == "base":
        return "base3"                      # every base block here is Friel's Base 3 (repeated)
    if kind in ("build", "peak"):
        return "build1" if name.startswith("Build 1") else "build2"
    if kind in ("race", "prep"):
        return kind
    return None                             # transition, recovery, return: no target


def friel_hours(conn, ws: date, ph, week_idx: int, recovery: bool) -> tuple[float, str] | None:
    """Table 7.5's hours for the week, with the row used, or None (no target)."""
    r = row(ph.name, ph.kind)
    if r is None:
        return None
    col = column(conn, ws)
    v = FRIEL_HOURS[col][r]
    if r == "peak":
        return v[peak_week(ph.name) - 1], f"{col} h/yr, peak week {peak_week(ph.name)}"
    if isinstance(v, tuple):
        if recovery:
            return v[3], f"{col} h/yr, {r} recovery week"
        n = every(conn, ph.kind, ws)
        pos = min(week_idx % n, 2)
        return v[pos], f"{col} h/yr, {r} week {pos + 1}"
    return v, f"{col} h/yr, {r}"


def recent_hours(conn, ws: date, weeks: int = 3) -> float:
    """The biggest of the last ``weeks`` weeks' hours (planned or done; skipped don't count)."""
    best = 0.0
    for k in range(1, weeks + 1):
        s = ws - timedelta(days=7 * k)
        m = conn.execute("""select coalesce(sum(duration_min), 0) as m from planned_workouts
                            where plan_date between %s and %s and status in ('planned', 'done')
                              and sport <> 'race'""", (s, s + timedelta(days=6))).fetchone()["m"]
        best = max(best, float(m) / 60)
    return best


def _strength_min(drafts, kind: str) -> float:
    from app.planning.generator import STRENGTH_PER_WEEK, strength_per_week
    ws = min((x.date for x in drafts), default=None)
    ws = ws - timedelta(days=ws.weekday()) if ws else None
    n = max(sum(1 for x in drafts if x.sport == "strength"),
            strength_per_week(kind, ws) if ws else STRENGTH_PER_WEEK.get(kind, 0))
    return n * STRENGTH_MIN.get(kind, 45)


def planned_min(drafts, kind: str) -> float:
    return sum(x.duration_min or 0 for x in drafts if x.sport in ("run", "bike", "swim")) + \
        _strength_min(drafts, kind)


def fill(drafts, target_min: float, kind: str, bounds: dict, open_days: list[date] | None = None) -> float:
    """Lengthen the week toward ``target_min``, in this order, each sport under its weekly ceiling
    (phase_volume_targets); runs, the long ride and swim sets are never touched:
      1. easy rides, up to 90 min;
      2. structured rides (climbs, threshold, rollers): easy Z2 riding after the main set, up to 90 min;
      3. endurance/technique swims, up to 60 min;
      4. up to 2 added easy Z2 rides (indoor) on ``open_days`` without a ride, long run or brick.
    Returns the minutes added."""
    added = 0.0
    gap = target_min - planned_min(drafts, kind)
    ceil = {sp: (bounds.get(sp) or (0, 99))[1] * 60 for sp in ("bike", "swim")}
    have = {sp: sum(x.duration_min or 0 for x in drafts if x.sport == sp) for sp in ("bike", "swim")}
    steps = [
        ("bike", [x for x in drafts if x.sport == "bike" and not x.is_long and not x.is_key
                  and x.label != "brick" and x.duration_min], "longer easy ride"),
        ("bike", [x for x in drafts if x.sport == "bike" and not x.is_long and x.is_key
                  and x.kind not in ("test", "long") and x.label != "brick" and x.duration_min],
         "easy Z2 after the main set"),
        ("swim", [x for x in drafts if x.sport == "swim" and x.kind not in ("css", "test") and x.duration_min],
         "longer swim"),
    ]
    for sport, items, why in steps:
        for x in sorted(items, key=lambda x: x.duration_min):
            if gap <= 0:
                return added
            room = min(FILL_MAX[sport] - x.duration_min, ceil[sport] - have[sport], gap)
            room = (room // 5) * 5
            if room <= 0:
                continue
            x.duration_min += room
            x.structure["lengthened_for_hours"] = {"min": room, "how": why}
            if x.sport == "bike" and x.is_key:
                x.notes = ((x.notes or "") + f" Then {int(room)} min easy Z2 to finish (weekly hours).").strip()
            have[sport] += room
            gap -= room
            added += room
    from app.planning.generator import Draft
    n = sum(1 for x in drafts if (x.structure.get("gen_key") or "").startswith("bike:easy"))
    busy = {x.date for x in drafts if x.sport == "bike" or x.is_long or x.label == "brick" or x.sport == "race"}
    days = [d for d in (open_days or []) if d not in busy]
    load = {d: sum(x.duration_min or 0 for x in drafts if x.date == d) for d in days}
    for d in sorted(days, key=lambda d: (load[d], d))[:2]:
        mins = min(60, gap, ceil["bike"] - have["bike"])
        mins = (mins // 5) * 5
        if mins < 30:
            break
        n += 1
        drafts.append(Draft(d, "bike", "easy", "Easy ride Z2 (indoor)", zone="Z2", duration_min=mins,
                            notes="Added to reach the week's hours (Friel Table 7.5): steady Z2, any cadence.",
                            structure={"gen_key": f"bike:easy#{n}", "added_for_hours": True}))
        have["bike"] += mins
        gap -= mins
        added += mins
    return added


def cap(drafts, cap_min: float, kind: str) -> float:
    """Trim a taper week to ``cap_min``: easy sessions first, then the long ride; key sessions
    (the race-like ones) keep at least 30 min. Returns the minutes removed."""
    over = planned_min(drafts, kind) - cap_min
    removed = 0.0
    order = sorted([x for x in drafts if x.sport in ("bike", "swim", "run") and x.duration_min],
                   key=lambda x: (x.is_key or x.is_long, -(x.duration_min or 0)))
    for x in order:
        if over <= 0:
            break
        floor = 30 if (x.is_key or x.is_long) else 20
        cut = min(over, x.duration_min - floor)
        cut = (cut // 5) * 5 if cut >= 5 else 0
        if cut <= 0:
            continue
        x.duration_min -= cut
        if x.sport == "run" and x.distance_mi:
            from app.planning.generator import EASY_MIN_PER_MI, _round_half
            x.distance_mi = max(1.5, _round_half(x.duration_min / EASY_MIN_PER_MI))
            x.duration_min = round(x.distance_mi * EASY_MIN_PER_MI)
        over -= cut
        removed += cut
    return removed


def apply(conn, drafts, ws: date, ph, week_idx: int, recovery: bool, bounds: dict, healthy: bool,
          open_days: list[date] | None = None) -> dict | None:
    """Weekly hours for one week (called by the generator after sizing). Taper weeks are capped;
    other training weeks are filled toward the target, never by more than the 10% hours ramp.
    Recovery weeks and unhealthy weeks are left alone. Returns what it did (for the week's inputs)."""
    fh = friel_hours(conn, ws, ph, week_idx, recovery)
    if not fh:
        return None
    hours, label = fh
    out = {"friel_hours": hours, "row": label}
    if peak_week(ph.name):
        out["trimmed_min"] = cap(drafts, hours * 60, ph.kind)
        return out
    if recovery or not healthy:
        return out
    target = hours
    recent = recent_hours(conn, ws)
    if recent:
        target = min(target, recent * HOURS_RAMP)
    out["target_hours"] = round(target, 1)
    out["added_min"] = fill(drafts, target * 60, ph.kind, bounds, open_days)
    return out


# ── 2. recovery cadence ──────────────────────────────────────────────────
def _prefs(conn) -> dict:
    return (conn.execute("select user_prefs from profile where id = 1").fetchone() or {}).get("user_prefs") or {}


def every(conn, kind: str, d: date) -> int:
    """Weeks per cycle (the last is the lighter week) for a period kind on date ``d``."""
    base_every = int(rules.value("recovery_every_weeks"))
    if kind == "base" and d >= BASE_CADENCE_FROM and (_prefs(conn).get("base_cadence") or {}).get("every") == 4:
        return int(rules.value("recovery_every_weeks_base_stable"))
    return base_every


def markers_stable(conn, d: date) -> tuple[bool, str]:
    """Resting HR (7-day average) within 3 bpm of baseline and HRV (7-day) at least 90% of the
    previous 4 weeks'. Needs 4+ mornings of the last 7."""
    last = conn.execute("""select avg(resting_hr) as rhr, avg(hrv_ms) as hrv, count(resting_hr) as n
                           from recovery where day between %s and %s""", (d - timedelta(days=6), d)).fetchone()
    prior = conn.execute("""select avg(hrv_ms) as hrv, percentile_cont(0.5) within group (order by resting_hr) as rhr
                            from recovery where day between %s and %s""",
                         (d - timedelta(days=34), d - timedelta(days=7))).fetchone()
    base = (conn.execute("select resting_hr_baseline from profile where id = 1").fetchone() or {}).get(
        "resting_hr_baseline") or prior["rhr"]
    if not last["n"] or last["n"] < 4 or base is None:
        return False, "not enough morning readings in the last week"
    rhr = float(last["rhr"])
    if rhr > float(base) + 3:
        return False, f"resting HR {rhr:.0f} vs baseline {float(base):.0f}"
    if last["hrv"] and prior["hrv"] and float(last["hrv"]) < 0.9 * float(prior["hrv"]):
        return False, f"HRV {float(last['hrv']):.0f} ms vs {float(prior['hrv']):.0f} ms before"
    return True, f"resting HR {rhr:.0f} (baseline {float(base):.0f})" + \
        (f", HRV {float(last['hrv']):.0f} ms" if last["hrv"] else "")


def decide_base_cadence(conn, today: date) -> dict | None:
    """From Jan 31 2027 (the End of Base 3 checkpoint), each morning until it passes: stable
    markers lock base periods to a lighter week every 4th week. Unstable: stays every 3rd."""
    if today < CADENCE_CHECK_FROM:
        return None
    cur = _prefs(conn).get("base_cadence") or {}
    if cur.get("every") == 4:
        return None
    ok, why = markers_stable(conn, today)
    val = {"every": 4 if ok else 3, "checked_on": today.isoformat(), "why": why}
    from psycopg.types.json import Jsonb
    conn.execute("update profile set user_prefs = coalesce(user_prefs, '{}'::jsonb) || jsonb_build_object("
                 "'base_cadence', %s::jsonb) where id = 1", (Jsonb(val),))
    if ok:
        from app import notify
        notify.queue(conn, "plan", "Base weeks: lighter week every 4th",
                     f"Recovery markers are stable ({why}), so base training now has 3 building weeks "
                     "before each lighter week (Friel's default).", dedupe="base_cadence_4")
    return val


# ── 3. Ironman base length from the Happy Valley result ─────────────────
IM_BASE_PHASE = "Ironman base"


def ironman_base_weeks(analysis: dict) -> tuple[int, str]:
    """3 weeks if the run held (drift <= 5%), 4 if it drifted a little (5-8%), 6 if it faded."""
    dec = ((analysis or {}).get("run") or {}).get("decoupling")
    if dec is None:
        return 3, "no run drift in the race file, so the standard 3 weeks"
    if dec > 0.08:
        return 6, f"your run faded ({dec:.0%} heart-rate drift): 6 weeks of base, Build 1 shorter"
    if dec > 0.05:
        return 4, f"your run drifted a little ({dec:.0%}): 4 weeks of base"
    return 3, f"your run held ({dec:.0%} drift): aerobic fitness is there, 3 weeks of base"


def set_ironman_base(conn, today: date) -> dict | None:
    """After the Happy Valley analysis is saved: set the Ironman base length once (before it starts)."""
    from app.planning import race_plan
    p = race_plan._profile(conn, race_plan.HV)
    res = p.get("result") or {}
    if not res.get("analysis") or res.get("ironman_base"):
        return None
    base = conn.execute("select id, start_date, end_date from phases where name = %s", (IM_BASE_PHASE,)).fetchone()
    build = conn.execute("select id, start_date, end_date from phases where name = %s", (IM_BUILD_PHASE,)).fetchone()
    if not base or not build or today >= base["start_date"] + timedelta(days=7):
        return None
    weeks, why = ironman_base_weeks(res["analysis"])
    end = base["start_date"] + timedelta(days=7 * weeks - 1)
    end = min(end, build["end_date"] - timedelta(days=14))         # Build 1 keeps at least 2 weeks
    # Build 1 moves first so the two never overlap (phases_no_overlap).
    conn.execute("update phases set start_date = %s where id = %s", (end + timedelta(days=1), build["id"]))
    conn.execute("update phases set end_date = %s where id = %s", (end, base["id"]))
    from psycopg.types.json import Jsonb
    out = {"weeks": (end - base["start_date"]).days // 7 + 1, "why": why, "set_on": today.isoformat()}
    conn.execute("update races set result = %s where id = %s", (Jsonb(res | {"ironman_base": out}), p["id"]))
    from app import notify
    notify.queue(conn, "plan", f"Ironman base: {out['weeks']} weeks",
                 f"From your Happy Valley race file: {why}. Build 1 starts {end + timedelta(days=1):%b %-d}.",
                 dedupe="ironman_base_weeks")
    conn.commit()
    return out


# ── 4. taper weeks ──────────────────────────────────────────────────────
def taper_long_bike(name: str, ironman: bool) -> int | None:
    """Ironman step-down and taper only; Happy Valley's race-prep week keeps its race-simulation brick
    and its taper has no long ride."""
    pw = peak_week(name)
    return TAPER_LONG_BIKE[pw] if pw and ironman and "race prep" not in name.lower() else None
