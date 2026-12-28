"""Lifting changes from the Coach chat (Patrick, Dec 28 2026: "make it such that the chat can
push things to Hevy specifically that I ask for and it articulates").

The weekly weights come from app/strength.py. When Patrick asks the chat for something
different (more sets, heavier, more reps, an extra exercise, dropping one), the chat
proposes the change for one week; nothing is written until he confirms (a later message or
the card's Confirm button). Then the week's lifting uses it everywhere (Today, the Plan tab,
the lifting card) and the Hevy routines are rewritten at once.

One change:
  day        push / pull / legs / all (all = every lifting day)
  exercise   the Hevy name as the week shows it, or "*" for every lift that day
  sets, reps, load_lb, rpe             set these values
  extra_sets, load_pct                 or adjust: +1 set, +5 (%) heavier
  backoff_sets, backoff_reps, backoff_load_lb   the back-off sets of a top set
  add        true: a new exercise on that day (needs sets and reps)
  remove     true: drop the exercise that week
"""
from __future__ import annotations

import json
from datetime import date

from psycopg.types.json import Jsonb

DAYS = {"push": ("Push (Tue)",), "pull": ("Pull (Wed)",), "legs": ("Legs (Thu)",),
        "all": ("Push (Tue)", "Pull (Wed)", "Legs (Thu)")}
MAX_LOAD_LB = 700
MAX_SETS = 10


class LiftChangeError(ValueError):
    pass


def _monday(d: date) -> date:
    from datetime import timedelta
    return d - timedelta(days=d.weekday())


def _base(name: str) -> str:
    return name.replace(" (volume)", "").strip().lower()


def _matches(rec, exercise: str) -> bool:
    if exercise.strip() == "*":
        return True
    e = exercise.strip().lower()
    return rec.exercise.lower() == e or _base(rec.exercise) == e


def _num(c: dict, key: str, lo: float, hi: float):
    v = c.get(key)
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise LiftChangeError(f"{key} must be a number")
    if not lo <= v <= hi:
        raise LiftChangeError(f"{key} {v:g} is outside {lo:g}-{hi:g}")
    return v


def validate(changes: list[dict]) -> list[dict]:
    if not changes:
        raise LiftChangeError("no changes")
    out = []
    for c in changes:
        c = {k: v for k, v in dict(c).items() if v is not None}
        day = str(c.get("day", "")).lower().split()[0] if c.get("day") else ""
        day = {"tue": "push", "wed": "pull", "thu": "legs"}.get(day[:3], day)
        if day not in DAYS:
            raise LiftChangeError(f"day must be push, pull, legs or all (got {c.get('day')!r})")
        if not str(c.get("exercise", "")).strip():
            raise LiftChangeError("exercise is required ('*' for every lift that day)")
        c["day"] = day
        for k, lo, hi in (("sets", 1, MAX_SETS), ("extra_sets", -5, 5), ("load_lb", 0, MAX_LOAD_LB),
                          ("load_pct", -30, 30), ("rpe", 5, 10), ("backoff_sets", 0, MAX_SETS),
                          ("backoff_reps", 1, 30), ("backoff_load_lb", 0, MAX_LOAD_LB)):
            _num(c, k, lo, hi)
        if c.get("reps") is not None:
            c["reps"] = str(c["reps"]).replace("–", "-").replace(" ", "")
            parts = c["reps"].split("-")
            if not all(p.isdigit() and 1 <= int(p) <= 30 for p in parts) or len(parts) > 2:
                raise LiftChangeError(f"reps must be like 8 or 8-12 (got {c['reps']!r})")
        if c.get("add") and (c["exercise"].strip() == "*" or c.get("sets") is None or c.get("reps") is None):
            raise LiftChangeError("adding an exercise needs its name, sets and reps")
        out.append(c)
    return out


