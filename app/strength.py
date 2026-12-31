"""Next week's lifting weights, from logged Hevy sets (weight, reps, RPE).

Rules from the strength report "Strength plan while cutting" (Oct 2026). They
are coaching defaults, not tested formulas; tune them after a training cycle.

  e1RM per set   reps-to-failure RTF = reps + (10 - RPE) + bias (+0.5, or +1.0
                 at RPE < 8 or reps > 8); mean of Epley and Brzycki. Only sets
                 of <= 10 reps at RPE >= 7 count. No RPE logged: RPE 8 assumed.
  trend          weekly best e1RM, smoothed T = 0.3 x week + 0.7 x T (0.15 when
                 the week jumps > 5%).
  top set        load = T / (1 + (reps + 10 - target RPE) / 30), then nudged by
                 last week's RPE gap (logged - target): <= -1.5 +4%, -1..-0.5
                 +2%, 0 +1-2%, +0.5 same, >= +1 -2% per point; missed reps
                 -7.5%. Never more than +5 lb a week while cutting.
  back-offs      90% of the top set.
  accessories    double progression: every set at the top of the rep range at
                 RPE <= 8 -> +5 lb and back to the bottom; a set below the range
                 (or RPE >= 9.5) -> -7.5%; otherwise same load, one more rep.
  re-entry       three weeks or more without the lift: 75 / 85 / 92.5 / 97.5% of
                 the last working load over the first four weeks back.
  deload         flags: e1RM trend flat or falling for 3 weeks; top-set reps
                 missed twice in 3 weeks; the endurance plan's recovery week.
                 Two flags (or a recovery week): 75% of the sets, top set RPE <= 8
                 (Dec 22 2026; was half the sets at RPE 7).
  intensity      Dec 22 2026 (Patrick): top sets RPE 9, accessories to RPE 9 with
                 the +5 lb step at RPE <= 9, a top set 1+ RPE easier than planned
                 -> at least +5 lb; build periods keep the full sets to May 2 2027.
Weights are pounds; dumbbells are per dumbbell (as logged in Hevy).
"""
from __future__ import annotations

import contextlib
import contextvars

from dataclasses import dataclass, field
from datetime import date, timedelta
from app import rules

ALPHA, ALPHA_NOISY, NOISE = 0.3, 0.15, 0.05
BACKOFF = rules.value("strength_backoff")
CUT_CAP_LB = rules.value("strength_cut_cap_lb")
REENTRY = rules.value("strength_reentry")
GAP_DAYS = rules.value("strength_gap_days")
# Bench e1RM checkpoints (strength report, Oct 2026): date -> smoothed trend to reach.
# Fallback only; the checkpoints of record live in goals.target (seed 020).
BENCH_CHECKPOINTS = [(date(2027, 1, 24), 160), (date(2027, 3, 1), 165), (date(2027, 6, 6), 180),
                     (date(2027, 9, 26), 185)]


@dataclass(frozen=True)
class Lift:
    exercise: str                  # Hevy exercise title
    role: str                      # "top" (top set + back-offs), "volume" (sets from the trend) or "acc"
    sets: int
    reps: int | tuple[int, int]    # top: target reps; acc: (low, high)
    rpe: float = 8.0               # target RPE for the top set / ceiling for accessories
    backoffs: int = 0
    bodyweight: bool = False
    backoff_reps: int | None = None   # hypertrophy: back-offs for more reps at a lighter load
    optional: bool = False            # a finisher he may add when he has more in the tank


def _backoff(lift: "Lift", reps: int, load: float | None):
    """(sets, reps, load) for the back-off sets. Same reps: 90% of the top set. More reps
    (hypertrophy, e.g. top 5 then 8s): the load the e1RM table gives for those reps at
    half an RPE easier than the top set."""
    if not load or not lift.backoffs:
        return None
    if not lift.backoff_reps or lift.backoff_reps == reps:
        return (lift.backoffs, reps, round_to(load * BACKOFF))
    r = lift.backoff_reps
    return (lift.backoffs, r, round_to(load * pct(r, lift.rpe - 0.5) / pct(reps, lift.rpe)))


