"""Lifting card coaching: what to do, how, and a push (Patrick, Nov 30 2026).

For every lift on a strength card:
  last      what he did last week, from Hevy ("135 × 5 @ RPE 7")
  why       why today's weight or reps moved (the progression rule that fired)
  cue       setup and form, one or two sentences
  rest      rest between sets: top set 3 min, back-offs 2, compound accessories
            90 s-2 min, isolation 60-90 s, neck 60 s
  push      a drill-sergeant line built from his numbers (tone chosen Nov 30).
            It pushes to the planned RPE, never past it. In a deload, the
            comeback, a hold, taper or race week the tone turns to control.

Accessory swaps (bench, squat and row never change: the goals are measured on
them): an accessory that made no progress (no extra weight, no extra rep at
the top weight) over its last 3 logged weeks, or the 3 slowest movers at the
start of a muscle block, get a same-muscle alternative. Swaps are suggested on
the Sunday approval card and only take effect when he approves the week.
"""
from __future__ import annotations

from datetime import date, timedelta

# Same-muscle alternatives (Hevy names). A swap goes one step along the pair and back.
ALTERNATIVES = {
    "Incline Bench Press (Dumbbell)": "Incline Bench Press (Barbell)",
    "Overhead Press (Barbell)": "Shoulder Press (Dumbbell)",
    "Chest Fly (Dumbbell)": "Cable Fly Crossovers",
    "Triceps Pushdown": "Triceps Rope Pushdown",
    "Lateral Raise (Dumbbell)": "Lateral Raise (Cable)",
    "Pull Up": "Chin Up",
    "Lat Pulldown (Cable)": "Lat Pulldown - Close Grip (Cable)",
    "Romanian Deadlift (Barbell)": "Romanian Deadlift (Dumbbell)",
    "Face Pull": "Rear Delt Reverse Fly (Dumbbell)",
    "Bicep Curl (Dumbbell)": "Seated Incline Curl (Dumbbell)",
    "Hammer Curl (Dumbbell)": "Hammer Curl (Cable)",
    "Leg Press (Machine)": "Hack Squat (Machine)",
    "Leg Extension (Machine)": "Single Leg Extensions",
    "Seated Leg Curl (Machine)": "Lying Leg Curl (Machine)",
    "Overhead Triceps Extension (Cable)": "Skullcrusher (Barbell)",
    "Standing Calf Raise (Machine)": "Seated Calf Raise",
    "Chest Dip": "Push Up",
}
ALTERNATIVES |= {v: k for k, v in list(ALTERNATIVES.items())}

