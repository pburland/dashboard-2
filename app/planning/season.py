"""The season as code: training periods and weekly templates from the race choice.

IRONMAN Chattanooga (Sun Sep 26 2027) is the A race. The B race is DECIDED (Dec 2
2026): IRONMAN 70.3 Pennsylvania Happy Valley, Sun May 23 2027, a hilly bike
(~3,400 ft, Centre Hall ~3 mi at ~5%). Version "pa" is the season of record,
re-derived from both race dates (approved Dec 2 2026):

  Base 3 (muscle block 1)  Dec 14 - Jan 31    Base 4 (hills; Cotopaxi)  Feb 1 - Mar 28
  Build 1 / 2 (70.3)       Mar 29 - May 9     taper May 10-16, race week May 17-23
  Recovery May 24-30       Ironman base May 31 - Jun 20, Build 1 Jun 21 - Aug 1,
  Build 2 Aug 2-22, Peak Aug 23 - Sep 5, step-down / taper / race week Sep 6-26,
  reverse taper and transition to Oct 24.

ARCHIVED (superseded Dec 2 2026, kept for the record): "pr" (70.3 Puerto Rico, Mar 14)
and "texas" (70.3 Texas, Apr 4).

Muscle blocks (Patrick, Nov 29 2026: "get big, muscular and vascular, then lean
out"): the two base periods lift 3x a week (Push / Pull / Legs, hypertrophy);
build periods keep 2 maintenance sessions, peak 1.

``sql(version, from_date)`` renders the change as SQL (seed 026 is exactly that
for "pr" from Dec 14 2026; a test keeps them equal). ``apply(conn, ...)`` runs it,
for the later switch to Texas. Periods that ended before ``from_date`` are kept;
the period running on ``from_date`` is cut to the day before.
"""
from __future__ import annotations

from datetime import date, timedelta

D = date.fromisoformat
VERSIONS = ("pa", "pr", "texas")
ARCHIVED = ("pr", "texas")
CURRENT = "pa"
B_RACE = {"pa": "IRONMAN 70.3 Pennsylvania Happy Valley", "pr": "IRONMAN 70.3 Puerto Rico",
          "texas": "IRONMAN 70.3 Texas"}
# Max-strength block (Dec 2 2026): heavy 3-5 reps, ending 6 weeks before the 70.3.
MAX_STRENGTH = (date(2027, 2, 1), date(2027, 4, 11))


def strength_mode(d: date) -> str:
    return "max" if MAX_STRENGTH[0] <= d <= MAX_STRENGTH[1] else "hypertrophy"

