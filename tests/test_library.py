"""Chattanooga workout library (step 3, Nov 30 2026)."""
from datetime import date

import pytest

from app.planning import generator, library
from tests.test_ingest import _fresh_db, needs_db


@pytest.fixture(scope="module")
def summer(request):
    """Seeds, then May and Jun 7 - Sep 5 2027 generated and written (weeks in order)."""
    mp = pytest.MonkeyPatch()
    with _fresh_db(mp, None) as c:
        c.execute("update health_episodes set closed_on = '2026-12-20' where closed_on is null")
        c.execute("""update profile set user_prefs = coalesce(user_prefs, '{}'::jsonb)
                     || '{"open_water_spot": "Lake Anna"}'::jsonb where id = 1""")
        generator.generate(c, date(2027, 5, 3), weeks=4, today=date(2027, 5, 3), use_calendar=False)
        generator.generate(c, date(2027, 6, 7), weeks=13, today=date(2027, 6, 7), use_calendar=False)
        rows = c.execute("""select plan_date, sport, title, duration_min, distance_mi, max_zone, structure
                            from planned_workouts where plan_date >= '2027-05-01' and status = 'planned'
                            order by plan_date, id""").fetchall()
    mp.undo()
    return rows


def _tagged(rows, tag):
    return [r for r in rows if (r["structure"] or {}).get("library") == tag]


def test_carbs_per_hour_ramp():
    assert [library.carbs_per_hour(date(2027, m, 15)) for m in (1, 3, 5, 7, 9)] == [60, 70, 80, 90, 90]
    assert library.carbs_per_hour(date(2026, 12, 20)) == 0


@needs_db
def test_rollers_and_hills_weekly_in_build(summer):
    rollers, hills = _tagged(summer, "rollers"), _tagged(summer, "hills")
    assert rollers and all(r["sport"] == "bike" and r["max_zone"] == "Z3" and r["duration_min"] >= 75 for r in rollers)
    assert all(r["plan_date"] >= date(2027, 6, 7) and r["plan_date"].weekday() == 2 for r in rollers)
    assert "270-330 m of climbing per hour" in " ".join(rollers[0]["structure"]["steps"])
    assert hills and all(r["max_zone"] == "Z4" and r["plan_date"] <= date(2027, 8, 22) for r in hills)
    assert "6 × 60-90 s" in " ".join(hills[0]["structure"]["steps"])
    assert hills[0]["title"] == "Hill repeats (Barton Avenue)"


@needs_db
def test_monthly_sessions(summer):
    ow = _tagged(summer, "open_water")
    assert sorted({r["plan_date"].month for r in ow}) == [5, 6, 7, 8, 9] and len(ow) == 5
    assert "Lake Anna" in ow[0]["structure"]["steps"][0]
    hilly = _tagged(summer, "hilly_long")
    assert len({r["plan_date"].month for r in hilly}) == len(hilly)            # once a month
    reh = [r for r in _tagged(summer, "rehearsal") if r["sport"] == "bike"]
    # Late June; July falls back to Jul 24 because Jul 31 is in a recovery week.
    assert [r["plan_date"] for r in reh] == [date(2027, 6, 26), date(2027, 7, 24), date(2027, 8, 28)]
    assert [r["duration_min"] >= 240 for r in reh] == [False, True, True]          # Jul + Aug: simulations
    sim_runs = [r for r in _tagged(summer, "rehearsal") if r["sport"] == "run"]
    assert [r["distance_mi"] for r in sim_runs][1:] == [5.0, 5.0]
    assert not any(r["plan_date"] - s["plan_date"] == (date(2027, 1, 2) - date(2027, 1, 1))
                   for r in hilly for s in reh)                                     # never the day after


@needs_db
def test_long_sessions_carry_the_fuel_target(summer):
    longs = [r for r in summer if r["sport"] == "bike" and r["duration_min"] >= 90]
    assert longs and all("g carbs/hour" in (r["structure"].get("fuel") or "") for r in longs)
    jul = next(r for r in longs if r["plan_date"].month == 7)
    assert jul["structure"]["fuel"].startswith("90 g")