# Push / Pull / Legs with crossover sets (bench twice a week), adapted from Felipe's.
# Hypertrophy from Dec 14 2026 (Patrick, Nov 29: "get big, muscular, vascular, then
# lean out"): one heavy top set on bench, row and squat, back-offs and accessories
# at 8-12 reps. Hard sets a week at the Base dose (3 sessions): chest ~13, back ~12,
# quads ~10, biceps ~6 direct, triceps ~6 direct (plus the presses and rows).
# Build and peak periods keep the loads and cut the sets (PHASE_SETS).
# Dec 22 2026 (Patrick: "push the intensity" until May): top sets at RPE 9, accessories
# taken to RPE 9 (one rep left), four bench back-offs, and an optional chest finisher on the
# Pull and Legs days for the extra chest volume.
TOP_RPE = 9.0
ACC_RPE = 9.0
CHEST_FINISHER = (
    Lift("Cable Fly Crossovers", "acc", 3, (12, 15), ACC_RPE, optional=True),
    Lift("Chest Dip", "acc", 2, (8, 15), ACC_RPE, bodyweight=True, optional=True),
)
BODYWEIGHT = ("Chin Up", "Pull Up", "Chest Dip", "Push Up")
ROUTINE: dict[str, list[Lift]] = {
    "Push (Tue)": [
        Lift("Bench Press (Barbell)", "top", 1, 5, TOP_RPE, backoffs=4, backoff_reps=8),
        Lift("Incline Bench Press (Dumbbell)", "acc", 3, (8, 12)),
        Lift("Overhead Press (Barbell)", "acc", 2, (8, 10)),
        Lift("Chest Fly (Dumbbell)", "acc", 2, (10, 15)),
        Lift("Triceps Pushdown", "acc", 3, (10, 15)),
        Lift("Lateral Raise (Dumbbell)", "acc", 3, (12, 20)),
    ],
    "Pull (Wed)": [
        Lift("Bent Over Row (Barbell)", "top", 1, 6, TOP_RPE, backoffs=2, backoff_reps=10),
        Lift("Pull Up", "acc", 3, (6, 10), bodyweight=True),
        Lift("Lat Pulldown (Cable)", "acc", 3, (8, 12)),
        Lift("Romanian Deadlift (Barbell)", "acc", 2, (8, 10)),
        Lift("Face Pull", "acc", 3, (12, 20)),
        Lift("Bicep Curl (Dumbbell)", "acc", 3, (8, 12)),
        Lift("Hammer Curl (Dumbbell)", "acc", 3, (10, 15)),
        *CHEST_FINISHER,
        # Neck once a week (Patrick, Nov 30 2026): bodyweight until 3 pain-free weeks at 20 reps,
        # then the weighted version in 2.5 lb steps. Never to failure; not in taper or race weeks.
        Lift("Lying Neck Curls", "neck", 2, (15, 20), 7.0, bodyweight=True),
        Lift("Lying Neck Extension", "neck", 2, (15, 20), 7.0, bodyweight=True),
    ],
    "Legs (Thu)": [
        Lift("Squat (Barbell)", "top", 1, 5, TOP_RPE, backoffs=3, backoff_reps=8),
        Lift("Bench Press (Barbell)", "volume", 3, 8, 8.5),          # crossover: second, lighter bench
        Lift("Leg Press (Machine)", "acc", 3, (8, 12)),
        Lift("Leg Extension (Machine)", "acc", 3, (10, 15)),
        Lift("Seated Leg Curl (Machine)", "acc", 3, (10, 15)),
        Lift("Overhead Triceps Extension (Cable)", "acc", 3, (10, 15)),
        Lift("Standing Calf Raise (Machine)", "acc", 3, (10, 15)),
        *CHEST_FINISHER,
    ],
}
# Hard sets fall as triathlon hours rise; loads stay heavy (share of the Base dose).
PHASE_SETS = {"return": 0.6, "prep": 1.0, "base": 1.0, "build": 0.6, "peak": 0.35,
              "race": 0.25, "transition": 0.5}
# Patrick, Dec 22 2026: lift hard until May, then Ironman mode. Up to this date the build
# periods keep the full Base dose (3 sessions a week); the cut to 60% starts after it.
FULL_SETS_UNTIL = date(2027, 5, 2)
# A lighter week keeps 75% of the sets (was half; Patrick, Dec 22 2026).
DELOAD_SETS = 0.75
DELOAD_RPE = 8.0


def round_to(x: float, step: float = 5.0) -> float:
    return round(x / step) * step


