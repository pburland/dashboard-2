"""Every swim is a structured set (Patrick, Dec 1 2026: "no free swims, structure them every time").

The sets come from Felipe's Swim Workouts Library (app/planning/swim_library.py):
23 pool workouts with his CSS pace table. Each planned swim draws a workout by
its kind and the training period (Felipe's season menu), rotated week to week,
picking ones that fit the session's minutes:

  technique   base: E06, T02, E07, E05, E08 (technique sets plus CSS + 5 s 100s)
  endurance   base: L01, L04, L05, L02, E10; build: L01, L02, L04, L05; peak: L03, L02
  css         base: T02, T01; build: T01, T03, T04; Build 2 / peak: T04, T05
  race_pace   taper: T06; race week: T07
  short       race week: T07, E09; otherwise E09
  easy        comeback, recovery, swims added by chat or Swap: E09, E01, E03, E04, E10
Two sets stay the app's own: Friel's 1000 time trial (Patrick's test; the 1000 is
its own lap so the app reads it) and the open-water sighting session.
Paces: his T-pace stands in for CSS; until the test, effort words (RPE).
Pool: 25 yards (Patrick, Dec 1 2026). Base endurance swims are 50 min, so they draw
Felipe's long swims (L01-L05).
"""
from __future__ import annotations

from datetime import date

from app.planning import swim_library as lib

_CTX: dict = {"phases": None}


def variant(title: str, label: str = "", kind: str = "") -> str:
    """The template's label wins over the title (a taper "Swim race pace" day titled "Swim CSS set")."""
    if label:
        v = _variant_of(label, kind)
        if v != "easy" or "easy" in label.lower():
            return v
    return _variant_of(f"{title} {kind}", kind)


def _variant_of(text: str, kind: str = "") -> str:
    t = text.lower()
    if "open-water" in t or "open water" in t or kind == "open_water":
        return "open_water"
    if "test" in t or "time trial" in t:
        return "test"
    if "css" in t or "threshold" in t:
        return "css"
    if "race pace" in t or "race-pace" in t:
        return "race_pace"
    if "technique" in t:
        return "technique"
    if "endurance" in t or "long swim" in t:
        return "endurance"
    if "shakeout" in t:
        return "shakeout"
    if "20 min" in t:
        return "short"
    return "easy"


def _period(d: date | None) -> str | None:
    """build2 for Build 2 (Ironman); otherwise the phase kind on that day."""
    phases = _CTX.get("phases")
    if not phases or not d:
        return None
    for p in phases:
        if p.start_date <= d <= p.end_date:
            return "build2" if p.name.startswith("Build 2") else p.kind
    return None


def _target(zone: str, css) -> str:
    return lib.pace(zone, css)


def _line(st: dict) -> str:
    role, reps, amount, unit = st["role"], st["reps"], st["amount"], st["unit"]
    if role == "rest":
        return f"Rest {'until ready (lap)' if amount == 'lap' else f'{amount} s'}: {st['cue']}."
    name = {"warmup": "Warm-up", "cooldown": "Cool-down", "drill": "Drill", "kick": "Kick"}.get(role, "Swim")
    size = f"{amount} min" if unit == "min" else f"{amount} yd"
    amt = f"{reps} × {size}" if reps > 1 else size
    rest = f", {st['rest']} s rest" if reps > 1 and st.get("rest") else ""
    return f"{name}: {amt} · {st['target']}{rest}. {st['cue']}."


def _from_library(code: str, css) -> dict:
    w = lib.W[code]
    sets = [{"role": r, "reps": n, "amount": a, "unit": u, "zone": z, "rest": rs, "cue": c,
             "target": _target(z, css)} for r, n, a, u, z, rs, c in w["steps"]]
    head = f"{code} · {w['name']} · {w['yd']:,} yd" + (f" + {w['minutes']} min" if w.get("minutes") else "") \
        + f". {w['about']}"
    return {"code": code, "name": w["name"], "unit": "yd", "total": w["yd"], "sets": sets, "head": head,
            "minutes": round(lib.minutes(code, css)), "lines": [head] + [_line(s) for s in sets]}


