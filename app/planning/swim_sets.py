"""Every swim is a structured set (Patrick, Dec 1 2026: "no free swims, structure them every time").

Each planned swim gets warm-up, drills or pre-set, a main set and cool-down, in
yards (25-yard pool unless the preference says otherwise), sized to the session's
minutes. Paces come from his T-pace (Friel 1000 test) when it is in; until then,
effort words (RPE). The variant follows the session:

  technique   drills (catch-up, fingertip drag, 6-kick switch, single-arm), kick, steady 100s
  endurance   build 50s, then long steady repeats (300s), alternating swim / pull buoy
  css         build 50s, then 100s at T-pace (CSS) on short rest
  race_pace   200s at Ironman race effort, then a few fast 50s (taper weeks)
  short       race week / shakeout: a few 50s at race effort and fast 25s
  easy        recovery and comeback swims: drills and easy 200s
  open_water  by time, in open water: sighting intervals and a steady block
  test        Friel's 1000 time trial (one 1000 as its own lap, so the app reads it)
The same sets go to the session card, the calendar and the Garmin watch (as
distance steps with repeats and rest).
"""
from __future__ import annotations

from app import rules

OFFSETS = rules.value("css_zone_offsets")        # s/100 vs T-pace: Z1 +10, Z2 +5, Z3 0, Z4 -3, Z5 -6
EFFORT = {"Z1": "easy, RPE 3", "Z2": "steady, RPE 5", "Z3": "CSS effort: hard but even, RPE 7",
          "Z4": "fast, RPE 8", "Z5": "very fast, RPE 9"}
YD_PER_MIN_NO_TEST = 46                            # ~2:10 per 100 including rest, until the test


def variant(title: str, label: str = "", kind: str = "") -> str:
    t = f"{label} {title} {kind}".lower()
    if "open-water" in t or "open water" in t or kind == "open_water":
        return "open_water"
    if "test" in t or "time trial" in t:
        return "test"
    if "css" in t:
        return "css"
    if "race pace" in t or "race-pace" in t:
        return "race_pace"
    if "technique" in t:
        return "technique"
    if "endurance" in t:
        return "endurance"
    if "20 min" in t or "shakeout" in t:
        return "short"
    return "easy"


def _pace(zone: str, css: float | None) -> str:
    if not css:
        return EFFORT[zone]
    s = css + OFFSETS.get(zone, 0)
    return f"{int(s // 60)}:{int(round(s % 60)):02d}/100 ({EFFORT[zone].split(',')[0]})"


def _set(role: str, reps: int, dist: int, zone: str, rest: int, note: str, css) -> dict:
    return {"role": role, "reps": reps, "dist": dist, "zone": zone, "rest_s": rest, "note": note,
            "target": _pace(zone, css)}