def e1rm(load: float, reps: int, rpe: float | None) -> float | None:
    """Estimated 1RM from one set, or None if the set doesn't qualify."""
    if not load or not reps or reps > 10:
        return None
    r = 8.0 if rpe is None else float(rpe)
    if r < 7:
        return None
    bias = 0.5 if (r >= 8 and reps <= 8) else 1.0
    rtf = reps + (10 - r) + bias
    return (load * (1 + rtf / 30) + load * 36 / (37 - min(rtf, 36))) / 2


def pct(reps: int, rpe_target: float) -> float:
    return 1 / (1 + (reps + 10 - rpe_target) / 30)


JUMP_LB = 5.0       # a top set a point or more easier than planned: at least +5 lb next week


def gap_change(gap: float) -> float:
    """Load change for next week from last week's RPE gap (logged - target)."""
    if gap <= -1.5:
        return 0.04
    if gap <= -0.5:
        return 0.02
    if gap < 0.5:
        return 0.015
    if gap < 1.0:
        return 0.0
    return -0.02 * gap


@dataclass
class Rec:
    exercise: str
    sets: int
    reps: str
    load_lb: float | None
    rpe: float | None = None
    note: str = ""
    backoff: tuple[int, int, float] | None = None     # (sets, reps, load)
    bodyweight: bool = False
    role: str = ""                                    # top / volume / acc / neck
    last: str = ""                                    # last week from Hevy, e.g. "135 × 5 @ RPE 7"
    plates: str = ""                                  # barbell: the plates per side (app/plates.py)
    max_lb: float | None = None                       # a ceiling the load must not pass (the cut cap)
    optional: bool = False                            # a finisher: do it if there's more in the tank

    def line(self) -> str:
        load = ("bodyweight" if self.bodyweight else "a weight you choose") if self.load_lb is None \
            else f"{self.load_lb:g} lb"
        s = f"{'Optional: ' if self.optional else ''}**{self.exercise}**: {self.sets} × {self.reps} @ {load}"
        if self.rpe:
            s += f" (RPE {self.rpe:g})"
        if self.backoff:
            n, r, w = self.backoff
            s += f", then {n} × {r} @ {w:g} lb" if w is not None else f", then {n} × {r} a bit lighter"
        return s + (f". {self.note}" if self.note else "")


@dataclass
class Plan:
    week_start: date
    phase_kind: str
    days: dict[str, list[Rec]] = field(default_factory=dict)
    deload: bool = False
    flags: list[str] = field(default_factory=list)
    trends: dict[str, float] = field(default_factory=dict)
    best_last_week: set = field(default_factory=set)  # top lifts whose best-ever e1RM came last week
    mode: str = "hypertrophy"                          # or "max" (max-strength block, Feb 1 - Apr 11 2027)

    def as_dict(self) -> dict:
        return {"week_start": self.week_start.isoformat(), "phase_kind": self.phase_kind, "deload": self.deload,
                "flags": self.flags, "trends": {k: round(v, 1) for k, v in self.trends.items()},
                "best_last_week": sorted(self.best_last_week),
                "days": {d: [r.__dict__ | {"line": r.line()} for r in rs] for d, rs in self.days.items()}}

    def markdown(self) -> str:
        out = ["**Next week's weights** (enter them in Hevy; log an RPE for every working set)"]
        if self.deload:
            out.append("_Lighter week: 75% of the sets, top sets no harder than RPE 8._")
        for f in self.flags:
            out.append(f"_{f}_")
        for day, recs in self.days.items():
            out.append(f"**{day}**")
            out += [f"- {r.line()}" for r in recs]
        return "\n".join(out)


# Read-only screens (Today, Plan, approval) ask for the same exercise history dozens of
# times per request. Inside ``reading_sets()`` the whole log is read once and reused;
# everywhere else (syncs, writes) each call still reads the table fresh.
_SETS_CACHE: contextvars.ContextVar[dict | None] = contextvars.ContextVar("strength_sets_cache", default=None)


@contextlib.contextmanager
def reading_sets():
    token = _SETS_CACHE.set({})
    try:
        yield
    finally:
        _SETS_CACHE.reset(token)


def _all_sets(conn) -> dict[str, list[dict]]:
    cache = _SETS_CACHE.get()
    if cache is None:
        return None
    if "all" not in cache:
        by: dict[str, list[dict]] = {}
        for r in conn.execute(
                """select exercise, performed_on, weight_lb, reps, rpe from strength_sets
                   where not excluded and coalesce(set_type, 'normal') not in ('warmup')
                   order by performed_on, set_index""").fetchall():
            by.setdefault(r["exercise"], []).append(r)
        cache["all"] = by
    return cache["all"]