def _test(css) -> dict:
    steps = [("warmup", 1, 400, "yd", "easy", 0, "Easy, mixed strokes"),
             ("swim", 4, 50, "yd", "steady", 20, "Build each 50 toward test pace"),
             ("rest", 1, "lap", "s", "any", 0, "Full rest (about 2 min); press lap when ready"),
             ("swim", 1, 1000, "yd", "tt", 0, "1000 TIME TRIAL: even, as fast as you can hold. Its own lap"),
             ("rest", 1, "lap", "s", "any", 0, "Rest; press lap when ready"),
             ("cooldown", 1, 200, "yd", "any", 0, "Easy")]
    sets = [{"role": r, "reps": n, "amount": a, "unit": u, "zone": z, "rest": rs, "cue": c,
             "target": _target(z, css)} for r, n, a, u, z, rs, c in steps]
    return {"code": "TEST", "name": "Friel 1000 time trial", "unit": "yd", "total": 1800, "sets": sets,
            "head": "Swim test · Friel 1000 time trial · 1,800 yd. T-pace = 1000 time ÷ 10; it sets every swim pace.",
            "lines": ["Swim test · Friel 1000 time trial · 1,800 yd. T-pace = 1000 time ÷ 10; it sets every swim "
                      "pace."] + [_line(s) for s in sets]}


def _open_water(mins: float, css) -> dict:
    main = max(2, int((mins - 20) // 4))
    steps = [("warmup", 1, 10, "min", "easy", 0, "Settle your breathing; a few practice sights"),
             ("swim", main, 3, "min", "steady", 0, "2 min steady sighting every 6 strokes + 1 min easy; aim straight "
                                                  "at a buoy"),
             ("swim", 1, max(5, int(mins - 15 - 3 * main)), "min", "steady", 0, "Continuous at Ironman effort, "
                                                                                 "sighting every 8-10 strokes"),
             ("cooldown", 1, 5, "min", "any", 0, "Easy")]
    sets = [{"role": r, "reps": n, "amount": a, "unit": u, "zone": z, "rest": rs, "cue": c,
             "target": _target(z, css)} for r, n, a, u, z, rs, c in steps]
    return {"code": "OW", "name": "Open-water sighting", "unit": "min", "total": round(mins), "sets": sets,
            "lines": [_line(s) for s in sets]}


def build(title: str, duration_min: float | None, css: float | None = None, label: str = "", kind: str = "",
          day: date | None = None, pool: int = 25) -> dict:
    v = variant(title, label, kind)
    mins = max(15, duration_min or 30)
    if v == "open_water":
        out = _open_water(mins, css)
    elif v == "test":                                # 400/200 CSS test (Dec 2 2026); Friel 1000 if titled so
        out = _test(css) if "1000" in title else _from_library("X01", css)
    else:
        rotation = day.toordinal() // 7 if day else 0          # the next workout in the list each week
        out = _from_library(lib.pick(v, _period(day), mins, css, rotation), css)
    return out | {"variant": v, "pool": pool}


def for_session(s: dict, css: float | None = None) -> dict | None:
    """The structured set for a planned swim (dict with title, duration_min, plan_date, structure)."""
    if s.get("sport") != "swim":
        return None
    st = s.get("structure") or {}
    d = s.get("plan_date") or s.get("date")
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return build(s.get("title") or "", s.get("duration_min"), css, st.get("swim_label", ""),
                 "open_water" if st.get("library") == "open_water" else "", d)


def current_css() -> float | None:
    from app.periodization import zones
    return ((zones.current().get("swim_css") or {}).get("result") or {}).get("css_s_per_100")


def load_context(conn) -> None:
    """Zones (T-pace) and the training periods, so each swim picks by period."""
    from app import db
    from app.periodization import zones
    zones.refresh(conn)
    _CTX["phases"] = db.load_phases(conn)


def attach(sessions: list[dict], conn=None) -> None:
    """Fill structure.steps (and structure.swim) on every planned swim, in place."""
    if conn is not None:
        load_context(conn)
    css = current_css()
    for s in sessions:
        sw = for_session(s, css)
        if sw and s.get("status") in (None, "planned", "done"):
            st = dict(s.get("structure") or {})
            extra = [x for x in (st.get("steps") or []) if x.startswith(("Where:", "Never alone", "Wear"))]
            st["swim"] = sw
            # The set's name is a heading, not step 1, so the card's numbers match the watch's steps
            # (Patrick, Dec 15 2026).
            head = sw.get("head")
            st["swim_head"] = head
            st["steps"] = (sw["lines"][1:] if head else sw["lines"]) + extra
            if sw.get("minutes"):
                s["duration_min"] = max(sw["minutes"], 15)       # the set's real length at his pace
            hard = any(x["zone"] in ("thr", "css", "fast", "sprint", "tt") for x in sw["sets"] if x["role"] == "swim")
            if hard and st.get("brief"):
                st["brief"] = st["brief"].replace(
                    "Keep it easy: you should be able to talk in full sentences.",
                    "The main set is steady, not easy: hold each step's pace, form first.")
            s["structure"] = st