def describe(c: dict) -> str:
    where = "every lifting day" if c["day"] == "all" else c["day"].title()
    what = "every lift" if c["exercise"].strip() == "*" else c["exercise"]
    if c.get("remove"):
        return f"{where}: drop {what}"
    bits = []
    if c.get("sets") is not None:
        bits.append(f"{int(float(c['sets']))} sets")
    if c.get("extra_sets"):
        bits.append(f"{float(c['extra_sets']):+g} set{'s' if abs(float(c['extra_sets'])) != 1 else ''}")
    if c.get("reps") is not None:
        bits.append(f"{c['reps']} reps")
    if c.get("load_lb") is not None:
        bits.append(f"{float(c['load_lb']):g} lb")
    if c.get("load_pct"):
        bits.append(f"{float(c['load_pct']):+g}% weight")
    if c.get("rpe") is not None:
        bits.append(f"RPE {float(c['rpe']):g}")
    if c.get("backoff_sets") is not None or c.get("backoff_reps") is not None or c.get("backoff_load_lb") is not None:
        bo = [f"{int(float(c['backoff_sets']))} sets" if c.get("backoff_sets") is not None else "",
              f"{c['backoff_reps']} reps" if c.get("backoff_reps") is not None else "",
              f"{float(c['backoff_load_lb']):g} lb" if c.get("backoff_load_lb") is not None else ""]
        bits.append("back-offs " + " ".join(b for b in bo if b))
    return f"{where}: {'add ' if c.get('add') else ''}{what}" + (f" → {', '.join(bits)}" if bits else "")


def apply_to_plan(plan, changes: list[dict]) -> list[str]:
    """Apply changes to a strength.Plan in place (before plates.fit). Returns problems found."""
    from app import strength
    problems = []
    for c in changes:
        for day in DAYS[c["day"]]:
            recs = plan.days.get(day)
            if recs is None:
                continue
            if c.get("add"):
                if any(_matches(r, c["exercise"]) for r in recs):
                    targets = [r for r in recs if _matches(r, c["exercise"])]
                else:
                    r = strength.Rec(c["exercise"], int(float(c["sets"])), c["reps"],
                                     float(c["load_lb"]) if c.get("load_lb") is not None else None,
                                     float(c["rpe"]) if c.get("rpe") is not None else strength.ACC_RPE,
                                     "", role="acc", bodyweight=c.get("load_lb") is None)
                    recs.append(r)
                    targets = []
                    r.note = "Added in the Coach chat."
            else:
                targets = [r for r in recs if _matches(r, c["exercise"])]
                if not targets and c["day"] != "all":
                    problems.append(f"{c['exercise']} isn't on {day} this week")
            if c.get("remove"):
                plan.days[day] = [r for r in recs if r not in targets]
                continue
            for r in targets:
                if c.get("sets") is not None:
                    r.sets = int(float(c["sets"]))
                if c.get("extra_sets"):
                    r.sets = max(1, min(MAX_SETS, r.sets + int(float(c["extra_sets"]))))
                if c.get("reps") is not None:
                    r.reps = c["reps"]
                if c.get("rpe") is not None:
                    r.rpe = float(c["rpe"])
                old = r.load_lb
                load = old
                if c.get("load_lb") is not None:
                    load = float(c["load_lb"])
                elif c.get("load_pct") and old:
                    load = strength.round_to(old * (1 + float(c["load_pct"]) / 100), 2.5)
                if load != old:
                    r.load_lb, r.bodyweight = load, False
                    r.target_lb, r.max_lb = load, None
                if r.backoff or c.get("backoff_sets"):
                    first = int(str(r.reps).split("-")[0])
                    n, br, w = r.backoff or (0, first, strength.round_to((r.load_lb or 0) * strength.BACKOFF, 2.5) or None)
                    if r.backoff and w and old and load and load != old:
                        w = strength.round_to(w * load / old, 2.5)          # back-offs move with the top set
                    if c.get("backoff_sets") is not None:
                        n = int(float(c["backoff_sets"]))
                    if c.get("backoff_reps") is not None:
                        br = int(float(c["backoff_reps"]))
                    if c.get("backoff_load_lb") is not None:
                        w = float(c["backoff_load_lb"])
                    r.backoff = (n, br, w) if n else None
                r.note = ("Changed in the Coach chat: " + describe(c).split(": ", 1)[1] + ". " + (r.note or ""))[:300]
    return problems


