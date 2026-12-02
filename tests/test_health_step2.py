"""Step 2 of the Chattanooga rebuild: heat illness, downhill / shin load, the watch's end,
Cotopaxi timing, reminders (Nov 30 2026)."""
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.analysis import heat, shin_load
from app.health import heat_illness, watch
from app.planning import season
from tests.test_checkins import _session, conn  # noqa: F401  (fixture)
from tests.test_ingest import needs_db

D = date(2027, 7, 12)            # a summer Monday
TZ = ZoneInfo("America/New_York")


@needs_db
def test_heat_symptoms_check_in_blocks_48h_and_lowers_limits(conn):  # noqa: F811
    from app import checkins
    pid = _session(conn, D, sport="run")
    r = checkins.submit(conn, planned_workout_id=pid, rpe=6, felt="fine", heat_symptoms=True)
    assert any("Heat symptoms" in e for e in r["effects"])
    assert "Heat illness" in checkins.reason_for(conn, D + timedelta(days=2))
    assert checkins.reason_for(conn, D + timedelta(days=3)) is None                 # 48 h then free
    assert heat_illness.lowered(conn, D + timedelta(days=60))                       # rest of the season
    assert not heat_illness.lowered(conn, D + timedelta(days=301))
    hours = [heat.HourlyWeather(datetime(2027, 7, 20, h, tzinfo=TZ), 86.0, 50.0) for h in range(5, 12)]
    start = datetime(2027, 7, 20, 7, tzinfo=TZ)
    normal = heat.go_no_go(hours, start, 45, "easy")
    lowered = heat.go_no_go(hours, start, 45, "easy", after_heat_illness=True)
    assert normal.data["caution_f"] - lowered.data["caution_f"] == 5


@needs_db
def test_morning_signals_after_a_hot_session_record_a_heat_illness(conn):  # noqa: F811
    conn.execute("update profile set resting_hr_baseline = 50 where id = 1")
    conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, duration_s)
                    values ('manual', 'hot', %s, %s, 'run', 3600)""", (datetime(2027, 7, 11, 14, 0), date(2027, 7, 11)))
    conn.execute("insert into recovery (day, resting_hr, temp_deviation_c) values (%s, 58, 0.7)", (D,))
    hours = [heat.HourlyWeather(datetime(2027, 7, 11, h, tzinfo=TZ), 92.0, 55.0) for h in range(10, 18)]
    detail = heat_illness.detect(conn, D, hours)
    assert detail and "resting HR 58" in detail
    assert heat_illness.detect(conn, D, hours) is None                              # recorded once
    assert heat_illness.reason_for(conn, D + timedelta(days=1))


@needs_db
def test_downhill_cap_and_shin_guardrail(conn):  # noqa: F811
    def run(d, mi, down):
        conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, distance_m,
                        duration_s, raw) values ('manual', %s, %s, %s, 'run', %s, 3000, %s::jsonb)""",
                     (f"r{d}", d, d, mi * 1609.344, json.dumps({"elevationLoss": down})))
    for k in (1, 2, 3):
        run(D - timedelta(weeks=k), 15, 150)
    run(D, 10, 120)
    c = shin_load.check(conn, D)
    assert c["cap_m"] == 200 and c["descent_m"] == 120 and not c["flags"]           # floor cap; fine
    run(D + timedelta(days=2), 8, 150)
    c = shin_load.check(conn, D + timedelta(days=2))
    kinds = {f.kind for f in c["flags"]}
    assert kinds == {"downhill_load", "shin_load"} and c["descent_m"] == 270
    from app.ingest import evaluate
    out = evaluate.health_checks(conn, D + timedelta(days=2), [])
    assert set(out["shin"]) == {"downhill_load", "shin_load"}


@needs_db
def test_watch_ends_after_the_70_3_recovery_week(conn):  # noqa: F811
    assert watch.ends_on(conn) == date(2027, 5, 30)             # through the Happy Valley recovery week
    conn.execute("update health_episodes set closed_on = '2026-12-20' where closed_on is null")
    assert watch.load(conn, date(2027, 6, 1)).notes == ()


def test_cotopaxi_rule():
    assert season.cotopaxi_fit(date(2027, 2, 28), date(2027, 3, 8))["texas"] is True
    assert season.cotopaxi_fit(date(2027, 2, 28), date(2027, 3, 8))["pr"] is False
    late = season.cotopaxi_fit(date(2027, 3, 25), date(2027, 4, 2))
    assert late["pr"] and not late["texas"]
    mid = season.cotopaxi_fit(date(2027, 3, 12), date(2027, 3, 20))
    assert not mid["pr"] and not mid["texas"] and "Neither" in mid["text"]


@needs_db
def test_reminders_on_today_and_season(conn):  # noqa: F811
    from app import today as view
    soon = view.reminders(conn, date(2027, 1, 5))
    assert "Doctor's OK for Cotopaxi" in [r["title"] for r in soon]
    assert "Happy Valley: register" in [r["title"] for r in soon]
    titles = [r["title"] for r in view.reminders(conn, date(2026, 12, 1), days=400)]
    assert {"Doctor's OK for Cotopaxi", "Bike fit", "Pick an open-water swim spot", "Power meter pedals",
            "Tri suit", "Swimskin"} <= set(titles)
    assert "Race week: bike check-in and gear bags" in titles                    # race-week checklist (step 4)
    conn.execute("update reminders set done_on = '2027-01-06' where title = 'Doctor''s OK for Cotopaxi'")
    assert "Doctor's OK for Cotopaxi" not in [r["title"] for r in view.reminders(conn, date(2027, 1, 7))]
    s = view.season(conn, date(2026, 12, 1))
    assert s["cotopaxi"]["verdict"] is None and "no longer collides" in s["cotopaxi"]["rule"]


@needs_db
def test_heat_exposure_and_last_three_weeks_sauna_advice(conn):  # noqa: F811
    from app.analysis import heat_exposure
    race = date(2027, 9, 26)
    day = date(2027, 9, 10)
    hours = [heat.HourlyWeather(datetime(2027, 9, 9, h, tzinfo=TZ), 84.0, 60.0) for h in range(5, 20)]
    conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, duration_s, raw)
                    values ('manual', 'out', %s, %s, 'run', 3000, '{"activityType": {"typeKey": "running"}}'),
                           ('manual', 'in', %s, %s, 'bike', 3600, '{"activityType": {"typeKey": "indoor_cycling"}}')""",
                 (datetime(2027, 9, 9, 7), date(2027, 9, 9), datetime(2027, 9, 9, 18), date(2027, 9, 9)))
    assert heat_exposure.record_yesterday(conn, day, hours) == 1                    # the KICKR ride doesn't count
    s = heat_exposure.status(conn, day)
    assert s["hot_sessions_14d"] == 1 and not s["acclimated"]
    assert "sauna" in heat_exposure.sauna_advice(conn, day, race)
    assert heat_exposure.sauna_advice(conn, date(2027, 8, 20), race) is None        # only the last 3 weeks
