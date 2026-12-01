"""Felipe's Swim Workouts Library (Dec 1 2026): 23 pool workouts paced off CSS.

Each workout is a list of steps: (role, reps, amount, unit, zone, rest, cue)
  role   warmup | swim | drill | kick | cooldown | rest (a standalone rest)
  unit   "yd" (pool lengths; the same numbers work in a 25 m pool) or "min"
  zone   easy | steady | thr (threshold-minus) | css | fast | sprint | drill | any | tt
  rest   seconds after each rep, or "lap" (press lap when ready), or 0
Zones per 100 (Felipe's table): easy CSS+15-25 s, steady +8-12, threshold-minus +5,
CSS even splits, fast CSS-5-8, sprint all-out with good form. Patrick's T-pace from
Friel's 1000 time trial stands in for CSS.
"""
from __future__ import annotations

W: dict[str, dict] = {
    # ── easy and technique (AE1) ──
    "E01": {"name": "Easy Aerobic + Drills", "yd": 1100,
            "about": "Aerobic volume with a short drill block. Good first swim of the week.",
            "steps": [("warmup", 1, 200, "yd", "easy", 0, "Easy freestyle, build stroke length"),
                      ("swim", 4, 100, "yd", "easy", 20, "Bilateral breathing every 3"),
                      ("drill", 4, 50, "yd", "drill", 15, "Alternate catch-up and fingertip drag each rep"),
                      ("swim", 1, 200, "yd", "easy", 0, "Continuous, breathe every 3"),
                      ("cooldown", 1, 100, "yd", "any", 0, "Any stroke")]},
    "E02": {"name": "Easy Swim + Catch-up / Fingertip Drag", "yd": 1300,
            "about": "Two classic drills, then a continuous aerobic 400.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Alternate freestyle and backstroke, loosen shoulders"),
                      ("swim", 4, 100, "yd", "easy", 20, "High-elbow catch, breathe every 3"),
                      ("drill", 2, 50, "yd", "drill", 15, "Catch-up: touch hands before the next pull, hips high"),
                      ("drill", 2, 50, "yd", "drill", 15, "Fingertip drag: fingertips skim the water on recovery"),
                      ("swim", 1, 400, "yd", "easy", 0, "Continuous, no stopping. Count strokes per length"),
                      ("cooldown", 1, 100, "yd", "any", 0, "Backstroke, long and slow")]},
    "E03": {"name": "Single-Arm + Bilateral Breathing", "yd": 1000,
            "about": "Short technique session for a recovery day.",
            "steps": [("warmup", 1, 200, "yd", "easy", 0, "Long relaxed stroke, exhale fully underwater"),
                      ("drill", 4, 50, "yd", "drill", 20, "Single-arm: 25 right arm only, 25 left arm only"),
                      ("swim", 4, 75, "yd", "easy", 20, "3-stroke bilateral breathing"),
                      ("swim", 1, 200, "yd", "steady", 0, "Continuous; aim for the same stroke count every length"),
                      ("cooldown", 1, 100, "yd", "any", 0, "Backstroke or easy breaststroke")]},
    "E04": {"name": "Easy 6 × 200", "yd": 1650,
            "about": "Simple aerobic volume. Focus on body position the whole way.",
            "steps": [("warmup", 1, 250, "yd", "any", 0, "Settle breathing, no effort"),
                      ("swim", 6, 200, "yd", "easy", 20, "Relaxed, bilateral breathing, hips high"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Backstroke preferred")]},
    "E05": {"name": "Catch Focus: Fist Drill + 6 × 200", "yd": 1700,
            "about": "Fist drill teaches an early catch; the 200s carry it into full stroke.",
            "steps": [("warmup", 1, 250, "yd", "any", 0, "Free and backstroke mix, breathe every 3"),
                      ("drill", 4, 25, "yd", "drill", 15, "Fist drill: forearm points to the floor early, pull back "
                                                         "not down. Open your hands and feel the difference"),
                      ("swim", 6, 200, "yd", "easy", 20, "Carry the fist-drill catch into full stroke"),
                      ("cooldown", 1, 150, "yd", "any", 0, "Backstroke preferred")]},
    "E06": {"name": "Technique: Direction (Catch-up)", "yd": 1500,
            "about": "Swim straight: catch-up drill, then a long easy swim holding the line.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Mixed strokes, bilateral breathing"),
                      ("drill", 4, 25, "yd", "drill", 15, "Catch-up drill. Pick a tile at the far wall and swim "
                                                         "straight to it"),
                      ("swim", 1, 1000, "yd", "easy", 0, "Continuous or broken as you like. Relaxed, long, straight"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Easy swim down")]},
    "E07": {"name": "Technique: Position (Side Kick)", "yd": 1500,
            "about": "Body position first: side kick, then a long easy swim.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Mixed strokes, loosen up"),
                      ("drill", 4, 25, "yd", "drill", 15, "Side kick: one arm extended, hips to the surface"),
                      ("swim", 1, 1000, "yd", "easy", 0, "Continuous or broken. Smooth, relaxed, long strokes"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Easy swim down")]},
    "E08": {"name": "Catch Builder", "yd": 1550,
            "about": "Fist drill, a continuous 800, then short smooth 50s on the catch.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Free and backstroke mix"),
                      ("drill", 4, 25, "yd", "drill", 15, "Fist drill: fingertips to the floor early, pull back not down"),
                      ("swim", 1, 800, "yd", "easy", 0, "Continuous; same stroke count each length"),
                      ("rest", 1, 30, "s", "any", 0, "Quick reset"),
                      ("swim", 6, 50, "yd", "easy", 15, "Smooth; focus on the catch from the drill"),
                      ("cooldown", 1, 150, "yd", "any", 0, "Back and free mix")]},
    "E09": {"name": "Recovery Opener", "yd": 700,
            "about": "Twenty minutes to loosen up in a recovery or taper week. No threshold.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Long exhale underwater"),
                      ("swim", 4, 100, "yd", "easy", 20, "Long strokes, rotate fully"),
                      ("cooldown", 1, 100, "yd", "any", 0, "Any stroke")]},
    "E10": {"name": "Aerobic 200s + 100s", "yd": 1800,
            "about": "Steady aerobic session; works well before a ride.",
            "steps": [("warmup", 1, 400, "yd", "any", 0, "Keep everything aerobic"),
                      ("swim", 4, 200, "yd", "easy", 20, "Long exhale, full rotation"),
                      ("swim", 4, 100, "yd", "easy", 15, "Technique check: pull through to the hip, head neutral"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Any stroke")]},
    # ── threshold and CSS (ME1, SS1, AnE1) ──
    "T01": {"name": "8 × 100 @ CSS", "yd": 1300,
            "about": "The core CSS set. Same split every rep; stop the set if you fade more than 6 s.",
            "steps": [("warmup", 1, 300, "yd", "easy", 0, "Build the last 100"),
                      ("swim", 8, 100, "yd", "css", 20, "Hold the same split every rep. Short rest: this is "
                                                        "threshold, not intervals"),
                      ("cooldown", 1, 200, "yd", "easy", 0, "Easy")]},
    "T02": {"name": "Drills + 8 × 100 @ CSS + 5", "yd": 1500,
            "about": "Threshold-adjacent: a little easier than CSS, so form holds to the end.",
            "steps": [("warmup", 1, 300, "yd", "easy", 0, "Build feel for the water"),
                      ("warmup", 1, 200, "yd", "drill", 0, "Drill: fingertip drag / catch-up, high elbow, relaxed"),
                      ("swim", 8, 100, "yd", "thr", 20, "Steady, controlled"),
                      ("cooldown", 1, 200, "yd", "easy", 0, "Loose and smooth")]},
    "T03": {"name": "Threshold Mix: 100s, Fast 50s, 150s", "yd": 1500,
            "about": "Three blocks: CSS 100s on short rest, fast 50s, then CSS 150s under fatigue.",
            "steps": [("warmup", 1, 300, "yd", "easy", 0, "Build stroke length, bilateral breathing"),
                      ("swim", 4, 100, "yd", "css", 15, "Exactly CSS, not faster. Count strokes"),
                      ("swim", 1, 2, "min", "any", 0, "2 min easy swim or standing rest"),
                      ("swim", 4, 50, "yd", "fast", 30, "Fast but controlled. Full rest: quality over quantity"),
                      ("swim", 1, 2, "min", "any", 0, "2 min easy"),
                      ("swim", 3, 150, "yd", "css", 20, "Hold form as fatigue builds"),
                      ("cooldown", 1, 150, "yd", "any", 0, "Backstroke or breaststroke")]},
    "T04": {"name": "4 × 200 @ CSS + 6 × 50 Fast", "yd": 1700,
            "about": "Friel ME1 + SS1: threshold 200s, then speed 50s.",
            "steps": [("warmup", 1, 400, "yd", "easy", 0, "Very easy to comfortable"),
                      ("rest", 1, 30, "s", "any", 0, "Shake out arms"),
                      ("swim", 4, 200, "yd", "css", 30, "Controlled threshold. Note each split"),
                      ("rest", 1, 60, "s", "any", 0, "Transition to the fast set"),
                      ("swim", 6, 50, "yd", "fast", 25, "Fast turnover, form intact"),
                      ("cooldown", 1, 200, "yd", "any", 0, "No pace; let breathing recover")]},
    "T05": {"name": "5 × 200 @ CSS + 8 × 50 Sprint", "yd": 2200,
            "about": "Friel ME1 + AnE1: the hardest set in the library.",
            "steps": [("warmup", 1, 400, "yd", "easy", 0, "Mix strokes; catch focus"),
                      ("drill", 4, 50, "yd", "drill", 15, "25 fist drill, 25 open hand: feel the pressure difference"),
                      ("swim", 5, 200, "yd", "css", 30, "Controlled, even splits"),
                      ("swim", 8, 50, "yd", "sprint", 20, "Controlled fast, not thrashing"),
                      ("cooldown", 1, 200, "yd", "easy", 0, "Easy flush; compare stroke count to the drill")]},
    "T06": {"name": "Taper Threshold + 25 Sprints", "yd": 1850,
            "about": "Last quality swim before a race: CSS 200s, then short all-out 25s.",
            "steps": [("warmup", 1, 400, "yd", "any", 0, "Relax shoulders"),
                      ("drill", 2, 100, "yd", "drill", 15, "Drill / free: fingertips enter first, elbow high"),
                      ("swim", 4, 200, "yd", "css", 30, "First 50 deliberately slow, then settle to CSS"),
                      ("swim", 1, 100, "yd", "any", 0, "Easy active recovery"),
                      ("swim", 6, 25, "yd", "sprint", 30, "All-out; explode off the wall"),
                      ("cooldown", 1, 200, "yd", "easy", 0, "Long strokes, slow breathing")]},
    "T07": {"name": "Race-Pace Touches", "yd": 1200,
            "about": "Short sharpener for race week: race feel, a few fast starts, finish fresh.",
            "steps": [("warmup", 1, 300, "yd", "easy", 0, "Continuous, bilateral, find the catch"),
                      ("swim", 4, 100, "yd", "css", 20, "Race-pace feel: moderate-hard, controlled"),
                      ("swim", 4, 50, "yd", "fast", 15, "Race-start surge, then settle"),
                      ("cooldown", 1, 300, "yd", "easy", 0, "Very smooth, finish fresh")]},
    # ── long aerobic (AE1) ──
    "L01": {"name": "Long Aerobic 5 × 300", "yd": 2200,
            "about": "Aerobic endurance with a kick set. Two-beat kick, breathe every 3.",
            "steps": [("warmup", 1, 400, "yd", "any", 0, "Easy build, long strokes"),
                      ("kick", 1, 100, "yd", "easy", 0, "Kick: easy two-beat rhythm, drive from the hip (kickboard)"),
                      ("swim", 5, 300, "yd", "steady", 20, "Breathe every 3, two-beat kick"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Flush the arms")]},
    "L02": {"name": "Long Swim 6 × 300", "yd": 2600,
            "about": "Longest set of repeats. Works after a long ride, too.",
            "steps": [("warmup", 1, 400, "yd", "easy", 0, "Very easy; count strokes per length"),
                      ("drill", 4, 25, "yd", "drill", 15, "Catch-up: touch hands at full extension, stay on a line"),
                      ("swim", 6, 300, "yd", "easy", 25, "Try to take one stroke fewer per length"),
                      ("cooldown", 1, 300, "yd", "any", 0, "Backstroke preferred")]},
    "L03": {"name": "Continuous 50 Minutes", "yd": 300, "minutes": 50,
            "about": "Open-water simulation: no walls to rest on, no intervals.",
            "steps": [("warmup", 1, 200, "yd", "any", 0, "Get the feel, loosen shoulders"),
                      ("swim", 1, 50, "min", "easy", 0, "50 min nonstop freestyle. Steady breathing rhythm; sight "
                                                       "every 6-8 strokes"),
                      ("cooldown", 1, 100, "yd", "any", 0, "Easy backstroke")]},
    "L04": {"name": "Long Swim with Length Drills", "yd": 2200,
            "about": "A continuous 1,500 framed by stroke-length drills.",
            "steps": [("warmup", 1, 300, "yd", "easy", 0, "Breathe every 3"),
                      ("drill", 4, 25, "yd", "drill", 15, "Fingertip drag, high-elbow recovery, one stroke fewer"),
                      ("swim", 1, 1500, "yd", "easy", 0, "Continuous; same stroke count every length"),
                      ("drill", 4, 25, "yd", "drill", 15, "Long glide, fingertip entry"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Easy")]},
    "L05": {"name": "1,000 + 8 × 100 Aerobic", "yd": 2300,
            "about": "A continuous 1,000, then smooth 100s holding distance per stroke.",
            "steps": [("warmup", 1, 300, "yd", "any", 0, "Free and back mix"),
                      ("swim", 1, 1000, "yd", "easy", 0, "Continuous; count strokes each length"),
                      ("rest", 1, 30, "s", "any", 0, "Quick reset"),
                      ("swim", 8, 100, "yd", "easy", 20, "Smooth; early catch, consistent stroke count"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Mix strokes")]},
    # ── CSS test ──
    "X01": {"name": "CSS Test (400 / 200)", "yd": 1700,
            "about": "Sets every pace. CSS per 100 = (400 time − 200 time) ÷ 2. Re-test every 6-8 weeks.",
            "steps": [("warmup", 1, 300, "yd", "any", 0, "Free and drill, build the last 50"),
                      ("swim", 4, 50, "yd", "steady", 20, "Build to moderate; work the catch"),
                      ("rest", 1, "lap", "s", "any", 0, "Full rest (about 2 min); press lap when ready"),
                      ("swim", 1, 400, "yd", "tt", 0, "400 time trial: even pace. Record the time"),
                      ("rest", 1, "lap", "s", "any", 0, "5 min full rest; press lap when ready"),
                      ("swim", 1, 200, "yd", "tt", 0, "200 time trial: even pace. Record the time"),
                      ("rest", 1, "lap", "s", "any", 0, "Rest; CSS = (T400 − T200) ÷ 2"),
                      ("swim", 4, 100, "yd", "css", 20, "At your new CSS: hard but sustainable"),
                      ("cooldown", 1, 200, "yd", "any", 0, "Easy, mix strokes")]},
}

# Pace per 100 relative to CSS: (low, high) seconds; None = no pace.
ZONE_OFFSET = {"easy": (15, 25), "steady": (8, 12), "thr": (5, 5), "css": (0, 0), "fast": (-8, -5)}
ZONE_WORD = {"easy": "Easy", "steady": "Steady aerobic", "thr": "Threshold-minus", "css": "CSS, even splits",
             "fast": "Fast", "sprint": "Sprint, all-out with good form", "drill": "Drill, technique only",
             "any": "Easy, any stroke", "tt": "Time trial, maximal and even"}
ZONE_RPE = {"easy": "RPE 3", "steady": "RPE 4-5", "thr": "RPE 6", "css": "RPE 7", "fast": "RPE 8"}
# Seconds per 100 vs CSS, for time estimates only.
EST = {"easy": 20, "steady": 10, "thr": 5, "css": 0, "fast": -6, "sprint": -10, "drill": 30, "any": 25, "tt": 0}

# Season menu (Felipe): which workouts each session draws on, by period.
SLOTS = {
    ("technique", "base"): ["E06", "T02", "E07", "E05", "T02", "E08"],
    ("technique", None): ["E02", "E03", "E01"],
    ("endurance", "base"): ["L01", "L04", "L05", "L02"],
    ("endurance", "build"): ["L01", "L02", "L04", "L05"],
    ("endurance", "peak"): ["L03", "L02"],
    ("endurance", None): ["E04", "E10", "E01"],
    ("css", "base"): ["T02", "T01"],
    ("css", "build"): ["T01", "T03", "T04"],
    ("css", "build2"): ["T04", "T05", "T03"],
    ("css", "peak"): ["T04", "T05"],
    ("css", None): ["T01", "T02"],
    ("race_pace", None): ["T06"],
    ("race_pace", "race"): ["T07"],
    ("short", "race"): ["T07", "E09"],
    ("short", None): ["E09"],
    ("shakeout", None): ["E09"],
    ("easy", "build"): ["E01", "E09", "E03"],
    ("easy", "base"): ["E01", "E09", "E03"],
    ("easy", None): ["E09", "E01", "E03", "E04", "E10"],
}


def pace(zone: str, css: float | None) -> str:
    word = ZONE_WORD[zone]
    if zone not in ZONE_OFFSET:
        return word
    if not css:
        return f"{word} ({ZONE_RPE[zone]})"
    lo, hi = (css + o for o in ZONE_OFFSET[zone])

    def f(s):
        return f"{int(s // 60)}:{int(round(s % 60)):02d}"
    return f"{word} {f(lo)}/100" if lo == hi else f"{word} {f(lo)}-{f(hi)}/100"


def minutes(code: str, css: float | None) -> float:
    """A rough time estimate (no test: CSS taken as 1:55/100)."""
    c = css or 115
    total = 0.0
    for role, reps, amount, unit, zone, rest, _ in W[code]["steps"]:
        if role == "rest":
            total += 120 if amount == "lap" else amount
        elif unit == "min":
            total += amount * 60
        else:
            total += reps * (amount / 100 * (c + EST[zone]) + (rest if isinstance(rest, int) else 60))
    return total / 60


# When none of a slot's workouts fits the minutes, these stand in before the closest misfit.
BACKUP = {"endurance": ["E10", "E04", "E05"]}


def pick(slot: str, period: str | None, duration_min: float, css: float | None, rotation: int) -> str:
    """The workout for a session: from the period's list, those that fit the minutes
    (±30%), rotated week by week; then the slot's backups that fit; else the closest."""
    codes = SLOTS.get((slot, period)) or SLOTS.get((slot, None)) or SLOTS[("easy", None)]
    for pool in (codes, BACKUP.get(slot, [])):
        fits = [c for c in pool if 0.7 * duration_min <= minutes(c, css) <= 1.3 * duration_min]
        if fits:
            return fits[rotation % len(fits)]
    return min(codes, key=lambda c: abs(minutes(c, css) - duration_min))