# Weekly templates, Monday first: (strength label or None, endurance label).
# Strength label words matter: push / pull / legs / squat / full-body / upper pick
# the lifts (app/strength.py); light / moderate / maintenance make it a light day.
T = {
    "muscle": [
        (None, "Swim technique"),
        ("Push (bench heavy, hypertrophy)", "Run easy + strides"),
        ("Pull (row heavy + RDL, hypertrophy)", "Bike Z2"),
        ("Legs (squat heavy, hypertrophy)", "Swim endurance"),
        (None, "Run easy"),
        (None, "Long bike Z2"),
        (None, "Long run"),
    ],
    "build_703": [
        (None, "Swim CSS set"),
        ("Push + squat (bench heavy; squat 2-3 heavy sets)", "Run easy"),
        ("Pull (row heavy)", "Bike threshold"),
        (None, "Run tempo"),
        (None, "Swim endurance"),
        (None, "Long bike + brick run"),
        (None, "Long run"),
    ],
    "taper_703": [
        (None, "Swim race pace"),
        ("Push (light: half sets)", "Bike race-pace intervals"),
        ("Pull (light: half sets)", "Run with race-pace miles"),
        ("Legs (last heavy: 2 x 3 at ~80%)", "Swim + easy bike"),
        (None, "Rest"),
        (None, "Race-rehearsal brick"),
        (None, "Long run (shortening)"),
    ],
    "race_week": [
        (None, "Easy swim 20 min"),
        ("Upper (light primer)", "Short bike with race-pace bursts"),
        (None, "Short run with race-pace bursts"),
        (None, "Rest / travel"),
        (None, "Shakeout swim/bike"),
        (None, "Rest, bike check-in"),
        (None, "Rest"),
    ],
    "recovery": [
        (None, "Rest"),
        (None, "Swim easy"),
        ("Full-body (light restart)", "Bike easy"),
        (None, "Run easy"),
        ("Push + pull (moderate)", "Swim easy"),
        (None, "Bike Z2"),
        (None, "Run easy"),
    ],
    "build_im": [
        (None, "Swim CSS set"),
        ("Push + squat (heavy top sets, fewer sets)", "Run easy"),
        (None, "Bike threshold"),
        ("Pull (row heavy) + hinge 2 sets", "Run tempo"),
        (None, "Swim endurance"),
        (None, "Long bike + brick run"),
        (None, "Long run"),
    ],
    "peak_im": [
        (None, "Swim CSS set"),
        ("Full-body heavy (2 x 3-5 at 80-85%)", "Run easy"),
        (None, "Bike race-pace intervals"),
        (None, "Run with race-pace miles"),
        (None, "Swim endurance"),
        (None, "Long bike + brick run"),
        (None, "Long run"),
    ],
    "step_down": [
        (None, "Swim race pace"),
        ("Full-body (moderate: 2 x 5 at ~75%)", "Run easy"),
        (None, "Bike race-pace intervals"),
        (None, "Run with race-pace miles"),
        (None, "Swim endurance"),
        (None, "Long bike + brick run (shortening)"),
        (None, "Long run (shortening)"),
    ],
    "taper_im": [
        (None, "Swim race pace"),
        ("Full-body (last heavy: 2 x 3 at ~80%)", "Run easy"),
        (None, "Bike race-pace intervals"),
        (None, "Run with race-pace miles"),
        (None, "Swim endurance"),
        (None, "Long bike Z2 (shortening)"),
        (None, "Long run (shortening)"),
    ],
    "reverse_taper": [
        (None, "Rest"),
        (None, "Rest"),
        (None, "Swim easy"),
        (None, "Rest"),
        (None, "Bike easy"),
        (None, "Rest"),
        (None, "Run easy"),
    ],
    "base4_hills": [
        (None, "Swim technique"),
        ("Push (max strength, heavy 3-5)", "Run easy + strides"),
        ("Pull (max strength, heavy 3-5)", "Bike torque (low-cadence climbs)"),
        ("Legs (max strength, heavy 3-5)", "Swim endurance"),
        (None, "Run easy"),
        (None, "Long bike Z2 (hilly)"),
        (None, "Long run"),
    ],
    "build_703_hills": [
        (None, "Swim CSS set"),
        ("Push + squat (heavy)", "Run easy"),
        ("Pull (row heavy)", "Bike climbing intervals"),
        (None, "Run tempo"),
        (None, "Swim endurance"),
        (None, "Long bike (hilly) + brick run"),
        (None, "Long run"),
    ],
    "race_week_hv": [
        (None, "Easy swim 20 min"),
        ("Upper (light primer)", "Short bike with race-pace bursts"),
        (None, "Short run with race-pace bursts"),
        (None, "Rest / drive to State College"),
        (None, "Shakeout swim/bike"),
        (None, "Rest, bike check-in at T1"),
        (None, "Rest"),
    ],
    "transition": [
        (None, "Rest"),
        (None, "Swim easy"),
        (None, "Bike easy"),
        ("Full-body (light)", "Run easy"),
        (None, "Rest"),
        (None, "Bike Z2"),
        (None, "Run easy"),
    ],
}

# (name, kind, start, end, template, note)
_COMMON_FROM_JUN = [
    ("Build 1 (Ironman)", "build", "2027-06-07", "2027-07-18", "build_im",
     "Long ride grows toward 5 h, bricks, rollers and hills for Chattanooga. Lifting 2x/wk to keep the muscle."),
    ("Build 2 (Ironman)", "build", "2027-07-19", "2027-08-22", "build_im",
     "Race-pace work in the heat, rehearsal rides, gut training at race carb rates. Lifting 2x/wk maintenance."),
    ("Race-specific block (Ironman)", "peak", "2027-08-23", "2027-09-05", "peak_im",
     "Highest load before the taper (Friel calls this Build 2: race-specific, no recovery week). One heavy full-body session a week. Calories at maintenance, full fueling."),
    ("Ironman step-down", "peak", "2027-09-06", "2027-09-12", "step_down",
     "Taper week 1 (Friel peak week 1): a race-like long ride (~4 h) with a brick, race-pace work every 3-4 days, otherwise easy. About 13 h."),
    ("Ironman taper", "peak", "2027-09-13", "2027-09-19", "taper_im",
     "Taper week 2 (Friel peak week 2): long ride ~2.5 h with race-pace blocks, long run under 75 min, otherwise easy. About 10 h. Last heavy lifting early in the week."),
    ("Ironman race week", "race", "2027-09-20", "2027-09-26", "race_week",
     "IRONMAN Chattanooga (A race), Sun Sep 26. Drive down Wed or Thu. Carb-load the last 36-48 h."),
    ("Reverse taper", "transition", "2027-09-27", "2027-10-10", "reverse_taper",
     "Two weeks after Chattanooga: rest first, then short easy sessions only as you feel ready. No intensity, "
     "no long sessions. Fill in the race debrief."),
    ("Transition", "transition", "2027-10-11", "2027-10-24", "transition",
     "Easy, unstructured training. Then the off-season strength block (bench 225 / squat 315) with a calorie "
     "surplus."),
]

