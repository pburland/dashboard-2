"""The season as code: training periods and weekly templates from the race choice.

IRONMAN Chattanooga (Sun Sep 26 2027) is the A race. The B race (a 70.3) is still
open, so the season comes in two versions that differ only before June:

  "pr"     70.3 Puerto Rico, Sun Mar 14 2027 (the default, approved Nov 29 2026)
  "texas"  70.3 Texas, Sun Apr 4 2027

From Jun 7 both are the same: Build 1 and 2, Peak, a 3-week taper (step-down,
taper, race week) and four weeks of transition.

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
VERSIONS = ("pr", "texas")
B_RACE = {"pr": "IRONMAN 70.3 Puerto Rico", "texas": "IRONMAN 70.3 Texas"}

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
    ("Peak (Ironman)", "peak", "2027-08-23", "2027-09-05", "peak_im",
     "Highest load. One heavy full-body session a week. Calories at maintenance, full fueling."),
    ("Ironman step-down", "peak", "2027-09-06", "2027-09-12", "step_down",
     "Taper week 1 of 3: volume down ~20%, intensity kept."),
    ("Ironman taper", "peak", "2027-09-13", "2027-09-19", "taper_im",
     "Taper week 2 of 3: volume down ~40%. Last heavy lifting early in the week."),
    ("Ironman race week", "race", "2027-09-20", "2027-09-26", "race_week",
     "IRONMAN Chattanooga (A race), Sun Sep 26. Drive down Wed or Thu. Carb-load the last 36-48 h."),
    ("Reverse taper", "transition", "2027-09-27", "2027-10-10", "reverse_taper",
     "Two weeks after Chattanooga: rest first, then short easy sessions only as you feel ready. No intensity, "
     "no long sessions. Fill in the race debrief."),
    ("Transition", "transition", "2027-10-11", "2027-10-24", "transition",
     "Easy, unstructured training. Then the off-season strength block (bench 225 / squat 315) with a calorie "
     "surplus."),
]

_SEASONS = {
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


def phases(version: str = "pr") -> list[dict]:
    if version not in VERSIONS:
        raise ValueError(f"unknown season version {version!r} (use one of {VERSIONS})")
    return [{"name": n, "kind": k, "start": D(s), "end": D(e), "template": t, "note": note}
            for n, k, s, e, t, note in _SEASONS[version]]


def calorie_blocks(version: str = "pr") -> list[dict]:
    """Surplus blocks for the muscle goal: the two base periods, then the off-season.
    Everything between them is maintenance (build, 70.3, the Ironman run-in)."""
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


def sql(version: str = "pr", from_date: date = date(2026, 12, 14)) -> str:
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


# ── Cotopaxi vs the 70.3 (Patrick agreed Nov 30 2026) ────────────────────
# About 3 weeks between getting back from altitude and racing, and about 10 days
# between racing and flying out.
BACK_BEFORE_RACE = timedelta(days=21)
RACE_BEFORE_LEAVING = timedelta(days=10)
B_RACE_DATE = {"pr": date(2027, 3, 14), "texas": date(2027, 4, 4)}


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


COTOPAXI_RULE = ("Cotopaxi vs the 70.3: back by ~Mar 10 → Texas works, Puerto Rico doesn't; leaving ~Mar 24 or "
                 "later → Puerto Rico works, Texas doesn't; mid-March → neither works cleanly. (3 weeks from "
                 "altitude to a race; 10 days from a race to flying out.)")


def cotopaxi(conn) -> dict:
    """The rule, plus a verdict once the trip is on the travel list (a stop in Ecuador)."""
    r = conn.execute("""select min(start_date) as leave, max(end_date) as back from travel
                        where place ilike any (array['%cotopaxi%', '%ecuador%', '%quito%'])""").fetchone()
    out = {"rule": COTOPAXI_RULE, "verdict": None}
    if r and r["leave"]:
        out["verdict"] = cotopaxi_fit(r["leave"], r["back"])
    return out