def _sets_by_week(conn, exercise: str, before: date) -> list[tuple[date, list[dict]]]:
    every = _all_sets(conn)
    if every is not None:
        rows = [r for r in every.get(exercise, ()) if r["performed_on"] < before]
    else:
        rows = conn.execute(
            """select performed_on, weight_lb, reps, rpe from strength_sets
               where exercise = %s and performed_on < %s and not excluded
                 and coalesce(set_type, 'normal') not in ('warmup')
               order by performed_on, set_index""", (exercise, before)).fetchall()
    weeks: dict[date, list[dict]] = {}
    for r in rows:
        ws = r["performed_on"] - timedelta(days=r["performed_on"].weekday())
        weeks.setdefault(ws, []).append(r)
    return sorted(weeks.items())


def _trend(weeks: list[tuple[date, list[dict]]]) -> tuple[float | None, list[float]]:
    """Smoothed weekly best e1RM. Restarts after a layoff (3+ weeks off) and tracks the
    comeback weeks directly (re-baselining, as the report specifies); then a jump of
    more than 5% counts as noise (alpha 0.15) unless the week before jumped the
    same way, which makes it a real change (alpha 0.3)."""
    t, series, prev_ws, prev_dir, since = None, [], None, 0, 0
    for ws, sets in weeks:
        best = max((e for s in sets if (e := e1rm(s["weight_lb"], s["reps"], s["rpe"]))), default=None)
        if best is None:
            continue
        restart = t is None or (prev_ws and (ws - prev_ws).days > GAP_DAYS + 7)
        since = 0 if restart else since + 1
        if restart or since < len(REENTRY):
            t, prev_dir = best, 0            # the comeback weeks re-baseline the trend; smoothing starts after
        else:
            jump = (best - t) / t
            d = (jump > NOISE) - (jump < -NOISE)
            a = ALPHA_NOISY if d and d != prev_dir else ALPHA
            t = a * best + (1 - a) * t
            prev_dir = d
        prev_ws = ws
        series.append(t)
    return t, series


def _reentry_week(weeks: list[tuple[date, list[dict]]], ws: date) -> int | None:
    """Weeks back after a gap of 3+ weeks (0 = first week back), else None."""
    if not weeks:
        return None
    dates = [w for w, _ in weeks]
    if (ws - dates[-1]).days > GAP_DAYS:
        return 0
    back = 0
    for i in range(len(dates) - 1, 0, -1):
        back += 1
        if (dates[i] - dates[i - 1]).days > GAP_DAYS:
            return back if back < len(REENTRY) else None
    return None


def _last_working(weeks: list[tuple[date, list[dict]]]) -> float | None:
    for _, sets in reversed(weeks):
        loads = [s["weight_lb"] for s in sets if s["weight_lb"]]
        if loads:
            return max(loads)
    return None


def _top(lift: Lift, weeks, ws: date, cutting: bool, n_sets: int, flags: list[str]) -> Rec:
    reps = lift.reps if isinstance(lift.reps, int) else lift.reps[0]
    t, series = _trend(weeks)
    re = _reentry_week(weeks, ws)
    if re is not None:
        last = _last_working(weeks)
        load = round_to(last * REENTRY[re]) if last else None
        return Rec(lift.exercise, n_sets, str(reps), load, min(lift.rpe, 7.0),
                   f"Re-entry week {re + 1} of {len(REENTRY)}: {int(REENTRY[re] * 100)}% of your last working weight",
                   _backoff(lift, reps, load))
    if t is None:
        bo = (lift.backoffs, lift.backoff_reps or reps, None) if lift.backoffs else None
        return Rec(lift.exercise, n_sets, str(reps), None, lift.rpe,
                   "No logged sets yet: pick a weight you could lift 2 more times", bo)
    load = t * pct(reps, lift.rpe)
    note = f"trend e1RM {t:.0f} lb"
    last_sets = weeks[-1][1] if weeks else []
    top = max(last_sets, key=lambda s: (s["weight_lb"] or 0, s["reps"] or 0), default=None)
    if top and top["weight_lb"]:
        if top["reps"] is not None and top["reps"] < reps:
            load = top["weight_lb"] * 0.925
            note += "; reps missed last week"
        elif top["rpe"] is not None:
            g = float(top["rpe"]) - lift.rpe
            load = top["weight_lb"] * (1 + gap_change(g))
            if g <= -1.0:
                load = max(load, top["weight_lb"] + JUMP_LB)
            note += f"; last top set {top['weight_lb']:g} × {top['reps']} @ RPE {float(top['rpe']):g}"
        if cutting and load > top["weight_lb"] + CUT_CAP_LB:
            load = top["weight_lb"] + CUT_CAP_LB
        cap = top["weight_lb"] + CUT_CAP_LB if cutting else None
    else:
        cap = None
    if len(series) >= 4 and series[-1] <= series[-4]:
        flags.append(f"{lift.exercise}: e1RM trend flat or falling for 3 weeks.")
    raw = load
    load = round_to(load)
    r = Rec(lift.exercise, n_sets, str(reps), load, lift.rpe, note, _backoff(lift, reps, load), max_lb=cap)
    r.target_lb = raw
    return r