def applied(conn, ws: date) -> list[dict]:
    rows = conn.execute("""select changes from lift_change_proposals where week_start = %s and status = 'applied'
                           order by decided_at, id""", (ws,)).fetchall()
    return [c for r in rows for c in (r["changes"] or [])]


def propose(conn, ws: date, changes: list[dict], reason: str, conversation_id: int | None) -> dict:
    """Check the changes against the week's lifting and hold them for Patrick's OK. Writes only the proposal."""
    from app import strength
    ws = _monday(ws)
    changes = validate(changes)
    plan = strength.for_week(conn, ws)
    problems = apply_to_plan(plan, changes)
    if problems:
        return {"status": "refused", "kind": "lift", "changes": problems,
                "error": "; ".join(problems) + ". Check the names with get_lifts."}
    pid = conn.execute("""insert into lift_change_proposals (week_start, changes, reason, conversation_id)
                          values (%s, %s, %s, %s) returning id""",
                       (ws, Jsonb(changes), reason or "", conversation_id)).fetchone()["id"]
    conn.commit()
    return {"proposal_id": f"lift-{pid}", "kind": "lift", "status": "pending", "week_start": ws,
            "reason": reason, "changes": [describe(c) for c in changes]}


def _id(proposal_id) -> int:
    s = str(proposal_id)
    if not s.startswith("lift-") or not s[5:].isdigit():
        raise LiftChangeError("not a lifting proposal id")
    return int(s[5:])


def get(conn, proposal_id) -> dict | None:
    return conn.execute("select * from lift_change_proposals where id = %s", (_id(proposal_id),)).fetchone()


def apply(conn, proposal_id, today: date, api=None) -> dict:
    """Make a confirmed proposal live and rewrite the Hevy routines."""
    p = conn.execute("""update lift_change_proposals set status = 'applied', decided_at = now()
                        where id = %s and status = 'pending' returning *""", (_id(proposal_id),)).fetchone()
    if not p:
        return {"applied": False, "error": "that lifting change isn't waiting for an OK"}
    conn.commit()
    out = {"applied": True, "kind": "lift", "changes": [describe(c) for c in p["changes"]]}
    try:
        from app.integrations import hevy_push
        h = hevy_push.sync(conn, today, api=api, force=True)
    except Exception as e:                       # the change stands; Hevy catches up at the next sync
        h = {"error": f"{type(e).__name__}: {e}"[:200]}
    out["hevy"] = json.loads(json.dumps(h, default=str))
    if h.get("skipped"):
        out["where"] = (f"Saved for the week of {p['week_start']:%b %-d}. It reaches Hevy once that week is approved "
                        "on Today.")
    elif h.get("error"):
        out["where"] = "Saved. Hevy didn't answer, so the routines update at the next sync."
    elif h.get("week") and str(h["week"]) != str(p["week_start"]):
        out["where"] = (f"Saved for the week of {p['week_start']:%b %-d}; Hevy gets it when that week is programmed.")
    else:
        out["where"] = "Saved and sent to your Hevy routines: open Hevy → Workout to see it."
    return out


def cancel(conn, proposal_id) -> bool:
    r = conn.execute("""update lift_change_proposals set status = 'cancelled', decided_at = now()
                        where id = %s and status = 'pending' returning id""", (_id(proposal_id),)).fetchone()
    conn.commit()
    return bool(r)


def week_lifts(conn, ws: date) -> dict:
    """The week's lifting as the chat sees it (after any confirmed chat changes)."""
    from app import strength
    plan = strength.for_week(conn, _monday(ws))
    return {"week_start": plan.week_start, "deload": plan.deload, "flags": plan.flags,
            "days": {d: [{"exercise": r.exercise, "sets": r.sets, "reps": r.reps, "load_lb": r.load_lb,
                          "rpe": r.rpe, "backoff": r.backoff, "optional": r.optional, "why": r.note,
                          "last_week": r.last} for r in recs] for d, recs in plan.days.items()}}