CUES = {
    "Bench Press (Barbell)": "Shoulder blades pinned back and down, feet driving the floor, slight arch. Touch the "
                             "lower chest, pause a beat, press up and slightly back. Same touch point every rep.",
    "Squat (Barbell)": "Big breath into the belt line and brace before every rep. Knees track over the toes, hit "
                       "depth (hip crease below the knee), drive up through mid-foot with the chest up.",
    "Bent Over Row (Barbell)": "Hinge to ~45°, back flat, bar from the floor-side of the knees to the belly button. "
                               "Squeeze the shoulder blades at the top, no hip heave.",
    "Incline Bench Press (Dumbbell)": "Bench at 30°. Lower to the upper chest in 2-3 s, elbows ~45° from the body, "
                                      "press without clanking the bells.",
    "Incline Bench Press (Barbell)": "Bench at 30°. Lower to the upper chest in 2-3 s, press straight up.",
    "Overhead Press (Barbell)": "Glutes and abs locked, bar from the collarbone straight up, head through at the top. "
                                "No leaning back.",
    "Shoulder Press (Dumbbell)": "Seated, back on the pad. Lower to ear level in 2 s, press to just short of lockout.",
    "Chest Fly (Dumbbell)": "Soft elbows, open wide until you feel the stretch across the chest, hug back up. "
                            "Slow down, every rep.",
    "Chest Dip": "Lean forward, elbows out a little, lower until the shoulders dip below the elbows, press back "
                 "up. Stop 1 rep short of failure; add a belt with a plate once 15 is easy.",
    "Push Up": "Hands just wider than the shoulders, body in one line, chest to a fist off the floor, 2 s down. "
               "Feet on a bench once 20 is easy.",
    "Cable Fly Crossovers": "Step forward, soft elbows, bring the hands together at chest height and squeeze 1 s.",
    "Triceps Pushdown": "Elbows pinned to the ribs, push to full lockout, 2 s back up. Only the forearms move.",
    "Triceps Rope Pushdown": "Elbows pinned, spread the rope at the bottom, 2 s back up.",
    "Lateral Raise (Dumbbell)": "Slight lean forward, lead with the elbows to shoulder height, 2-3 s down. "
                                "No swinging: drop the weight before you cheat.",
    "Lateral Raise (Cable)": "Cable from the opposite side, raise to shoulder height, 2-3 s down.",
    "Pull Up": "Dead hang start, pull the chest to the bar, chin clears, full hang between reps. No kipping.",
    "Chin Up": "Palms toward you, dead hang start, chest to the bar, full hang between reps.",
    "Lat Pulldown (Cable)": "Chest up, pull the bar to the upper chest with the elbows driving down, 2 s up "
                            "to a full stretch.",
    "Lat Pulldown - Close Grip (Cable)": "Chest up, pull to the sternum, 2 s up to a full stretch.",
    "Romanian Deadlift (Barbell)": "Soft knees, push the hips back, bar slides down the thighs until the hamstrings "
                                   "stretch (just below the knee), back flat. Stand by squeezing the glutes.",
    "Romanian Deadlift (Dumbbell)": "Hips back, bells close to the legs, stop at the hamstring stretch, back flat.",
    "Face Pull": "Rope at eye level, pull to the forehead with the elbows high and hands apart, hold 1 s.",
    "Rear Delt Reverse Fly (Dumbbell)": "Chest on an incline bench, arms wide, squeeze the rear delts 1 s at the top.",
    "Bicep Curl (Dumbbell)": "Elbows still at the sides, curl and turn the pinky up, 2-3 s down to full extension.",
    "Seated Incline Curl (Dumbbell)": "Bench at 45°, arms hanging back for the stretch, curl without the elbows "
                                      "moving forward, 3 s down.",
    "Hammer Curl (Dumbbell)": "Thumbs up, elbows pinned, 2-3 s down. Builds the arm's thickness and the forearm.",
    "Hammer Curl (Cable)": "Rope, thumbs up, elbows pinned, 2-3 s down.",
    "Leg Press (Machine)": "Feet shoulder-width mid-platform, lower until the knees reach ~90° without the lower back "
                           "rolling off the pad, drive through the heels. Don't lock the knees hard.",
    "Hack Squat (Machine)": "Back flat on the pad, lower to ~90° or deeper with control, drive through mid-foot.",
    "Leg Extension (Machine)": "Pad on the lower shin, extend fully and squeeze the quads 1 s, 2-3 s down.",
    "Single Leg Extensions": "One leg at a time, squeeze 1 s at the top, 2-3 s down.",
    "Seated Leg Curl (Machine)": "Hips down on the seat, curl fully, 2-3 s back.",
    "Lying Leg Curl (Machine)": "Hips pressed into the pad, curl fully, 2-3 s back.",
    "Overhead Triceps Extension (Cable)": "Face away from the cable, elbows by the ears, full stretch behind the head, "
                                          "extend to lockout. The stretch is the point.",
    "Skullcrusher (Barbell)": "EZ bar if there is one; lower to the forehead or just behind it, elbows still.",
    "Standing Calf Raise (Machine)": "Full stretch at the bottom with a 1 s pause, all the way up onto the toes. "
                                     "No bouncing.",
    "Seated Calf Raise": "Pause 1 s in the stretch, all the way up.",
    "Lying Neck Curls": "Lie face up, head off the end of the bench. Tuck the chin, curl the head up slowly, 2 s "
                        "down. Smooth, never jerky. Stop for a headache, tingling or dizziness.",
    "Lying Neck Extension": "Lie face down, head off the end of the bench. Lift the head back slowly, 2 s down. "
                            "Small range, total control. Stop for a headache, tingling or dizziness.",
    "Lying Neck Curls (Weighted)": "Plate on a folded towel on the forehead, held with both hands. Chin tucked, "
                                   "slow up, 2 s down. Never to failure. Stop for a headache, tingling or dizziness.",
    "Lying Neck Extension (Weighted)": "Plate on a towel on the back of the head, held with both hands. Slow, "
                                       "small range, 2 s down. Never to failure. Stop for pain or tingling.",
}
COMPOUND = {"Incline Bench Press (Dumbbell)", "Incline Bench Press (Barbell)", "Overhead Press (Barbell)",
            "Shoulder Press (Dumbbell)", "Pull Up", "Chin Up", "Lat Pulldown (Cable)",
            "Lat Pulldown - Close Grip (Cable)", "Romanian Deadlift (Barbell)", "Romanian Deadlift (Dumbbell)",
            "Leg Press (Machine)", "Hack Squat (Machine)"}