_PA = [
    ("Base 3", "base", "2026-12-14", "2027-01-31", "muscle",
     "Muscle block 1: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic volume; tests Dec 16/18/19."),
    ("Base 4 (hills)", "base", "2027-02-01", "2027-03-28", "base4_hills",
     "Max-strength block (heavy 3-5 reps, to Apr 11). Hills and low-cadence torque start; long rides hilly. "
     "Cotopaxi (March, ~8 days) sits here: altitude mode, then 5 easy days. Surplus to Feb 28, then maintenance."),
    ("Build 1 (70.3)", "build", "2027-03-29", "2027-04-18", "build_703_hills",
     "Climbing intervals (ROUVY Happy Valley course), hilly bricks, run tempo. Lifting 2x/wk: max strength to "
     "Apr 11, then maintenance."),
    ("Build 2 (70.3)", "build", "2027-04-19", "2027-05-02", "build_703_hills",
     "Race-specific: Centre Hall climb repeats, hilly bricks. First wetsuit lake swim (~Apr 30). Calories at "
     "maintenance."),
    ("70.3 race prep", "peak", "2027-05-03", "2027-05-09", "build_703_hills",
     "Last week of Build 2, kept hard on purpose (not a recovery week): Centre Hall repeats, the race-simulation "
     "brick Sat May 8, second wetsuit lake swim."),
    ("70.3 taper", "peak", "2027-05-10", "2027-05-16", "taper_703",
     "B-race taper: half lifting volume, last heavy legs Thu May 13. Sauna or hot bath 3-4x this week and next."),
    ("70.3 race week", "race", "2027-05-17", "2027-05-23", "race_week_hv",
     "IRONMAN 70.3 Pennsylvania Happy Valley (B race), Sun May 23. Drive to State College Thursday; Saturday "
     "bike check-in at T1 and run bag at T2; shuttles T2 -> T1 4-6 AM race morning."),
    ("Recovery after the 70.3", "transition", "2027-05-24", "2027-05-30", "recovery",
     "Easy week (in State College to Tue May 25). Race debrief and race-file analysis."),
    ("Ironman base", "base", "2027-05-31", "2027-06-20", "muscle",
     "Short muscle/strength block (3x/wk) and aerobic base for Chattanooga, built from the Happy Valley result."),
    ("Build 1 (Ironman)", "build", "2027-06-21", "2027-08-01", "build_im",
     "Long ride grows toward 5 h, bricks, rollers and hills for Chattanooga; long Ironman sessions start ~15 weeks "
     "out. Lifting 2x/wk to keep the muscle."),
    ("Build 2 (Ironman)", "build", "2027-08-02", "2027-08-22", "build_im",
     "Race-pace work in the heat, rehearsal rides, gut training at race carb rates. Lifting 2x/wk maintenance."),
] + _COMMON_FROM_JUN[2:]

