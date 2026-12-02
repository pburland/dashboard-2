"""Lifting card coaching, neck progression and accessory swaps (Nov 30 2026)."""
from datetime import date, timedelta

from app import approval, lift_coach as lc, strength as s
from tests.test_ingest import needs_db
from tests.test_strength import _log, conn  # noqa: F401  (fixture)

WS = date(2027, 1, 4)                     # a Base 3 (muscle block 1) week


def _wk(n):
    return WS - timedelta(weeks=n)


def test_stalled_needs_three_weeks_without_weight_or_reps():
    w = lambda *ps: [(None, [{"weight_lb": lb, "reps": r, "rpe": 8}]) for lb, r in ps]     # noqa: E731
    assert lc.stalled(w((30, 10), (30, 10), (30, 9)))
    assert not lc.stalled(w((30, 10), (30, 11), (30, 10)))
    assert not lc.stalled(w((30, 10), (35, 8), (35, 8)))
    assert not lc.stalled(w((30, 10), (30, 10)))
    assert all(lc.ALTERNATIVES[lc.ALTERNATIVES[k]] == k for k in lc.ALTERNATIVES)
    routine = {l.exercise for ls in s.ROUTINE.values() for l in ls if l.role == "acc"}
    assert routine <= set(lc.ALTERNATIVES) and routine <= set(lc.CUES)


@needs_db
def test_card_shows_last_week_and_pushes(conn):  # noqa: F811
    _log(conn, _wk(2), "Bench Press (Barbell)", [(130, 5, 8)])
    _log(conn, _wk(1), "Bench Press (Barbell)", [(135, 5, 7)])
    _log(conn, _wk(1), "Incline Bench Press (Dumbbell)", [(40, 10, 8), (40, 9, 8), (40, 9, 8)])
    p = s.recommend(conn, WS, phase_kind="base")
    bench, incline = p.days["Push (Tue)"][:2]
    assert bench.last == "135 × 5 @ RPE 7" and bench.role == "top"
    assert incline.last == "40 lb: 10, 9, 9 reps"
    assert "Bench Press (Barbell)" in p.best_last_week
    c = lc.card(p, s.session_recs(p, "Strength: Push (bench heavy, hypertrophy)"),
                checkpoints=s.lift_checkpoints(conn))
    assert c["tone"] == "drill" and "working sets" in c["header"]
    b = c["lifts"][0]
    assert "Last week: 135 × 5 @ RPE 7" in b["push"] and "Checkpoint 160 by Jan 31" in b["push"]
    assert "best ever" in b["push"] and b["rest"].startswith("3 min") and "Shoulder blades" in b["cue"]
    assert "beat 10 reps" in c["lifts"][1]["push"]
    # A deload or the comeback turns the push into control.
    p.deload = True
    assert lc.card(p, [bench])["tone"] == "calm"


@needs_db
def test_neck_once_a_week_bodyweight_then_weighted(conn):  # noqa: F811
    p = s.recommend(conn, WS, phase_kind="base")
    neck = [r for d in p.days.values() for r in d if r.role == "neck"]
    assert [r.exercise for r in neck] == ["Lying Neck Curls", "Lying Neck Extension"]
    assert all(r in p.days["Pull (Wed)"] for r in neck)
    assert neck[0].bodyweight and neck[0].rpe == 7.0
    for k in (3, 2, 1):
        _log(conn, _wk(k), "Lying Neck Curls", [(None, 20, 6), (None, 21, 6)])
    curl = s.recommend(conn, WS, phase_kind="base").days["Pull (Wed)"][-2]
    assert curl.exercise == "Lying Neck Curls (Weighted)" and curl.load_lb == 2.5
    _log(conn, _wk(0) - timedelta(days=0), "Lying Neck Curls (Weighted)", [(2.5, 20, 6), (2.5, 20, 6)])
    nxt = s.recommend(conn, WS + timedelta(days=7), phase_kind="base").days["Pull (Wed)"][-2]
    assert nxt.load_lb == 5.0 and nxt.reps == "15"
    # Not in taper or race weeks.
    assert not any(r.role == "neck" for d in s.recommend(conn, WS, phase_kind="peak").days.values() for r in d)
    # On the Pull card.
    names = [r.exercise for r in s.session_recs(s.recommend(conn, WS, phase_kind="base"), "Strength: Pull (row heavy + RDL)")]
    assert "Lying Neck Extension" in names


@needs_db
def test_stalled_accessory_swap_is_suggested_then_applied_on_approval(conn, monkeypatch):  # noqa: F811
    for k in (3, 2, 1):
        _log(conn, _wk(k), "Leg Press (Machine)", [(180, 10, 8)] * 3)
    sug = approval.lift_swaps(conn, WS)
    assert {"routine": "Leg Press (Machine)", "from": "Leg Press (Machine)", "to": "Hack Squat (Machine)",
            "reason": sug[0]["reason"]} in sug
    monkeypatch.setattr("app.integrations.garmin_push.sync", lambda c, t: {})
    r = approval.approve(conn, WS, WS - timedelta(days=1))
    assert "Leg Press (Machine) → Hack Squat (Machine)" in r["lift_swaps"]
    assert lc.current_swaps(conn) == {"Leg Press (Machine)": "Hack Squat (Machine)"}
    legs = s.for_week(conn, WS).days["Legs (Thu)"]
    assert "Hack Squat (Machine)" in [x.exercise for x in legs] and "Leg Press (Machine)" not in [x.exercise for x in legs]
    # Declining keeps the lifts.
    conn.execute("update profile set user_prefs = user_prefs - 'lift_swaps' where id = 1")
    conn.execute("delete from plan_approvals")
    assert approval.approve(conn, WS, WS - timedelta(days=1), accept_swaps=False)["lift_swaps"] == []
    assert lc.current_swaps(conn) == {}
