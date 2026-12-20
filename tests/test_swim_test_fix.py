"""Swim test reading (Dec 20 2026): swim laps come in, miscounted lengths are caught, Dec 18/19 hand fixes."""
from datetime import date
from pathlib import Path

from app import fitness_tests as ft
from app.ingest import garmin as g
from app.periodization import zones
from tests.test_checkins import conn  # noqa: F401  (fixture)
from tests.test_ingest import needs_db


def lap(i, dist, secs):
    return {"lap_index": i, "distance_m": dist, "duration_s": secs, "avg_hr": 150, "max_hr": None, "avg_power_w": None}


def test_swim_laps_are_downloaded_but_get_no_decoupling():
    assert "swim" in g.LAP_SPORTS
    act = {"sport": "swim", "duration_s": 4000}
    assert g.activity_decoupling(act, [lap(i, 100, 120) for i in range(10)]) is None


def test_dec18_laps_read_as_a_miscounted_400():
    laps = [lap(1, 297.18, 374), lap(2, 0, 31.5), lap(9, 365.76, 397.975), lap(10, 0, 300.8),
            lap(11, 182.88, 218.531), lap(13, 91.44, 106.1), lap(21, 205.74, 238.6)]
    r = ft.swim_result(laps)
    assert r["method"] == "400 + 200 (CSS)" and r["css_s_per_100"] == 89.7       # 1:30 would be far too fast
    why = ft.invalid_reason("swim_css", r, None, None)
    assert "faster than the 200" in why and "miscounted" in why


def test_believable_swim_tests_still_count():
    ok = ft.swim_result([lap(0, 365.76, 440), lap(1, 182.88, 210)])
    assert ft.invalid_reason("swim_css", ok, None, None) is None
    friel = ft.swim_result([lap(0, 914.4, 1250)])
    assert ft.invalid_reason("swim_css", friel, None, None) is None


def test_missing_laps_message_names_the_400_and_200():
    why = ft.invalid_reason("swim_css", None, None, None)
    assert "400" in why and "200" in why


@needs_db
def test_seed_035_sets_swim_pace_and_keeps_old_run_zones(conn):  # noqa: F811
    pid = conn.execute("""insert into planned_workouts (plan_date, sport, title, duration_min, status, source, structure)
                          values ('2026-12-18', 'swim', 'Swim test: CSS 400 + 200', 45, 'done', 'generator',
                                  '{"gen_key": "swim:test#1"}') returning id""").fetchone()["id"]
    conn.execute("""insert into fitness_tests (kind, test_date, planned_workout_id, source, result, status, reason)
                    values ('swim_css', '2026-12-18', %s, 'auto', '{}', 'invalid', 'no laps')""", (pid,))
    conn.execute("""insert into fitness_tests (kind, test_date, source, result, status)
                    values ('run_lthr', '2026-12-19', 'auto', '{"lthr": 149}', 'pending')""")
    conn.execute("""insert into plan_events (event_date, sport, kind, title, duration_min, zone, notes)
                    values ('2026-12-25', 'swim', 'test', 'Swim test', 45, 'Z4', 'Re-test')""")
    conn.execute(Path("db/seed/035_swim_run_tests_dec18.sql").read_text())
    rows = conn.execute("select * from fitness_tests where kind = 'swim_css'").fetchall()
    assert len(rows) == 1 and rows[0]["status"] == "applied" and rows[0]["result"]["css_s_per_100"] == 118
    assert conn.execute("select status from fitness_tests where kind = 'run_lthr'").fetchone()["status"] == "rejected"
    assert not conn.execute("select 1 from plan_events where event_date = '2026-12-25'").fetchone()
    cur = zones.refresh(conn)
    assert cur["swim_css"]["result"]["css_s_per_100"] == 118 and "run_lthr" not in cur
    assert date(2026, 12, 18) == rows[0]["test_date"]


@needs_db
def test_seed_036_books_the_run_retest(conn):  # noqa: F811
    conn.execute(Path("db/seed/036_run_retest_dec29.sql").read_text())
    e = conn.execute("select * from plan_events where event_date = '2026-12-29' and sport = 'run'").fetchone()
    assert e["kind"] == "test" and e["zone"] == "Z4" and "Re-test" in e["notes"]