def _volume(lift: Lift, weeks, ws: date, n_sets: int) -> Rec:
    """A lighter second exposure: straight sets from the e1RM trend."""
    reps = lift.reps if isinstance(lift.reps, int) else lift.reps[0]
    re = _reentry_week(weeks, ws)
    t, _ = _trend(weeks)
    if re is not None or t is None:
        last = _last_working(weeks)
        load = round_to(last * REENTRY[re or 0] * 0.85) if last else None
        return Rec(lift.exercise + " (volume)", n_sets, str(reps), load, 7.0, "lighter second session")
    return Rec(lift.exercise + " (volume)", n_sets, str(reps), round_to(t * pct(reps, lift.rpe)), lift.rpe,
               "lighter second session; add 5 lb once all sets reach 8 at RPE 8 or easier")


def _acc(lift: Lift, weeks, ws: date, n_sets: int) -> Rec:
    lo, hi = lift.reps if isinstance(lift.reps, tuple) else (lift.reps, lift.reps)
    rng = f"{lo}-{hi}"
    if lift.bodyweight:
        return Rec(lift.exercise, n_sets, rng, None, None, "add a rep a week; add weight once every set reaches the top",
                   bodyweight=True)
    re = _reentry_week(weeks, ws)
    last = _last_working(weeks)
    if re is not None:
        return Rec(lift.exercise, n_sets, rng, round_to(last * REENTRY[re], 2.5) if last else None, 7.0,
                   f"Re-entry week {re + 1}")
    if not weeks or last is None:
        return Rec(lift.exercise, n_sets, rng, None, ACC_RPE, "New: start where the top of the range feels like RPE 9")
    sets = [s for s in weeks[-1][1] if s["weight_lb"]]
    work = max(s["weight_lb"] for s in sets)
    at_work = [s for s in sets if s["weight_lb"] == work]
    if at_work and all((s["reps"] or 0) >= hi and (s["rpe"] is None or float(s["rpe"]) <= ACC_RPE) for s in at_work):
        return Rec(lift.exercise, n_sets, f"{lo}", work + 5, ACC_RPE, f"hit {hi} on every set: +5 lb, back to {lo} reps")
    if any((s["reps"] or 0) < lo or (s["rpe"] is not None and float(s["rpe"]) >= 10) for s in at_work):
        return Rec(lift.exercise, n_sets, rng, round_to(work * 0.925, 2.5), ACC_RPE, "below the range last week: -7.5%")
    return Rec(lift.exercise, n_sets, rng, work, ACC_RPE, "same weight, one more rep than last week, 1 rep in reserve")


def _last(weeks, ws: date, role: str) -> str:
    """Last week's sets in a line, if he did the lift last week."""
    if not weeks or weeks[-1][0] != ws - timedelta(days=7):
        return ""
    sets = weeks[-1][1]
    rpe = lambda s: f" @ RPE {float(s['rpe']):g}" if s.get("rpe") is not None else ""      # noqa: E731
    if role == "top":
        top = max(sets, key=lambda s: (s["weight_lb"] or 0, s["reps"] or 0))
        return f"{top['weight_lb'] or 0:g} × {top['reps']}{rpe(top)}"
    w = max((s["weight_lb"] or 0) for s in sets)
    reps = ", ".join(str(s["reps"]) for s in sets if (s["weight_lb"] or 0) == w)
    return (f"{w:g} lb: {reps} reps" if w else f"bodyweight: {reps} reps")


NECK_STEP_LB = 2.5
NECK_WEEKS_TO_LOAD = 3