def base_name(exercise: str) -> str:
    return exercise.replace(" (volume)", "")


def rest(role: str, exercise: str) -> str:
    if role == "top":
        return "3 min after the top set, 2 min between back-offs"
    if role == "volume":
        return "2 min"
    if role == "neck":
        return "60 s"
    return "90 s-2 min" if base_name(exercise) in COMPOUND else "60-90 s"


def calm(phase_kind: str, deload: bool, health_ok: bool) -> bool:
    """True when the card should hold back rather than push."""
    return deload or not health_ok or phase_kind in ("return", "peak", "race", "transition")


def push_line(r, *, calm_mode: bool, trend: float | None = None, checkpoint: tuple | None = None,
              best_ever: bool = False) -> str:
    """One drill-sergeant line from the numbers. ``r`` is a strength.Rec."""
    if calm_mode:
        if r.role == "neck":
            return "Slow and smooth. Neck work is never a max effort."
        return ("Controlled week. Crisp reps, 3 in the tank, then walk out. Skipping the ego today IS the work: "
                "it's what lets you hit it hard next block.")
    note, lo = r.note or "", str(r.reps).split("-")[0]
    hi = str(r.reps).split("-")[-1]
    if r.role == "neck":
        return ("Slow. Controlled. This is armor for six hours in the aero bars. Every rep perfect, "
                "never to failure.")
    if r.role == "top":
        bits = []
        if "reps missed" in note:
            bits.append(f"You missed reps last week. Weight's down. Earn it back: {r.reps} clean reps at "
                        f"{r.load_lb:g}, no excuses.")
        elif r.last and r.load_lb:
            bits.append(f"Last week: {r.last}. Today: {r.load_lb:g}. That's the job. Brace, same bar path, every rep "
                        f"identical. Stop at RPE {r.rpe:g}, not one rep before it.")
        elif r.load_lb:
            bits.append(f"{r.load_lb:g} for {r.reps}. Brace hard, own every rep, stop at RPE {r.rpe:g}.")
        else:
            bits.append("No history yet: find a weight you could lift 2 more times. Log the RPE. That number is "
                        "how this gets heavier.")
        if best_ever:
            bits.append("Last week was your best ever on this lift. Prove it wasn't a fluke.")
        if checkpoint and trend:
            d, v = checkpoint
            gap = v - trend
            bits.append(f"Trend {trend:.0f}. Checkpoint {v} by {d:%b %-d}: "
                        + (f"{gap:.0f} lb to go. Every session closes that gap or wastes it." if gap > 0
                           else "already there. Now bank it."))
        return " ".join(bits)
    if r.role == "volume":
        return "Second bench of the week. Fast, clean reps. Every set looks like the first one."
    if r.bodyweight:
        return (f"Last week: {r.last}. Beat it on set 1. Full hang, no kipping, no half reps."
                if r.last else "Max clean reps, full range, every set. Write the numbers down. Next week you beat them.")
    if "+5 lb" in note:
        return f"You hit {hi} on every set. Weight goes up. Now drag it back to {hi}."
    if "below the range" in note:
        return f"Came up short last week. Weight's down. Own the {r.reps} range, then we climb again."
    if "same weight" in note:
        first = r.last.split(":")[-1].strip().split(",")[0].split(" ")[0] if r.last else lo
        return (f"Same weight. Set 1: beat {first} reps. One more rep is the minimum. Every set ends 1 rep "
                f"from failure, not 4.")
    if "New" in note:
        return (f"New lift. Find the weight where {hi} reps is a fight at RPE 9. Log it. Next week you beat it.")
    return f"Every set in the {r.reps} range, 1 rep from failure. 2-3 s on the way down."