_SEASONS = {
    "pa": _PA,
    "pr": [
        ("Base 3", "base", "2026-12-14", "2027-01-24", "muscle",
         "Muscle block 1: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic volume; long run to ~10 mi, "
         "long ride to 2.5 h."),
        ("Build 1 (70.3)", "build", "2027-01-25", "2027-02-28", "build_703",
         "Bike threshold, run tempo, bricks. Lifting 2x/wk maintenance. Calories at maintenance until the 70.3."),
        ("70.3 taper", "peak", "2027-03-01", "2027-03-07", "taper_703",
         "Half lifting volume; last heavy legs Thu Mar 4. Race rehearsal brick Saturday."),
        ("70.3 race week", "race", "2027-03-08", "2027-03-14", "race_week",
         "IRONMAN 70.3 Puerto Rico (B race), Sun Mar 14. Upper-body primer Tuesday only."),
        ("Recovery after the 70.3", "transition", "2027-03-15", "2027-03-21", "recovery",
         "Easy volume; lifting restarts light."),
        ("Rebuild base", "base", "2027-03-22", "2027-06-06", "muscle",
         "Muscle block 2: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic base for the Ironman; "
         "Cotopaxi fits here if it is late March."),
    ] + _COMMON_FROM_JUN,
    "texas": [
        ("Base 3", "base", "2026-12-14", "2027-02-07", "muscle",
         "Muscle block 1: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic volume; long run to ~10 mi, "
         "long ride to 2.5 h."),
        ("Build 1 (70.3)", "build", "2027-02-08", "2027-03-21", "build_703",
         "Bike threshold, run tempo, bricks. Lifting 2x/wk maintenance. Calories at maintenance until the 70.3."),
        ("70.3 taper", "peak", "2027-03-22", "2027-03-28", "taper_703",
         "Half lifting volume; last heavy legs Thu Mar 25. Race rehearsal brick Saturday."),
        ("70.3 race week", "race", "2027-03-29", "2027-04-04", "race_week",
         "IRONMAN 70.3 Texas (B race), Sun Apr 4. Upper-body primer Tuesday only."),
        ("Recovery after the 70.3", "transition", "2027-04-05", "2027-04-11", "recovery",
         "Easy volume; lifting restarts light."),
        ("Rebuild base", "base", "2027-04-12", "2027-06-06", "muscle",
         "Muscle block 2: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic base for the Ironman."),
    ] + _COMMON_FROM_JUN,
}

# Calories by period (Patrick, Nov 29 2026). kcal is added on top of maintenance:
# +350 on lifting days, +150 on other days in a surplus block; 0 = maintenance.
_SURPLUS = {"lift": 350, "other": 150}


def phases(version: str = CURRENT) -> list[dict]:
    if version not in VERSIONS:
        raise ValueError(f"unknown season version {version!r} (use one of {VERSIONS})")
    return [{"name": n, "kind": k, "start": D(s), "end": D(e), "template": t, "note": note}
            for n, k, s, e, t, note in _SEASONS[version]]


def calorie_blocks(version: str = CURRENT) -> list[dict]:
    """Surplus blocks for the muscle goal. "pa" (Option A, Dec 2 2026): surplus Dec 14 -
    Feb 28, then maintenance through Cotopaxi and both races, then the off-season.
    The archived versions had a second block after their spring 70.3."""
    if version == "pa":
        return [{"name": "muscle block 1", "from": "2026-12-14", "to": "2027-02-28",
                 "kcal_lift": _SURPLUS["lift"], "kcal_other": _SURPLUS["other"]},
                {"name": "off-season surplus", "from": "2027-10-01", "to": "2028-01-31", "kcal_lift": 400,
                 "kcal_other": 300}]
    ph = {p["name"]: p for p in phases(version)}
    return [
        {"name": "muscle block 1", "from": "2026-12-14", "to": str(ph["Build 1 (70.3)"]["start"] - timedelta(days=1)),
         "kcal_lift": _SURPLUS["lift"], "kcal_other": _SURPLUS["other"]},
        {"name": "muscle block 2", "from": str(ph["Rebuild base"]["start"]), "to": str(ph["Rebuild base"]["end"]),
         "kcal_lift": _SURPLUS["lift"], "kcal_other": _SURPLUS["other"]},
        {"name": "off-season surplus", "from": "2027-10-01", "to": "2028-01-31", "kcal_lift": 400, "kcal_other": 300},
    ]


def _q(s: str | None) -> str:
    return "null" if s is None else "'" + s.replace("'", "''") + "'"


