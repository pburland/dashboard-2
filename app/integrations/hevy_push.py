"""This week's lifting -> Patrick's Hevy routines (Dec 1 2026: "are lifting workouts
being programmed into Hevy?").

Each week the app rewrites three Hevy routines with that week's planned strength
sessions, in date order: the exercises (the hypertrophy routine, any approved
accessory swaps, neck work), every set with its target weight (converted to kg for
Hevy's API; Hevy shows his own unit), rep ranges, rest times, and each exercise's
form cue and push line from the lifting card. The weights are the same ones the
card shows, set from last week's Hevy log.

  routines   the three "Push / Pull / Legs — Ironman 26–27" routines he made in
             Hevy, found by name the first time (else three new ones); their ids are
             kept in profile.user_prefs.hevy_routines, never in the code.
  weeks      only approved weeks, like Garmin: this week, or on Sunday the coming
             week once he approves it. A week with fewer sessions marks the spare
             routine "Not this week".
  writes     only when something changed (a fingerprint); a Hevy error never
             blocks the morning sync or the approval.
Settings: profile.user_prefs.hevy_push = {"enabled": false} turns it off.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, timedelta

from psycopg.types.json import Jsonb

log = logging.getLogger("training.hevy_push")

LB_PER_KG = 2.2046226218
SLOTS = 3
FIND = ("Push — Ironman", "Pull — Ironman", "Legs — Ironman")       # his routines, by title
REST = {"top": 180, "volume": 120, "neck": 60}
COMPOUND = ("Press", "Row", "Pull Up", "Chin Up", "Pulldown", "Deadlift", "Leg Press", "Hack Squat", "Squat")


def _prefs(conn) -> dict:
    return (conn.execute("select user_prefs from profile where id = 1").fetchone() or {}).get("user_prefs") or {}


def _save(conn, key: str, value) -> None:
    conn.execute("update profile set user_prefs = coalesce(user_prefs, '{}'::jsonb) || jsonb_build_object(%s::text, %s::jsonb) "
                 "where id = 1", (key, Jsonb(value)))


def kg(lb: float | None) -> float | None:
    return None if lb is None else round(lb / LB_PER_KG, 3)


def templates(conn, api, need: set[str]) -> dict[str, str]:
    """Exercise title -> Hevy template id (cached in prefs; refreshed when a title is missing)."""
    cache = dict(_prefs(conn).get("hevy_templates") or {})
    if need - set(cache):
        page, pages = 1, 1
        while page <= pages:
            d = api.get("/exercise_templates", page=page, pageSize=100)
            pages = int(d.get("page_count") or 1)
            for t in d.get("exercise_templates") or []:
                cache[t["title"]] = t["id"]
            page += 1
        _save(conn, "hevy_templates", cache)
    return cache


def _rest(r) -> int:
    if r.role in REST:
        return REST[r.role]
    return 90 if any(w in r.exercise for w in COMPOUND) else 75


def _sets(r) -> list[dict]:
    reps = str(r.reps)
    rng = [int(x) for x in reps.split("-")] if "-" in reps else None
    one = {"type": "normal", "weight_kg": kg(r.load_lb)}
    if rng:
        one["rep_range"] = {"start": rng[0], "end": rng[1]}
    else:
        one["reps"] = int(reps)
    out = [dict(one) for _ in range(max(1, r.sets))]
    if r.backoff:
        n, br, w = r.backoff
        out += [{"type": "normal", "weight_kg": kg(w), "reps": int(br)} for _ in range(n)]
    return out


def routine(day: date, title: str, recs: list, coach: dict, ids: dict[str, str]) -> tuple[dict, list[str]]:
    """The Hevy routine body for one session, and exercises Hevy has no template for."""
    by_ex = {c["exercise"]: c for c in coach.get("lifts", [])}
    exercises, missing = [], []
    for r in recs:
        name = r.exercise.replace(" (volume)", "")
        tid = ids.get(name)
        if not tid:
            missing.append(name)
            continue
        c = by_ex.get(r.exercise) or {}
        notes = " ".join(x for x in (c.get("plates") and f"Plates: {c['plates']}", c.get("push"),
                                     c.get("cue") and f"How: {c['cue']}") if x)[:480]
        exercises.append({"exercise_template_id": tid, "superset_id": None, "rest_seconds": _rest(r),
                          "notes": notes, "sets": _sets(r)})
    name = title.replace("Strength: ", "")
    body = {"title": f"{day:%a %b %-d} · {name}"[:100], "notes": (coach.get("header", "") +
            " Weights set by the training app from last week's Hevy log.")[:500], "exercises": exercises}
    return body, missing


def target_week(conn, today: date) -> date | None:
    """The approved week to program: on Sunday the coming week if approved, else this week."""
    from app import approval
    ws = approval.week_of(today)
    candidates = ([ws + timedelta(days=7)] if today.weekday() == 6 else []) + [ws]
    for w in candidates:
        if approval.approved(conn, w):
            return w
    return None


def _find_slots(conn, api) -> list[str]:
    saved = _prefs(conn).get("hevy_routines") or []
    if len(saved) >= SLOTS:
        return saved[:SLOTS]
    found: dict[str, str] = {}
    page, pages = 1, 1
    while page <= pages:
        d = api.get("/routines", page=page, pageSize=10)
        pages = int(d.get("page_count") or 1)
        for r in d.get("routines") or []:
            for f in FIND:
                if r["title"].startswith(f) and f not in found:
                    found[f] = r["id"]
        page += 1
    ids = [found[f] for f in FIND if f in found]
    _save(conn, "hevy_routines", ids)
    return ids


def sync(conn, today: date, api=None, force: bool = False) -> dict:
    """Write the week's lifting into the Hevy routines (if approved and changed)."""
    from app import lift_coach, strength
    if not (_prefs(conn).get("hevy_push") or {}).get("enabled", True):
        return {"skipped": "turned off"}
    ws = target_week(conn, today)
    if ws is None:
        return {"skipped": "no approved week to program yet"}
    sessions = conn.execute(
        """select plan_date, title from planned_workouts where sport = 'strength' and status in ('planned', 'done')
           and plan_date between %s and %s order by plan_date, id""", (ws, ws + timedelta(days=6))).fetchall()
    sessions = [s for s in sessions if "bodyweight" not in s["title"].lower() and "mobility" not in s["title"].lower()]
    plan = strength.for_week(conn, ws)
    goals = strength.lift_checkpoints(conn)
    if api is None:
        from app.integrations import hevy as api
    planned = []
    for s in sessions[:SLOTS]:
        recs = strength.session_recs(plan, s["title"])
        coach = lift_coach.card(plan, recs, health_ok=strength._health_ok(conn, s["plan_date"]), checkpoints=goals)
        planned.append((s, recs, coach))
    need = {r.exercise.replace(" (volume)", "") for _, recs, _ in planned for r in recs}
    ids = templates(conn, api, need)
    bodies, missing = [], set()
    for s, recs, coach in planned:
        body, miss = routine(s["plan_date"], s["title"], recs, coach, ids)
        missing |= set(miss)
        if body["exercises"]:
            bodies.append(body)
    fp = hashlib.sha1(json.dumps([str(ws), bodies], sort_keys=True, default=str).encode()).hexdigest()[:16]
    if not force and _prefs(conn).get("hevy_push_fp") == fp:
        return {"unchanged": len(bodies), "week": ws}
    slots = _find_slots(conn, api)
    out = {"week": ws, "updated": [], "created": [], "spare": [], "missing_templates": sorted(missing)}
    for i, body in enumerate(bodies):
        if i < len(slots):
            api.put(f"/routines/{slots[i]}", {"routine": body})
            out["updated"].append(body["title"])
        else:
            made = api.post("/routines", {"routine": body | {"folder_id": None}})
            r = made.get("routine")
            rid = (r[0] if isinstance(r, list) else r or {}).get("id")
            if rid:
                slots.append(rid)
            out["created"].append(body["title"])
    for rid in slots[len(bodies):]:                    # spare routine this week
        cur = api.get(f"/routines/{rid}").get("routine")
        cur = cur[0] if isinstance(cur, list) else cur
        if cur and not cur.get("title", "").startswith("Not this week"):
            ex = [{"exercise_template_id": e["exercise_template_id"], "superset_id": e.get("superset_id"),
                   "rest_seconds": e.get("rest_seconds"), "notes": e.get("notes") or "",
                   "sets": [{k: v for k, v in st.items() if k in ("type", "weight_kg", "reps", "rep_range")}
                            for st in e.get("sets") or []]} for e in cur.get("exercises") or []]
            api.put(f"/routines/{rid}", {"routine": {"title": f"Not this week · {cur['title']}"[:100],
                                                     "notes": cur.get("notes") or "", "exercises": ex}})
            out["spare"].append(rid)
    _save(conn, "hevy_routines", slots)
    _save(conn, "hevy_push_fp", fp)
    conn.commit()
    return out