def _neck(conn, lift: Lift, ws: date, n_sets: int) -> Rec:
    """Bodyweight until 3 weeks with every set at 20+ reps, then the weighted version:
    +2.5 lb once every set reaches 20, back to 15; RPE 7 ceiling."""
    lo, hi = lift.reps
    weighted = lift.exercise + " (Weighted)"
    ww = _sets_by_week(conn, weighted, ws)
    if ww:
        sets = ww[-1][1]
        work = max((s["weight_lb"] or 0) for s in sets)
        at = [s for s in sets if (s["weight_lb"] or 0) == work]
        r = Rec(weighted, n_sets, f"{lo}-{hi}", work, 7.0, "same weight, one more rep than last week",
                role="neck", last=_last(ww, ws, "acc"))
        if all((s["reps"] or 0) >= hi for s in at):
            r.load_lb, r.reps, r.note = work + NECK_STEP_LB, str(lo), f"hit {hi} on every set: +{NECK_STEP_LB:g} lb"
        return r
    bw = _sets_by_week(conn, lift.exercise, ws)
    streak = 0
    for _, sets in reversed(bw[-NECK_WEEKS_TO_LOAD:]):
        if sets and all((s["reps"] or 0) >= hi for s in sets):
            streak += 1
        else:
            break
    if streak >= NECK_WEEKS_TO_LOAD:
        return Rec(weighted, n_sets, str(lo), NECK_STEP_LB, 7.0,
                   f"{NECK_WEEKS_TO_LOAD} weeks at {hi} reps: graduate to a {NECK_STEP_LB:g} lb plate on a towel",
                   role="neck", last=_last(bw, ws, "acc"))
    return Rec(lift.exercise, n_sets, f"{lo}-{hi}", None, 7.0,
               "bodyweight: add reps up to 20; weight comes after 3 weeks at 20", bodyweight=True,
               role="neck", last=_last(bw, ws, "acc"))


MAX_TOP_REPS, MAX_VOLUME_REPS, MAX_ACC_SHARE = 4, 5, 0.7


def recommend(conn, ws: date, *, phase_kind: str = "base", cutting: bool = False,
              recovery_week: bool = False, swaps: dict[str, str] | None = None,
              mode: str = "hypertrophy") -> Plan:
    """Weights for the week starting ``ws`` (a Monday). ``swaps``: accessory -> its
    approved replacement (lift_coach). ``mode`` "max" (max-strength block): top sets of
    4 with back-offs of 4 at 90%, the second bench at 5, accessories at ~70% of the sets."""
    from dataclasses import replace
    plan = Plan(ws, phase_kind, mode=mode)
    share = PHASE_SETS.get(phase_kind, 1.0)
    if phase_kind == "build" and ws <= FULL_SETS_UNTIL:
        share = 1.0
    missed = 0
    for day, lifts in ROUTINE.items():
        recs = []
        for lift in lifts:
            if lift.role == "neck":
                if phase_kind in ("peak", "race"):
                    continue
                recs.append(_neck(conn, lift, ws, max(1, round(lift.sets * share))))
                continue
            if mode == "max":
                if lift.role == "top":
                    lift = replace(lift, reps=MAX_TOP_REPS, backoff_reps=None)
                elif lift.role == "volume":
                    lift = replace(lift, reps=MAX_VOLUME_REPS)
                elif lift.role == "acc":
                    lift = replace(lift, sets=max(2, round(lift.sets * MAX_ACC_SHARE)))
            if swaps and lift.role == "acc" and swaps.get(lift.exercise):
                alt = swaps[lift.exercise]
                lift = replace(lift, exercise=alt, bodyweight=alt in BODYWEIGHT)
            weeks = _sets_by_week(conn, lift.exercise, ws)
            n = max(1, round(lift.sets * share)) if lift.role == "acc" or lift.sets > 1 else lift.sets
            if lift.role == "volume":
                r = _volume(lift, weeks, ws, n)
            elif lift.role == "top":
                r = _top(lift, weeks, ws, cutting, n, plan.flags)
                if "reps missed" in r.note:
                    missed += 1
                if r.backoff:
                    r.backoff = (max(1, round(r.backoff[0] * share)), r.backoff[1], r.backoff[2])
            else:
                r = _acc(lift, weeks, ws, n)
            r.role, r.last = lift.role, _last(weeks, ws, lift.role)
            if lift.optional:
                r.optional = True
                r.note = "Chest finisher, optional: add it when you have more in the tank. " + r.note
            recs.append(r)
            t, _ = _trend(weeks)
            if t and lift.role == "top":
                plan.trends[lift.exercise] = t
                bests = [max((e for s in sets if (e := e1rm(s["weight_lb"], s["reps"], s["rpe"]))), default=0)
                         for _, sets in weeks]
                if r.last and len(bests) >= 2 and bests[-1] > max(bests[:-1]):
                    plan.best_last_week.add(lift.exercise)
        plan.days[day] = recs
    if missed >= 2:
        plan.flags.append("Top-set reps missed on two lifts last week.")
    if recovery_week:
        plan.flags.append("Recovery week in the endurance plan: lifting deloads with it.")
    plan.deload = recovery_week or len(plan.flags) >= 2
    if plan.deload:
        for recs in plan.days.values():
            for r in recs:
                r.sets = max(1, round(r.sets * DELOAD_SETS)) if r.sets > 1 else r.sets
                if r.backoff:
                    r.backoff = (max(1, round(r.backoff[0] * DELOAD_SETS)), r.backoff[1], r.backoff[2])
                if r.rpe:
                    r.rpe = min(r.rpe, DELOAD_RPE)
    _apply_adjustments(conn, plan)
    from app import lift_changes
    lift_changes.apply_to_plan(plan, lift_changes.applied(conn, ws))    # what he confirmed in the Coach chat
    from app import plates
    for recs in plan.days.values():
        for r in recs:
            plates.fit(r)                       # barbell loads you can build; back-offs by pulling plates
    return plan