def sql(version: str = CURRENT, from_date: date = date(2026, 12, 14)) -> str:
    """The SQL that rewrites the season from ``from_date`` on."""
    ps = [p for p in phases(version) if p["end"] >= from_date]
    f = from_date.isoformat()
    out = [f"-- Season rewrite from {f}: version '{version}' (generated by app/planning/season.py).",
           "-- The period running on that day ends the day before; later periods are replaced.",
           f"update planned_workouts set phase_id = null where phase_id in (select id from phases where start_date >= '{f}');",
           f"delete from phase_days where phase_id in (select id from phases where start_date >= '{f}');",
           f"delete from phases where start_date >= '{f}';",
           f"update phases set end_date = date '{f}' - 1 where start_date < '{f}' and end_date >= '{f}';",
           "", "insert into phases (name, kind, start_date, end_date, note) values"]
    rows = [f"  ({_q(p['name'])}, '{p['kind']}', '{max(p['start'], from_date)}', '{p['end']}', {_q(p['note'])})"
            for p in ps]
    out.append(",\n".join(rows) + ";")
    out += ["", "insert into phase_days (phase_id, day_of_week, strength_label, endurance_label)",
            "select p.id, t.dow, t.strength, t.endurance from phases p join (values"]
    vals = []
    for p in ps:
        for dow, (st, en) in enumerate(T[p["template"]]):
            vals.append(f"  ({_q(p['name'])}, {dow}, {_q(st)}, {_q(en)})")
    out.append(",\n".join(vals))
    out.append(f") as t(phase, dow, strength, endurance) on t.phase = p.name and p.start_date >= '{f}';")
    return "\n".join(out) + "\n"


def apply(conn, version: str, from_date: date) -> list[dict]:
    """Rewrite the season from ``from_date`` (e.g. switching the B race to Texas)."""
    conn.execute(sql(version, from_date))
    conn.commit()
    return [p for p in phases(version) if p["end"] >= from_date]


# ── Cotopaxi and the 70.3 ───────────────────────────────────────────────
# ARCHIVED rule (Nov 30 2026): with a March 70.3, the trip could collide with the race.
# With Happy Valley on May 23 it can't: the climb sits ~8 weeks before the race. Kept
# for the record; the Season page now shows cotopaxi() below.
BACK_BEFORE_RACE = timedelta(days=21)
RACE_BEFORE_LEAVING = timedelta(days=10)
B_RACE_DATE = {"pr": date(2027, 3, 14), "texas": date(2027, 4, 4)}
HAPPY_VALLEY = date(2027, 5, 23)


def cotopaxi_fit(leave: date, back: date) -> dict:
    """Which spring 70.3 still works around a Cotopaxi trip from ``leave`` to ``back``."""
    ok = {v: back <= d - BACK_BEFORE_RACE or leave >= d + RACE_BEFORE_LEAVING for v, d in B_RACE_DATE.items()}
    if ok["pr"] and ok["texas"]:
        text = "Both 70.3s work around these dates."
    elif ok["texas"]:
        text = "Texas works; Puerto Rico doesn't (too close to the altitude trip)."
    elif ok["pr"]:
        text = "Puerto Rico works; Texas doesn't (too close to the altitude trip)."
    else:
        text = "Neither 70.3 works cleanly: move the trip or skip the spring 70.3."
    return {"leave": leave, "back": back, "pr": ok["pr"], "texas": ok["texas"], "text": text}


COTOPAXI_RULE = ("Cotopaxi (March, ~8 days, dates not booked): altitude mode while there, 5 easy days after, "
                 "then the 70.3 build. It no longer collides with a race. Tell Coach the dates once booked.")


def cotopaxi_plan(leave: date, back: date) -> dict:
    """How the trip fits before Happy Valley: weeks left after the 5 easy days back."""
    resume = back + timedelta(days=6)
    weeks = (HAPPY_VALLEY - resume).days // 7
    text = (f"Back {back:%b %-d}: 5 easy days, training resumes {resume:%b %-d}, {weeks} weeks before Happy Valley. "
            "Aerobic fitness mostly carries over from ~8 days of trekking; expect 1-2 weeks before hard bike "
            "efforts feel normal. Low altitude again in race week, so no altitude effect on race day.")
    if weeks < 6:
        text += " That's under 6 weeks: the build gets shorter, tell Coach."
    return {"leave": leave, "back": back, "resume": resume, "weeks_before_70_3": weeks, "text": text}


def cotopaxi(conn) -> dict:
    """The plan note, plus the timing once the trip is on the travel list (a stop in Ecuador)."""
    r = conn.execute("""select min(start_date) as leave, max(end_date) as back from travel
                        where place ilike any (array['%cotopaxi%', '%ecuador%', '%quito%'])""").fetchone()
    out = {"rule": COTOPAXI_RULE, "verdict": None}
    if r and r["leave"]:
        out["verdict"] = cotopaxi_plan(r["leave"], r["back"])
    return out
