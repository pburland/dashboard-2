"""Weekly body-weight check and calorie correction (app/bodycomp.py)."""
from datetime import date, timedelta

import pytest

from app import bodycomp, nutrition
from tests.test_ingest import _fresh_db, needs_db


@pytest.fixture
def conn(monkeypatch):
    """The deficit-block plan as it stood before the muscle goal (seeds through 025)."""
    with _fresh_db(monkeypatch, "025_chattanooga_a_race.sql") as c:
        yield c


@pytest.fixture
def conn_now(monkeypatch):
    with _fresh_db(monkeypatch, None) as c:
        yield c


def _weigh(conn, start, lbs):
    for i, lb in enumerate(lbs):
        conn.execute("insert into body_metrics (day, weight_lb, source) values (%s, %s, 'hevy') "
                     "on conflict (day) do update set weight_lb = excluded.weight_lb", (start + timedelta(days=i), lb))


def _adjust(conn):
    t = conn.execute("select target from goals where name = 'Daily targets'").fetchone()["target"]
    return t["nutrition_plan"].get("kcal_adjust", 0)


@needs_db
def test_too_fast_loss_adds_calories_once(conn):
    # Base deficit 1 starts Nov 30; week 3 starts Dec 14. Two weeks of ~1.5 lb/wk loss (target ~0.8).
    _weigh(conn, date(2026, 11, 30), [159.0] * 7)
    _weigh(conn, date(2026, 12, 7), [157.5] * 7)
    _weigh(conn, date(2026, 12, 14), [156.0] * 7)
    c = bodycomp.check(conn, date(2026, 12, 14))
    assert c["adjust"] == 175 and _adjust(conn) == 175 and "0.7%" in c["why"]
    again = bodycomp.check(conn, date(2026, 12, 14))       # report re-run: no double count
    assert again["adjust"] == 0 and _adjust(conn) == 175
    plan = conn.execute("select target from goals where name = 'Daily targets'").fetchone()["target"]["nutrition_plan"]
    t = nutrition.targets(1958, 156, [], health="clear", phase_kind="base", deficit_goal=True,
                          day=date(2026, 12, 15), plan=plan, ffm_kg=58.3)
    assert any("weekly weight check" in w for w in t["why"])


@needs_db
def test_early_block_weeks_and_missing_data_change_nothing(conn):
    assert "Not enough weigh-ins" in bodycomp.check(conn, date(2026, 12, 7))["why"]
    _weigh(conn, date(2026, 11, 30), [159.0] * 7)
    _weigh(conn, date(2026, 12, 7), [156.0] * 7)          # big early drop: water
    c = bodycomp.check(conn, date(2026, 12, 7))
    assert c["adjust"] == 0 and "Week 2" in c["why"] and _adjust(conn) == 0
    assert "7-day average 156" in bodycomp.markdown(c)


@needs_db
def test_surplus_block_trims_when_gaining_too_fast(conn_now):
    # Muscle block 1 from Dec 14: +0.8 then +0.8 lb a week -> surplus cut by 150, once.
    _weigh(conn_now, date(2026, 12, 14), [150.0] * 7)
    _weigh(conn_now, date(2026, 12, 21), [150.8] * 7)
    _weigh(conn_now, date(2026, 12, 28), [151.6] * 7)
    c = bodycomp.check(conn_now, date(2026, 12, 28))
    assert c["adjust"] == -150 and "surplus cut by 150" in c["why"]
    assert bodycomp.check(conn_now, date(2026, 12, 28))["adjust"] == 0          # re-run: no double cut
    plan = conn_now.execute("select target from goals where name = 'Daily targets'").fetchone()["target"]["nutrition_plan"]
    assert plan["surplus_cut"] == {"muscle block 1": 150} and _adjust(conn_now) == 0
    t = nutrition.targets(1850, 151.6, [{"sport": "strength", "duration_min": 60}], health="clear",
                          phase_kind="base", deficit_goal=True, day=date(2026, 12, 29), plan=plan)
    assert any("+200 for muscle gain" in w for w in t["why"])
    # Gaining slowly is fine.
    _weigh(conn_now, date(2027, 1, 4), [151.8] * 7)
    assert bodycomp.check(conn_now, date(2027, 1, 4))["adjust"] == 0