ADJUST_DAYS = {"push": ("Push (Tue)",), "pull": ("Pull (Wed)",), "legs": ("Legs (Thu)",),
               "upper": ("Push (Tue)", "Pull (Wed)"), "full-body": ("Push (Tue)", "Pull (Wed)", "Legs (Thu)")}


def _apply_adjustments(conn, plan: Plan) -> None:
    """Approved lift check-in proposals (app/lift_adjust.py): lighter loads on that session."""
    from app import lift_adjust
    factors = lift_adjust.applied(conn, plan.week_start)
    for sess, f in factors.items():
        for day in ADJUST_DAYS.get(sess, ()):
            for r in plan.days.get(day, []):
                if r.load_lb:
                    r.load_lb = round_to(r.load_lb * f, 2.5)
                    if getattr(r, "target_lb", None):
                        r.target_lb = r.target_lb * f
                    r.note = f"{int(round((1 - f) * 100))}% lighter: you approved it after last week's check-in. " + r.note
                if r.backoff and r.backoff[2]:
                    r.backoff = (r.backoff[0], r.backoff[1], round_to(r.backoff[2] * f, 2.5))


def for_week(conn, ws: date) -> Plan:
    """recommend() with the week's phase, deficit block and recovery week filled in."""
    from app import db, nutrition
    from app.periodization.phases import NoPhaseDefined, phase_for
    mid = ws + timedelta(days=3)
    try:
        ph = phase_for(db.load_phases(conn), mid)
        kind, idx = ph.kind, (ws - ph.start_date).days // 7
    except NoPhaseDefined:
        kind, idx = "base", 0
    ep = db.open_episode(conn, mid)
    if ep and ep.return_ends_on and ep.return_ends_on >= ws:
        kind = "return"
    target = (conn.execute("select target from goals where name = 'Daily targets'").fetchone() or {}).get("target") or {}
    cutting = nutrition._block(target.get("nutrition_plan"), mid) is not None
    from app.planning import volume
    every = volume.every(conn, kind, ws)                     # same cadence as the endurance plan
    recovery = kind in ("base", "build") and idx % every == every - 1
    from app import lift_coach
    from app.planning import season
    return recommend(conn, ws, phase_kind=kind, cutting=cutting, recovery_week=recovery,
                     swaps=lift_coach.current_swaps(conn), mode=season.strength_mode(mid))


def session_lifts(plan: Plan, title: str) -> list[list[str]]:
    """Rows [exercise, sets x reps, weight] for one planned strength session,
    picked from the week's recommendations by the session's name."""
    rows = []
    for r in session_recs(plan, title):
        load = ("bodyweight" if r.bodyweight else "your choice") if r.load_lb is None else f"{r.load_lb:g} lb"
        reps = f"{r.sets} × {r.reps}" + (f" @ RPE {r.rpe:g}" if r.rpe else "")
        rows.append([r.exercise + (" (optional chest finisher)" if r.optional else ""), reps, load])
        if r.backoff:
            n, rp, w = r.backoff
            rows.append(["  back-off", f"{n} × {rp}", f"{w:g} lb" if w is not None else "a bit lighter"])
    return rows


