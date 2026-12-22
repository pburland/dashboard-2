"""Lift check-ins propose a change instead of easing automatically (Patrick, Dec 22 2026:
"if I write a workout ... as being to have pain or was too difficult, then maybe you can
propose a change").

A strength check-in with pain, "felt bad" or RPE 10 does not put the next days under
caution (runs, rides and swims still do). It proposes 10% lighter on every lift of that
session the next week. The proposal shows on Today with Apply / Keep the plan; only an
applied one changes the weights (app/strength.py reads it).
"""
from __future__ import annotations

from datetime import date, timedelta

FACTOR = 0.9
TOO_HARD_RPE = 10
SESSIONS = ("full-body", "upper", "push", "pull", "legs")


def session_of(title: str | None) -> str:
    t = (title or "").lower()
    return next((s for s in SESSIONS if s in t), "session")


def too_hard(rpe: int | None, felt: str | None, pain: bool) -> bool:
    return bool(pain) or felt == "bad" or (rpe is not None and rpe >= TOO_HARD_RPE)


def _why(rpe, felt, pain, pain_detail) -> str:
    if pain:
        return f"{pain_detail} pain" if pain_detail else "pain"
    if felt == "bad":
        return "felt bad"
    return f"RPE {rpe}"


def propose(conn, check_in: dict, title: str, on: date) -> str | None:
    """Store (or refresh) the proposal for a lift check-in. Returns the sentence to show."""
    if not too_hard(check_in["rpe"], check_in["felt"], check_in["pain"]):
        conn.execute("delete from lift_adjustments where check_in_id = %s and status = 'pending'", (check_in["id"],))
        return None
    sess = session_of(title)
    ws = on - timedelta(days=on.weekday()) + timedelta(days=7)
    why = _why(check_in["rpe"], check_in["felt"], check_in["pain"], check_in.get("pain_detail"))
    reason = f"{title or 'Lifting'} on {on:%a %b %-d}: {why}"
    conn.execute("""insert into lift_adjustments (check_in_id, session, week_start, factor, reason)
                    values (%s, %s, %s, %s, %s)
                    on conflict (check_in_id) do update set session = excluded.session, week_start = excluded.week_start,
                      reason = excluded.reason, status = 'pending', decided_at = null""",
                 (check_in["id"], sess, ws, FACTOR, reason))
    return (f"Lifting isn't eased automatically. Proposed: {int(round((1 - FACTOR) * 100))}% lighter on "
            f"{sess} the week of {ws:%b %-d}. Apply it or keep the plan on Today.")


def pending(conn) -> list[dict]:
    return conn.execute("""select id, session, week_start, factor, reason from lift_adjustments
                           where status = 'pending' order by created_at""").fetchall()


def decide(conn, adj_id: int, apply: bool) -> dict | None:
    r = conn.execute("""update lift_adjustments set status = %s, decided_at = now()
                        where id = %s and status = 'pending' returning *""",
                     ("applied" if apply else "dismissed", adj_id)).fetchone()
    conn.commit()
    return r


def applied(conn, ws: date) -> dict[str, float]:
    """session -> load factor for the week starting ``ws`` (the lowest if several)."""
    out: dict[str, float] = {}
    for r in conn.execute("select session, factor from lift_adjustments where status = 'applied' and week_start = %s",
                          (ws,)).fetchall():
        out[r["session"]] = min(out.get(r["session"], 1.0), float(r["factor"]))
    return out