def build(title: str, duration_min: float | None, css: float | None = None, label: str = "", kind: str = "",
          pool: int = 25) -> dict:
    v = variant(title, label, kind)
    mins = max(15, duration_min or 30)
    if v == "open_water":
        main = max(2, int((mins - 20) // 4))
        sets = [{"role": "warmup", "minutes": 10, "zone": "Z1", "note": "easy, settle your breathing; a few "
                 "practice sights"},
                {"role": "main", "reps": main, "minutes": 3, "zone": "Z2", "rest_s": 0,
                 "note": "2 min steady sighting every 6 strokes + 1 min easy; aim straight at a buoy"},
                {"role": "main", "reps": 1, "minutes": max(5, mins - 15 - 3 * main), "zone": "Z2",
                 "note": "continuous at Ironman effort, sighting every 8-10 strokes"},
                {"role": "cooldown", "minutes": 5, "zone": "Z1", "note": "easy"}]
        for s in sets:
            s["target"] = _pace(s["zone"], css)
        return {"variant": v, "unit": "min", "total": round(mins), "sets": sets, "lines": _lines(sets, "min")}
    ypm = (100 * 60 / (css + 12)) if css else YD_PER_MIN_NO_TEST
    total = int(round(mins * ypm / 50) * 50)
    if v == "test":
        sets = [_set("warmup", 1, 400, "Z1", 30, "easy, mixed strokes", css),
                _set("pre", 4, 50, "Z2", 20, "build each 50 to the test pace", css),
                _set("main", 1, 1000, "Z4", 0, "1000 TIME TRIAL: even, as fast as you can hold. Its own lap.", css),
                _set("cooldown", 1, 200, "Z1", 0, "easy", css)]
        return {"variant": v, "unit": "yd", "total": sum(s["reps"] * s["dist"] for s in sets), "sets": sets,
                "lines": _lines(sets, "yd")}
    shape = {
        "technique": ([("warmup", 1, 300, "Z1", 20, "easy: swim, then pull, then kick by 100"),
                       ("drill", 8, 50, "Z1", 15, "25 drill / 25 swim: catch-up, fingertip drag, 6-kick switch, "
                                                  "single-arm (2 each)"),
                       ("kick", 4, 50, "Z2", 15, "kick with a board, steady")],
                      ("main", 100, "Z2", 15, "steady; long catch, smooth breathing"),
                      ("cooldown", 1, 100, "Z1", 0, "easy")),
        "endurance": ([("warmup", 1, 300, "Z1", 20, "easy"),
                       ("pre", 4, 50, "Z2", 15, "build each 50 from easy to CSS effort")],
                      ("main", 300, "Z2", 20, "steady; odd ones swim, even ones with the pull buoy"),
                      ("cooldown", 1, 200, "Z1", 0, "easy")),
        "css": ([("warmup", 1, 300, "Z1", 20, "easy"),
                 ("pre", 4, 50, "Z2", 15, "build each 50 to CSS pace")],
                ("main", 100, "Z3", 15, "at T-pace (CSS), every one the same time"),
                ("cooldown", 1, 200, "Z1", 0, "easy")),
        "race_pace": ([("warmup", 1, 300, "Z1", 20, "easy"),
                       ("pre", 4, 50, "Z2", 15, "build")],
                      ("main", 200, "Z2", 20, "Ironman race effort: controlled, long strokes, sighting every 6th"),
                      ("fast", 4, 50, "Z4", 30, "fast, relaxed"),
                      ("cooldown", 1, 200, "Z1", 0, "easy")),
        "short": ([("warmup", 1, 200, "Z1", 20, "easy"),
                   ("pre", 4, 50, "Z2", 20, "at race effort")],
                  ("main", 100, "Z1", 15, "easy, smooth"),
                  ("fast", 4, 25, "Z4", 30, "fast, relaxed"),
                  ("cooldown", 1, 100, "Z1", 0, "easy")),
        "easy": ([("warmup", 1, 200, "Z1", 20, "easy"),
                  ("drill", 4, 50, "Z1", 15, "25 drill / 25 swim: catch-up, fingertip drag")],
                 ("main", 200, "Z2", 20, "steady and smooth"),
                 ("cooldown", 1, 100, "Z1", 0, "easy")),
    }[v]
    pre, main, *rest = shape
    tail = [r for r in rest]
    role, dist, zone, rest_s, note = main
    fixed = sum(r * d for _, r, d, *_ in pre + tail)
    if fixed + 2 * dist > total:                   # a short swim: shorter warm-up and drills, the main set stays
        pre = [(ro, r, min(d, 200), *x) if ro == "warmup" else (ro, max(2, r // 2), d, *x)
               for ro, r, d, *x in pre]
        tail = [(ro, r, min(d, 100), *x) if ro == "cooldown" else (ro, max(2, r // 2), d, *x)
                for ro, r, d, *x in tail]
        if fixed + 2 * dist > total * 1.3 and dist >= 200:
            dist //= 2                                     # 300s -> 150s, 200s -> 100s
        fixed = sum(r * d for _, r, d, *_ in pre + tail)
    reps = max(2, int(round(max(0, total - fixed) / dist)))
    if v == "css":
        reps = min(20, max(4 if total < 1400 else 6, reps))
    sets = [_set(*p, css) for p in pre] + [_set(role, reps, dist, zone, rest_s, note, css)] + \
        [_set(*t, css) for t in tail]
    return {"variant": v, "unit": "yd", "total": sum(s["reps"] * s["dist"] for s in sets), "sets": sets,
            "lines": _lines(sets, "yd"), "pool": pool}


def _lines(sets: list[dict], unit: str) -> list[str]:
    out = []
    for s in sets:
        name = {"warmup": "Warm-up", "drill": "Drills", "kick": "Kick", "pre": "Pre-set", "main": "Main",
                "fast": "Fast", "cooldown": "Cool-down"}[s["role"]]
        if unit == "min":
            amount = f"{s['reps']} × {s['minutes']} min" if s.get("reps", 1) > 1 else f"{s['minutes']} min"
        else:
            amount = f"{s['reps']} × {s['dist']}" if s["reps"] > 1 else f"{s['dist']}"
            amount += " yd"
        rest = f", {s['rest_s']} s rest" if s.get("rest_s") and s.get("reps", 1) > 1 else ""
        out.append(f"{name}: {amount} @ {s['target']}{rest}. {s['note'][0].upper()}{s['note'][1:]}.")
    return out


def for_session(s: dict, css: float | None = None) -> dict | None:
    """The structured set for a planned swim (dict with title, duration_min, structure)."""
    if s.get("sport") != "swim":
        return None
    st = s.get("structure") or {}
    return build(s.get("title") or "", s.get("duration_min"), css, st.get("swim_label", ""),
                 "open_water" if st.get("library") == "open_water" else "")


def current_css() -> float | None:
    from app.periodization import zones
    return ((zones.current().get("swim_css") or {}).get("result") or {}).get("css_s_per_100")


def attach(sessions: list[dict], conn=None) -> None:
    """Fill structure.steps (and structure.swim) on every planned swim, in place."""
    if conn is not None:
        from app.periodization import zones
        zones.refresh(conn)
    css = current_css()
    for s in sessions:
        sw = for_session(s, css)
        if sw and s.get("status") in (None, "planned", "done"):
            st = dict(s.get("structure") or {})
            extra = [x for x in (st.get("steps") or []) if x.startswith(("Where:", "Never alone", "Wear"))]
            st["swim"] = sw
            st["steps"] = sw["lines"] + extra
            s["structure"] = st