def session_recs(plan: Plan, title: str) -> list[Rec]:
    """The week's recommendations that belong to one strength session, by its name."""
    t = (title or "").lower()
    if "bodyweight" in t or "mobility" in t:
        return []
    push, pull, legs = (plan.days.get(k, []) for k in ("Push (Tue)", "Pull (Wed)", "Legs (Thu)"))
    tops = {r.exercise: r for r in push + pull + legs if r.rpe and r.backoff}
    picks: list[Rec] = []
    if "full-body" in t:
        picks = [tops[e] for e in ("Bench Press (Barbell)", "Squat (Barbell)", "Bent Over Row (Barbell)") if e in tops]
    else:
        if "push" in t:
            picks += push
        if "pull" in t:
            picks += pull if "hinge" not in t else [r for r in pull if "Deadlift" not in r.exercise] + \
                [r for r in pull if "Deadlift" in r.exercise][:1]
        if "legs" in t:
            picks += legs
        if "squat" in t and "legs" not in t:
            picks += [r for r in legs if r.exercise == "Squat (Barbell)"]
        if "upper" in t and not picks:
            picks = [r for r in push + pull if r.backoff or r.exercise in ("Overhead Press (Barbell)", "Pull Up")]
    out, seen = [], set()
    for r in picks:
        if id(r) not in seen:
            seen.add(id(r))
            out.append(r)
    return out


def attach(conn, days: list[dict]) -> None:
    """Fill structure.exercises on planned strength sessions (Today and Plan tabs)."""
    cache: dict[date, Plan] = {}
    goals = None
    for d in days:
        for s in d.get("sessions") or []:
            if s.get("sport") != "strength" or s.get("suppressed") or s.get("status") == "done":
                continue
            day = s["date"] if isinstance(s["date"], date) else date.fromisoformat(str(s["date"]))
            ws = day - timedelta(days=day.weekday())
            if ws not in cache:
                cache[ws] = for_week(conn, ws)
            rows = session_lifts(cache[ws], s.get("title") or "")
            if rows:
                from app import lift_coach
                if goals is None:
                    goals = lift_checkpoints(conn)
                coach = lift_coach.card(cache[ws], session_recs(cache[ws], s.get("title") or ""),
                                        health_ok=_health_ok(conn, day), checkpoints=goals)
                s["structure"] = dict(s.get("structure") or {}) | {"exercises": rows, "coach": coach}


def _health_ok(conn, day: date) -> bool:
    """False during a health hold or the comeback: the card holds back instead of pushing."""
    from app import db
    ep = db.open_episode(conn, day)
    if not ep:
        return True
    return bool(ep.return_ends_on and ep.return_ends_on < day)


def lift_checkpoints(conn) -> list[tuple[str, str, list[tuple[date, float]]]]:
    """(label, Hevy exercise, checkpoints) for each active strength goal that has them."""
    out = []
    for g in conn.execute("select name, target from goals where kind = 'strength' and status = 'active' "
                          "order by id").fetchall():
        t = g["target"] or {}
        if t.get("exercise") and t.get("checkpoints"):
            label = t["exercise"].split(" (")[0].replace(" Press", "")
            out.append((label, t["exercise"], [(date.fromisoformat(d), v) for d, v in t["checkpoints"]]))
    return out or [("Bench", "Bench Press (Barbell)", BENCH_CHECKPOINTS)]


def bench_checkpoint(plan: Plan, today: date, goals: list | None = None) -> str:
    """One line per lift: its trend against the next checkpoint (goals from lift_checkpoints)."""
    lines = []
    for label, exercise, points in goals or [("Bench", "Bench Press (Barbell)", BENCH_CHECKPOINTS)]:
        nxt = next(((d, v) for d, v in points if d >= today), None)
        if not nxt:
            continue
        d, v = nxt
        t = plan.trends.get(exercise)
        if t is None:
            lines.append(f"**{label}**: next checkpoint {v} lb e1RM by {d:%b %-d}; log RPE so the trend can be computed.")
        else:
            status = "on track" if t >= v else f"{v - t:.0f} lb to go"
            lines.append(f"**{label}**: trend e1RM {t:.0f} lb; checkpoint {v} by {d:%b %-d}: {status}.")
    return "\n".join(lines)
