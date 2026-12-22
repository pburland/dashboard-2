"""Phone notifications: rules, timing and content (needs TEST_DATABASE_URL)."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from psycopg.types.json import Jsonb

from app import notify
from tests.test_ingest import _fresh_db, _history, needs_db

ET = ZoneInfo("America/New_York")
SENT: list[dict] = []


def fake_send(conn, sub, msg, contact):
    SENT.append(msg)


@pytest.fixture
def conn(monkeypatch):
    SENT.clear()
    monkeypatch.setattr("app.integrations.webpush.send", fake_send)
    with _fresh_db(monkeypatch, "018_garmin_push_on.sql") as c:
        c.execute("""insert into push_subscriptions (endpoint, keys) values ('https://web.push.apple.com/x',
                     '{"p256dh":"x","auth":"y"}')""")
        c.commit()
        yield c


def at(d, h, m=0):
    return datetime.combine(d, time(h, m), ET)


D = date(2026, 11, 30)


@needs_db
def test_quiet_hours_and_daily_limit_fold_extras(conn):
    for i in range(6):                     # queued the evening before, so the test doesn't depend on the real clock
        notify.queue(conn, "safety", f"Alert {i}", "x", dedupe=f"a{i}", not_before=at(D - timedelta(days=1), 21))
    conn.commit()
    assert notify.dispatch(conn, at(D, 22)) == []                  # quiet hours: waits
    out = notify.dispatch(conn, at(D, 7))
    assert len(out) == 4 and out[-1]["title"] == "3 training updates"     # 3 singles + 1 folded
    notify.queue(conn, "safety", "Late", "x", dedupe="late", not_before=at(D, 11))
    conn.commit()
    assert notify.dispatch(conn, at(D, 12)) == []                  # 4 already sent today
    assert notify.dispatch(conn, at(D + timedelta(days=1), 6))[0]["title"] == "Late"


@needs_db
def test_switched_off_kinds_and_duplicates_are_not_queued(conn):
    conn.execute("""update profile set notification_prefs = notification_prefs || '{"report": false}'""")
    assert not notify.queue(conn, "report", "Report", "x", dedupe="r1")
    assert notify.queue(conn, "safety", "S", "x", dedupe="s1")
    assert not notify.queue(conn, "safety", "S", "x", dedupe="s1")


@needs_db
def test_test_button_ignores_quiet_hours_but_sends_nothing_else(conn):
    notify.queue(conn, "safety", "Queued alert", "x", dedupe="q", not_before=at(D, 22))
    notify.queue(conn, "test", "Test notification", "x", not_before=at(D, 22))     # not the real clock
    conn.commit()
    out = notify.dispatch(conn, at(D, 23), only_tests=True)
    assert [m["title"] for m in out] == ["Test notification"]


@needs_db
def test_evening_workout_and_checkin_reminder(conn, monkeypatch):
    from app.planning import generator as g
    conn.execute("""update health_episodes set criteria_met = '{"physician_clearance":"2026-10-15",
                    "fever_free_48h":"2026-10-15","rhr_near_baseline_3d":"2026-10-15"}',
                    return_started_on = '2026-10-15', return_ends_on = '2026-11-04'""")
    _history(conn)
    monkeypatch.setattr("app.clock.today", lambda: D)
    g.generate(conn, D, weeks=1, today=D - timedelta(days=1), use_calendar=False)
    tue = D + timedelta(days=1)
    n = notify.evening(conn, D)
    w = conn.execute("select title, body from notifications where kind = 'workout'").fetchone()
    assert w["title"] == "Tomorrow" and "best" in w["body"]
    rem = conn.execute("select not_before, url, data from notifications where kind = 'checkin'").fetchall()
    assert n == 1 + len(rem) and rem and all(r["url"].startswith("/?checkin=") for r in rem)
    # Checked in already: the reminder is dropped when due.
    pid = rem[0]["data"]["planned_workout_id"]
    conn.execute("insert into check_ins (planned_workout_id, check_in_on, rpe, felt) values (%s, %s, 4, 'good')",
                 (pid, tue))
    conn.commit()
    # (A late evening reminder can land in quiet hours; by next morning everything is due.)
    notify.dispatch(conn, max(max(r["not_before"] for r in rem) + timedelta(minutes=1), at(tue + timedelta(days=1), 6)))
    status = conn.execute("select status from notifications where kind = 'checkin' and (data->>'planned_workout_id')::int = %s",
                          (pid,)).fetchone()["status"]
    assert status == "skipped"


@needs_db
def test_nothing_the_night_before_a_rest_or_hold_day(conn):
    assert notify.evening(conn, date(2026, 10, 5)) == 0             # mono hold
    assert not conn.execute("select 1 from notifications where kind = 'workout'").fetchone()


@needs_db
def test_clearance_nudge_on_the_day_and_every_3_days(conn):
    assert notify.clearance(conn, date(2026, 10, 14)) == 0
    assert notify.clearance(conn, date(2026, 10, 15)) == 1
    assert notify.clearance(conn, date(2026, 10, 16)) == 0
    assert notify.clearance(conn, date(2026, 10, 18)) == 1


@needs_db
def test_morning_update_only_when_something_changed(conn):
    d = date(2026, 12, 1)
    conn.execute("""update health_episodes set criteria_met = '{"physician_clearance":"2026-10-15",
                    "fever_free_48h":"2026-10-15","rhr_near_baseline_3d":"2026-10-15"}',
                    return_started_on = '2026-10-15', return_ends_on = '2026-11-04'""")
    assert notify.morning(conn, d, at(d, 0) - timedelta(hours=4)) == 0
    conn.execute("insert into recovery (day, readiness, resting_hr) values (%s, 62, 47)", (d,))
    assert notify.morning(conn, d, at(d, 0) - timedelta(hours=4)) == 1
    body = conn.execute("select title, body from notifications where dedupe_key = %s", (f"safety:{d}",)).fetchone()
    assert body["title"] == "Today: easy only" and "readiness 62" in body["body"]


@needs_db
def test_tick_runs_each_job_once_a_day(conn, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "evening", lambda c, d: calls.append(d) or 0)
    notify.tick(conn, at(D, 20, 31))
    notify.tick(conn, at(D, 20, 45))
    assert calls == [D]


@needs_db
def test_skip_marks_skipped_and_notes_illness(conn):
    from app import checkins
    pid = conn.execute("""insert into planned_workouts (plan_date, sport, title, duration_min, distance_mi, is_key,
                          is_long, structure, source) values ('2026-12-05','run','Long run',90,8,true,true,'{}','generator')
                          returning id""").fetchone()["id"]
    r = checkins.skip(conn, pid, "sick", date(2026, 12, 5))
    assert "fit it in later" in r["message"] and "illness" in r["message"]
    assert conn.execute("select status from planned_workouts where id = %s", (pid,)).fetchone()["status"] == "skipped"
    assert conn.execute("select type from weekly_notes where source = 'checkin'").fetchone()["type"] == "illness"
    with pytest.raises(ValueError):
        checkins.skip(conn, pid, None, date(2026, 12, 5))


@needs_db
def test_clearance_button_needs_all_three_and_starts_the_return(conn, monkeypatch):
    from fastapi.testclient import TestClient
    from app import db, main
    from tests.test_ingest import DB
    monkeypatch.setenv("SUPABASE_DB_URL", DB)
    monkeypatch.setenv("ADMIN_TOKEN", "t")
    monkeypatch.setattr(db, "_pool", None)
    monkeypatch.setattr(main, "_replan_in_background", lambda trigger="manual": None)
    monkeypatch.setattr("app.clock.today", lambda: date(2026, 10, 15))
    client = TestClient(main.app)
    h = {"X-Admin-Token": "t"}
    r = client.post("/api/health/clear", headers=h, json={"physician_clearance": True, "fever_free_48h": True,
                                                         "rhr_near_baseline_3d": False})
    assert r.status_code == 400
    r = client.post("/api/health/clear", headers=h, json={"physician_clearance": True, "fever_free_48h": True,
                                                         "rhr_near_baseline_3d": True})
    assert r.status_code == 200, r.text
    assert r.json()["return_ends_on"] == "2026-11-04"              # 21 days for mono
    ep = conn.execute("select return_started_on, criteria_met from health_episodes where closed_on is null").fetchone()
    assert str(ep["return_started_on"]) == "2026-10-15" and len(ep["criteria_met"]) == 3
    assert client.post("/api/health/clear", headers=h, json={"physician_clearance": True, "fever_free_48h": True,
                                                            "rhr_near_baseline_3d": True}).status_code == 409
    db._pool.close()


@needs_db
def test_today_lists_every_next_day_with_one_hold_row_and_provisional_sessions(conn):
    from app import today as view
    from app.planning import generator as g
    _history(conn)
    g.generate(conn, date(2026, 10, 12), weeks=1, today=date(2026, 10, 11), use_calendar=False)
    t = view.build(conn, date(2026, 10, 12))
    days = {d["date"]: d["sessions"] for d in t["next_days"]}
    assert list(days) == [date(2026, 10, 13), date(2026, 10, 14), date(2026, 10, 15), date(2026, 10, 16)]
    assert days[date(2026, 10, 13)] == [{"date": date(2026, 10, 13), "suppressed": True}]     # one row, not one per session
    thu = days[date(2026, 10, 15)]
    assert thu and all(not s.get("suppressed") and s["structure"].get("provisional") for s in thu)


@needs_db
def test_oura_readiness_catch_up_runs_until_scored(conn):
    from app.ingest.scheduler import readiness_due
    d = date(2026, 10, 12)
    assert not readiness_due(conn, at(d, 5, 40))                    # the 05:30 sync owns this
    assert not readiness_due(conn, at(d, 7))                         # nothing before 9:30 (Dec 22 2026)
    assert readiness_due(conn, at(d, 9, 30))                         # no row yet
    conn.execute("insert into recovery (day, resting_hr, readiness, synced_at) values (%s, 52, 64, %s)",
                 (d, at(d, 5, 31)))
    assert readiness_due(conn, at(d, 9, 35))                         # scored at 5:31: partial night, fetch again
    conn.execute("insert into sync_runs (kind, started_at) values ('oura', now())")
    assert not readiness_due(conn, at(d, 9, 40))                     # tried in the last 30 min
    conn.execute("update recovery set readiness = 81, synced_at = %s where day = %s", (at(d, 9, 41), d))
    conn.execute("delete from sync_runs")
    assert not readiness_due(conn, at(d, 10))                        # scored after 9:30: done
    assert not readiness_due(conn, at(d, 13))


@needs_db
def test_morning_signals_ignore_an_oura_score_synced_before_930(conn):
    from app.ingest import evaluate
    d = date(2026, 10, 12)
    conn.execute("insert into recovery (day, readiness, resting_hr, synced_at) values (%s, 55, 60, %s)",
                 (d, at(d, 6, 0)))
    assert evaluate.morning_signals(conn, d).readiness is None       # partial night: no CAUTION from it
    conn.execute("update recovery set synced_at = %s where day = %s", (at(d, 9, 45), d))
    assert evaluate.morning_signals(conn, d).readiness == 55


@needs_db
def test_refresh_button_syncs_once_and_reports_failures(conn, monkeypatch):
    import json as _json
    from fastapi.testclient import TestClient
    from app import db, main
    from app.ingest import runner
    from tests.test_ingest import DB
    monkeypatch.setenv("SUPABASE_DB_URL", DB)
    monkeypatch.setenv("ADMIN_TOKEN", "t")
    monkeypatch.setattr(db, "_pool", None)

    def fake_run(kind, days, **kw):
        with db.connect() as c:
            c.execute("""insert into sync_runs (kind, finished_at, ok, summary) values (%s, now(), false, %s::jsonb)""",
                      (kind, _json.dumps({"oura": {"ok": True}, "garmin": {"ok": False, "error": "x"}})))
            c.commit()
    monkeypatch.setattr(runner, "run", fake_run)
    import time as _t
    client = TestClient(main.app)
    h = {"X-Admin-Token": "t"}
    r = client.post("/api/refresh", headers=h).json()
    assert r["started"]
    for _ in range(50):                                  # the sync runs in a background thread
        st = client.get("/api/refresh/status", headers=h, params={"after": r["after"]}).json()
        if st["done"]:
            break
        _t.sleep(0.1)
    assert st == {"done": True, "ok": False, "failed": ["garmin"]}
    assert client.post("/api/refresh", headers=h).json()["started"] is False      # within 2 minutes: reuse
    db._pool.close()


# ── "How was it?" after the real activity ────────────────────────────────
def _session_and_activity(conn, d, *, start_h=18, minutes=45, with_activity=True, fallback_h=None):
    pid = conn.execute("""insert into planned_workouts (plan_date, sport, title, duration_min, structure, source)
                          values (%s, 'run', 'Easy run', 45, '{}', 'generator') returning id""", (d,)).fetchone()["id"]
    if fallback_h is not None:                  # queued the night before from the suggested time
        notify.queue(conn, "checkin", "How was it?", "Easy run: three taps", url=f"/?checkin={pid}",
                     dedupe=f"checkin:{pid}", not_before=at(d, fallback_h), data={"planned_workout_id": pid})
    aid = None
    if with_activity:
        start = at(d, start_h)
        aid = conn.execute("""insert into activities (provider, external_id, start_local, start_utc, local_date,
                              sport, title, duration_s) values ('garmin', %s, %s, %s, %s, 'run', 'Run', %s)
                              returning id""", (f"x{pid}", start.replace(tzinfo=None), start, d, minutes * 60)
                           ).fetchone()["id"]
        conn.execute("update planned_workouts set activity_id = %s, status = 'done' where id = %s", (aid, pid))
    conn.commit()
    return pid, aid


@needs_db
def test_checkin_nudge_30_min_after_the_activity_ends(conn):
    pid, _ = _session_and_activity(conn, D, start_h=18, minutes=45, fallback_h=17)
    assert notify.after_activities(conn, D, at(D, 19)) == 1
    n = conn.execute("select not_before, data from notifications where dedupe_key = %s", (f"checkin:{pid}",)).fetchone()
    assert n["not_before"] == at(D, 19, 15)                 # 18:00 + 45 min + 30 min; the 17:00 guess moved
    assert notify.after_activities(conn, D, at(D, 19, 5)) == 0       # already timed from the activity
    assert notify.dispatch(conn, at(D, 19, 10)) == []
    assert [m["title"] for m in notify.dispatch(conn, at(D, 19, 16))] == ["How was it?"]


@needs_db
def test_extra_activity_gets_a_nudge_and_checked_in_sessions_none(conn):
    aid = conn.execute("""insert into activities (provider, external_id, start_local, start_utc, local_date, sport,
                          title, duration_s) values ('garmin', 'extra', %s, %s, %s, 'bike', 'Spin', 1800) returning id""",
                       (at(D, 7).replace(tzinfo=None), at(D, 7), D)).fetchone()["id"]
    pid, _ = _session_and_activity(conn, D)
    conn.execute("insert into check_ins (planned_workout_id, check_in_on, rpe, felt) values (%s, %s, 4, 'good')", (pid, D))
    conn.commit()
    assert notify.after_activities(conn, D, at(D, 12)) == 1
    n = conn.execute("select url, not_before from notifications where kind = 'checkin'").fetchone()
    assert n["url"] == "/" and n["not_before"] == at(D, 12)         # long over: due now
    conn.execute("insert into check_ins (activity_id, check_in_on, rpe, felt) values (%s, %s, 3, 'good')", (aid, D))
    conn.commit()
    assert notify.dispatch(conn, at(D, 12, 1)) == []                # checked in from the Today card first


@needs_db
def test_fallback_waits_for_the_activity_until_evening(conn):
    pid, _ = _session_and_activity(conn, D, with_activity=False, fallback_h=17)
    assert notify.dispatch(conn, at(D, 17, 1)) == []                # no activity yet: held back
    nb = conn.execute("select status, not_before from notifications where dedupe_key = %s", (f"checkin:{pid}",)).fetchone()
    assert nb["status"] == "queued" and nb["not_before"] == at(D, 17, 31)
    assert notify.dispatch(conn, at(D, 20, 31))[0]["title"] == "How was it?"    # last call: "Didn't do it" option


@needs_db
def test_evening_activity_poll_only_while_a_session_is_open(conn):
    from app.ingest.scheduler import activity_poll_due
    sat = date(2026, 12, 5)
    pid, _ = _session_and_activity(conn, D, with_activity=False)
    assert not activity_poll_due(conn, at(D, 12))                   # weekday: after work only
    assert activity_poll_due(conn, at(D, 17))
    assert not activity_poll_due(conn, at(D, 21, 45))               # quiet hours
    conn.execute("insert into sync_runs (kind, started_at) values ('activity', %s)", (at(D, 16, 50),))
    assert not activity_poll_due(conn, at(D, 17))                   # looked 10 min ago
    assert activity_poll_due(conn, at(D, 17, 21))
    conn.execute("update planned_workouts set activity_id = (select id from activities limit 1)")
    conn.execute("update planned_workouts set status = 'done' where id = %s", (pid,))
    assert not activity_poll_due(conn, at(D, 17, 51))               # matched: stop looking
    _session_and_activity(conn, sat, with_activity=False)
    assert activity_poll_due(conn, at(sat, 8))                      # weekends from 7 AM
