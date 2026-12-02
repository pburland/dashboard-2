"""B race decided: IRONMAN 70.3 Pennsylvania Happy Valley, May 23 2027 (Dec 2 2026)."""
from datetime import date

import pytest

from app import strength
from app.planning import generator, season
from tests.test_ingest import _fresh_db, needs_db


@pytest.fixture(scope="module")
def spring(request):
    mp = pytest.MonkeyPatch()
    with _fresh_db(mp, None) as c:
        c.execute("update health_episodes set closed_on = '2026-12-20' where closed_on is null")
        generator.generate(c, date(2027, 2, 1), weeks=3, today=date(2027, 2, 1), use_calendar=False)
        generator.generate(c, date(2027, 3, 29), weeks=9, today=date(2027, 3, 29), use_calendar=False)
        rows = c.execute("""select plan_date, sport, title, duration_min, distance_mi, max_zone, structure
                            from planned_workouts where plan_date >= '2027-02-01' and status = 'planned'
                            order by plan_date, id""").fetchall()
    mp.undo()
    return rows


def _lib(rows, tag):
    return [r for r in rows if (r["structure"] or {}).get("library") == tag]


@needs_db
def test_climbing_work_replaces_the_flat_build(spring):
    climbs = _lib(spring, "climb")
    titles = {r["title"] for r in climbs}
    assert {"Torque climbs (low cadence)", "Climbing intervals", "Centre Hall repeats"} <= titles
    assert all(r["sport"] == "bike" and r["plan_date"].weekday() == 2 for r in climbs)
    torque = next(r for r in climbs if r["title"].startswith("Torque"))
    assert torque["plan_date"] < date(2027, 3, 29) and "55-65 rpm" in " ".join(torque["structure"]["steps"])
    ch = next(r for r in climbs if r["title"] == "Centre Hall repeats")
    assert ch["plan_date"] >= date(2027, 4, 19) and "% of FTP" in " ".join(ch["structure"]["steps"])  # power first
    assert not any(r["title"] == "Bike threshold" for r in spring if date(2027, 3, 29) <= r["plan_date"] <= date(2027, 5, 9))
    rec = [r for r in climbs if r["title"] == "Short climbs (recovery week)"]
    assert rec and all(r["duration_min"] == 50 for r in rec)                  # recovery weeks stay light


@needs_db
def test_race_simulation_and_two_lake_swims(spring):
    sim = _lib(spring, "race_sim_703")
    assert [(r["plan_date"], r["sport"]) for r in sim] == [(date(2027, 5, 8), "bike"), (date(2027, 5, 8), "run")]
    assert sim[0]["duration_min"] >= 180 and sim[1]["distance_mi"] == 4.0
    ow = [r["plan_date"] for r in _lib(spring, "open_water") if r["plan_date"] <= date(2027, 5, 30)]
    assert len(ow) == 2 and all(date(2027, 4, 26) <= d <= date(2027, 5, 9) for d in ow)
    assert "Wetsuit" in " ".join(_lib(spring, "open_water")[0]["structure"]["steps"])


@needs_db
def test_max_strength_block(spring):
    assert season.strength_mode(date(2027, 2, 15)) == "max"
    feb = [r for r in spring if r["sport"] == "strength" and r["plan_date"] < date(2027, 2, 22)]
    assert feb and all("max strength" in r["title"] for r in feb)


def test_max_strength_lifts():
    class C:      # no history: the routine shape alone
        def execute(self, *a):
            return self

        def fetchall(self):
            return []
    p = strength.recommend(C(), date(2027, 2, 8), phase_kind="base", mode="max")
    bench = p.days["Push (Tue)"][0]
    assert bench.reps == "4" and bench.backoff[1] == 4 and p.mode == "max"
    incline = p.days["Push (Tue)"][1]
    assert incline.sets == 2                                                  # 3 x 0.7 -> 2


@needs_db
def test_trip_heat_and_season_page(monkeypatch):
    with _fresh_db(pytest.MonkeyPatch(), None) as c:
        from app.analysis import heat_exposure
        from app.health import travel_fatigue
        from app import today as view
        assert "travel day" in travel_fatigue.reason_for(c, date(2027, 5, 21))        # Thu drive -> easy Fri
        assert "travel day" in travel_fatigue.reason_for(c, date(2027, 5, 26))        # Tue drive home
        assert "3-4 times" in heat_exposure.sauna_advice(c, date(2027, 5, 12), date(2027, 5, 23), always=True, days=14)
        assert heat_exposure.sauna_advice(c, date(2027, 5, 22), date(2027, 5, 23), always=True, days=14) is None
        s = view.season(c, date(2026, 12, 2))
        names = [r["name"] for r in s["races"]]
        assert "IRONMAN 70.3 Pennsylvania Happy Valley" in names and not any("Texas" in n or "Puerto" in n for n in names)
        assert s["undecided"] is None and "no longer collides" in s["cotopaxi"]["rule"]
        titles = [r["title"] for r in view.reminders(c, date(2026, 12, 2), days=400)]
        assert {"Happy Valley: register", "Happy Valley: book lodging in State College", "Check your bike gearing",
                "Sign up for ROUVY", "Happy Valley race morning: shuttle T2 -> T1"} <= set(titles)
        due = {r["title"]: r["due_on"] for r in view.reminders(c, date(2026, 12, 2), days=400)}
        assert due["Power meter pedals"] == date(2027, 2, 15) and due["Swimskin"] == date(2027, 4, 15)