def card(plan, recs: list, *, health_ok: bool = True, checkpoints: list | None = None) -> dict:
    """The coaching block for one strength card: a header line plus one entry per lift."""
    calm_mode = calm(plan.phase_kind, plan.deload, health_ok)
    goals = {ex: next(((d, v) for d, v in pts if d >= plan.week_start), None)
             for _, ex, pts in (checkpoints or [])}
    lifts = []
    for r in recs:
        ex = base_name(r.exercise)
        lifts.append({"exercise": r.exercise, "last": r.last or None, "why": r.note or None,
                      "plates": getattr(r, "plates", "") or None,
                      "cue": CUES.get(ex), "rest": rest(r.role, r.exercise),
                      "push": push_line(r, calm_mode=calm_mode, trend=plan.trends.get(ex),
                                        checkpoint=goals.get(ex), best_ever=ex in plan.best_last_week)})
    hard = sum(r.sets + (r.backoff[0] if r.backoff else 0) for r in recs)
    head = (("Lighter week: 75% of the sets, top sets no harder than RPE 8. Discipline today, strength next "
             "block." if plan.deload else "Control week: smooth reps, stop at the planned RPE.") if calm_mode else
            f"{hard} working sets. Phone down, rest timer on, log an RPE on every working set: no RPE, no "
            f"progress next week. Top sets to RPE 9. Accessories: 2-3 s on the way down, every set 1 rep from failure.")
    if plan.mode == "max" and not calm_mode:
        head = ("MAX-STRENGTH BLOCK: heavy and few. Full 3-minute rests on the big lifts, every rep crisp, stop "
                "at the RPE. " + head)
    return {"tone": "calm" if calm_mode else "drill", "header": head, "lifts": lifts}


# ── accessory swaps ─────────────────────────────────────────────────────
def _progress(weeks: list) -> list[tuple[float, int]]:
    """(top weight, best reps at that weight) per logged week."""
    out = []
    for _, sets in weeks:
        w = max((s["weight_lb"] or 0) for s in sets)
        reps = max((s["reps"] or 0) for s in sets if (s["weight_lb"] or 0) == w)
        out.append((w, reps))
    return out


def stalled(weeks: list) -> bool:
    """No extra weight and no extra rep at the top weight across the last 3 logged weeks."""
    p = _progress(weeks)[-3:]
    if len(p) < 3:
        return False
    first = p[0]
    return all(w < first[0] or (w == first[0] and r <= first[1]) for w, r in p[1:])


def suggestions(conn, ws: date, block_start: bool, current: dict[str, str]) -> list[dict]:
    """Swaps for the week starting ``ws``: stalled accessories, plus at a muscle block's
    start the 3 that moved least over the last 6 weeks. ``current``: routine name -> in use."""
    from app import strength
    out, movers = [], []
    for lifts in strength.ROUTINE.values():
        for lift in lifts:
            if lift.role != "acc":
                continue
            using = current.get(lift.exercise, lift.exercise)
            alt = ALTERNATIVES.get(using)
            if not alt:
                continue
            weeks = [w for w in strength._sets_by_week(conn, using, ws) if w[0] >= ws - timedelta(weeks=6)]
            if stalled(weeks):
                out.append({"routine": lift.exercise, "from": using, "to": alt,
                            "reason": "no progress in 3 weeks: a new angle restarts it"})
            elif block_start and len(weeks) >= 4:
                p = _progress(weeks)
                gain = (p[-1][0] - p[0][0]) / max(p[0][0], 1) + (p[-1][1] - p[0][1]) / 30
                movers.append((gain, {"routine": lift.exercise, "from": using, "to": alt,
                                      "reason": "new muscle block: rotate the slowest movers for a fresh stimulus"}))
    seen = {s["routine"] for s in out}
    out += [m for _, m in sorted(movers, key=lambda x: x[0]) if m["routine"] not in seen][:3]
    return out


def current_swaps(conn) -> dict[str, str]:
    prefs = (conn.execute("select user_prefs from profile where id = 1").fetchone() or {}).get("user_prefs") or {}
    return dict(prefs.get("lift_swaps") or {})


def apply_swaps(conn, swaps: list[dict]) -> dict[str, str]:
    cur = current_swaps(conn)
    for s in swaps:
        if s["to"] == s["routine"]:
            cur.pop(s["routine"], None)
        else:
            cur[s["routine"]] = s["to"]
    from psycopg.types.json import Jsonb
    conn.execute("update profile set user_prefs = coalesce(user_prefs, '{}'::jsonb) || jsonb_build_object("
                 "'lift_swaps', %s::jsonb) where id = 1", (Jsonb(cur),))
    return cur
