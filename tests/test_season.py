"""The Chattanooga season as code: periods, templates, calories, lifting (Nov 30 2026)."""
from datetime import date, timedelta
from pathlib import Path

from app import nutrition, strength
from app.planning import season
from tests.test_ingest import needs_db, conn_now  # noqa: F401  (fixture)

SEED = Path(__file__).resolve().parent.parent / "db" / "seed" / "026_chattanooga_season.sql"


def test_every_version_tiles_the_season_without_gaps():
    for v in season.VERSIONS:
        ps = season.phases(v)
        assert ps[0]["start"] == date(2026, 12, 14) and ps[-1]["end"] == date(2027, 10, 24)
        for a, b in zip(ps, ps[1:]):
            assert b["start"] == a["end"] + timedelta(days=1), (v, a["name"], b["name"])
        for p in ps:
            assert p["start"].weekday() == 0 and p["end"].weekday() == 6, (v, p["name"])
            assert len(season.T[p["template"]]) == 7
        race = next(p for p in ps if p["name"] == "Ironman race week")
        assert race["end"] == date(2027, 9, 26)
        taper = [p for p in ps if p["start"] >= date(2027, 9, 6)][:3]
        assert [p["name"] for p in taper] == ["Ironman step-down", "Ironman taper", "Ironman race week"]
    pa, pr, tx = ({p["name"]: p for p in season.phases(v)} for v in season.VERSIONS)
    assert season.CURRENT == "pa" and set(season.ARCHIVED) == {"pr", "texas"}
    assert pa["70.3 race week"]["end"] == date(2027, 5, 23)                       # Happy Valley
    assert pa["Recovery after the 70.3"]["end"] == date(2027, 5, 30)
    assert pa["Build 1 (Ironman)"]["start"] == date(2027, 6, 21)
    assert (date(2027, 9, 26) - date(2027, 5, 23)).days == 126                     # 18 weeks between races
    assert pr["70.3 race week"]["end"] == date(2027, 3, 14) and tx["70.3 race week"]["end"] == date(2027, 4, 4)
    assert season.strength_mode(date(2027, 2, 1)) == "max" and season.strength_mode(date(2027, 4, 12)) == "hypertrophy"


def test_seeds_are_the_generated_season():
    # Seed 026 wrote the (now archived) Puerto Rico season; seed 031 writes Happy Valley's from Dec 14.
    assert "('Base 3', 'base', '2026-12-14', '2027-01-24'" in SEED.read_text()
    hv = SEED.parent / "031_happy_valley_b_race.sql"
    assert season.sql("pa", date(2026, 12, 14)) in hv.read_text()


def test_muscle_blocks_lift_three_times_and_builds_twice():
    for name in ("muscle", "build_703", "build_im"):
        n = sum(1 for st, _ in season.T[name] if st)
        assert n == (3 if name == "muscle" else 2)


def test_surplus_by_day_and_cut():
    plan = {"rmr_working_kcal": 1850, "protein_g": 160, "protein_g_heavy": 170, "protein_heavy_above_lb": 165,
            "surplus_blocks": season.calorie_blocks("pr"), "deficit_blocks": []}
    lift = [{"sport": "strength", "duration_min": 60}]
    easy = [{"sport": "bike", "duration_min": 60, "max_zone": "Z2"}]
    d = date(2026, 12, 15)
    kw = dict(health="clear", phase_kind="base", deficit_goal=True, day=d, plan=plan)
    base_l = nutrition.targets(1850, 160, lift, **(kw | {"plan": plan | {"surplus_blocks": []}}))
    t_l = nutrition.targets(1850, 160, lift, **kw)
    t_e = nutrition.targets(1850, 160, easy, **kw)
    base_e = nutrition.targets(1850, 160, easy, **(kw | {"plan": plan | {"surplus_blocks": []}}))
    assert abs(t_l["kcal"] - base_l["kcal"] - 350) <= 10 and abs(t_e["kcal"] - base_e["kcal"] - 150) <= 10
    cut = nutrition.targets(1850, 160, lift, **(kw | {"plan": plan | {"surplus_cut": {"muscle block 1": 150}}}))
    assert abs(cut["kcal"] - base_l["kcal"] - 200) <= 10
    # Maintenance in the 70.3 build; no surplus while returning.
    assert nutrition.targets(1850, 160, lift, **(kw | {"day": date(2027, 2, 2)}))["kcal"] == \
        nutrition.targets(1850, 160, lift, **(kw | {"day": date(2027, 2, 2), "plan": plan | {"surplus_blocks": []}}))["kcal"]
    assert not any("muscle" in w for w in nutrition.targets(1850, 160, lift, **(kw | {"health": "return"}))["why"])
    assert t_l["protein_g"] == 160 and nutrition.targets(1850, 166, lift, **kw)["protein_g"] == 170


def test_hypertrophy_backoffs():
    bench = strength.ROUTINE["Push (Tue)"][0]
    sets, reps, load = strength._backoff(bench, 5, 135)
    assert (sets, reps) == (3, 8) and 110 <= load <= 125


@needs_db
def test_seeded_season_and_goals(conn_now):  # noqa: F811
    ph = conn_now.execute("select name, start_date, end_date from phases where start_date >= '2026-11-24' "
                          "order by start_date").fetchall()
    assert ph[0]["name"] == "Base 2" and ph[0]["end_date"] == date(2026, 12, 13)
    assert ph[1]["name"] == "Base 3" and ph[-1]["end_date"] == date(2027, 10, 24)
    n = conn_now.execute("""select count(*) as n from phase_days d join phases p on p.id = d.phase_id
                            where p.start_date >= '2026-12-14'""").fetchone()["n"]
    assert n == 7 * (len(ph) - 1)
    t = conn_now.execute("select target from goals where name = 'Daily targets'").fetchone()["target"]["nutrition_plan"]
    assert [b["name"] for b in t["surplus_blocks"]] == ["muscle block 1", "off-season surplus"]
    assert t["surplus_blocks"][0]["to"] == "2027-02-28"                           # Option A (Dec 2 2026)
    assert t["deficit_blocks"][0]["from"] == "2028-02-01"
    goals = {r["name"]: r for r in conn_now.execute("select name, due_date, target from goals").fetchall()}
    assert goals["Bench press 185 lb"]["due_date"] == date(2027, 9, 26)
    assert goals["Squat 185 lb"]["target"]["checkpoints"][-1] == ["2027-09-26", 185]
    assert "Build muscle, then lean out" in goals
    r = conn_now.execute("select goal_time::text as g from races where name = 'IRONMAN Chattanooga'").fetchone()
    assert r["g"] == "12:35:00"


def test_lifting_labels_read_as_intended():
    from app.planning import generator
    for name in ("muscle", "build_703", "build_im", "peak_im"):
        for st, _ in season.T[name]:
            if st:
                assert generator.parse_strength(st)[0] == "heavy", st



@needs_db
def test_seeded_phases_equal_the_season_code(conn_now):  # noqa: F811
    rows = conn_now.execute("select name, kind, start_date, end_date from phases where start_date >= '2026-12-14' "
                            "order by start_date").fetchall()
    assert [(r["name"], r["kind"], r["start_date"], r["end_date"]) for r in rows] == \
        [(p["name"], p["kind"], p["start"], p["end"]) for p in season.phases("pa")]
