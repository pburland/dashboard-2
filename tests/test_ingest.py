"""Ingest: pure parsing tests, plus database tests against a real Postgres
(set TEST_DATABASE_URL to an empty database; skipped otherwise)."""
import os
from datetime import date, timedelta
from zoneinfo import ZoneInfo

import psycopg
import pytest
from psycopg.rows import dict_row

from app.ingest import evaluate, garmin as g, hevy as h, oura as o

ET = ZoneInfo("America/New_York")

# Shaped like Garmin's raw activity list and splits (camelCase).
SEP23 = {"activityId": 24474801626, "activityName": "Arlington County Running",
         "startTimeLocal": "2026-09-23 16:46:09", "startTimeGMT": "2026-09-23 20:46:09",
         "activityType": {"typeKey": "running"}, "distance": 4098.67, "duration": 1825.28,
         "movingDuration": 1815.0, "averageHR": 134.0, "maxHR": 152.0, "elevationGain": 46.0,
         "calories": 294.0}
SEP23_SPLITS = {"lapDTOs": [
    {"lapIndex": 1, "distance": 1609.34, "duration": 720.1, "averageHR": 127.0, "maxHR": 143.0},
    {"lapIndex": 2, "distance": 1609.34, "duration": 707.1, "averageHR": 138.0, "maxHR": 152.0},
    {"lapIndex": 3, "distance": 879.99, "duration": 398.1, "averageHR": 139.0, "maxHR": 147.0}]}
LONG = {"activityId": 900, "activityName": "Long", "startTimeLocal": "2026-09-26 07:05:00",
        "startTimeGMT": "2026-09-26 11:05:00", "activityType": {"typeKey": "running"},
        "distance": 6 * 1609.34, "duration": 66 * 60, "averageHR": 139.0, "maxHR": 150.0}
LONG_SPLITS = {"lapDTOs": [{"lapIndex": i + 1, "distance": 1609.34, "duration": 660,
                            "averageHR": 128 + i * 4} for i in range(6)]}   # drifts 128 -> 148
HEVY_WORKOUT = {"id": "w1", "title": "Upper", "start_time": "2026-09-24T22:10:00Z",
                "exercises": [{"title": "Bench Press (Barbell)", "exercise_template_id": "t1",
                               "sets": [{"index": 0, "type": "warmup", "weight_kg": 40, "reps": 8},
                                        {"index": 1, "type": "normal", "weight_kg": 67.5, "reps": 5, "rpe": 7}]}]}


def test_parse_activity_and_laps():
    a = g.parse_activity(SEP23)
    assert (a["external_id"], a["sport"], a["local_date"]) == ("24474801626", "run", date(2026, 9, 23))
    assert a["start_utc"].isoformat() == "2026-09-23T20:46:09+00:00"
    laps = g.parse_laps(SEP23_SPLITS)
    assert [l["avg_hr"] for l in laps] == [127.0, 138.0, 139.0]
    # snake_case payloads (as other tools present them) parse the same way
    snake = g.parse_laps({"laps": [{"lap_number": 1, "distance_meters": 1609.34,
                                    "duration_seconds": 720.1, "avg_hr_bpm": 127.0}]})
    assert snake[0]["avg_hr"] == 127.0


def test_short_run_has_no_decoupling_long_run_does():
    assert g.activity_decoupling(g.parse_activity(SEP23), g.parse_laps(SEP23_SPLITS)) is None
    d = g.activity_decoupling(g.parse_activity(LONG), g.parse_laps(LONG_SPLITS))
    assert d > 0.05


def test_sport_mapping():
    assert g.sport_of({"activityType": {"typeKey": "tennis_v2"}}) == "tennis"
    assert g.sport_of({"activityType": {"typeKey": "lap_swimming"}}) == "swim"
    assert g.sport_of({"activityType": {"typeKey": "paddleboarding"}}) == "other"


def test_hevy_sets_in_pounds_on_local_date():
    rows = h.parse_workout(HEVY_WORKOUT, ET)
    assert [r["weight_lb"] for r in rows] == [88.2, 148.8]
    assert rows[0]["performed_on"] == date(2026, 9, 24)       # 22:10Z is 6:10 PM ET


def test_oura_merge_prefers_main_sleep():
    days = o.merge_days(
        [{"day": "2026-09-24", "score": 80, "temperature_deviation": -0.11}],
        [{"day": "2026-09-24", "score": 77}],
        [{"day": "2026-09-24", "type": "sleep", "lowest_heart_rate": 70, "total_sleep_duration": 1800},
         {"day": "2026-09-24", "type": "long_sleep", "lowest_heart_rate": 52, "average_hrv": 61,
          "total_sleep_duration": 26000}])
    d = days["2026-09-24"]
    assert (d["readiness"], d["sleep_score"], d["resting_hr"], d["hrv_ms"]) == (80, 77, 52, 61)


def test_pace_parsing():
    assert evaluate.fast_end_of("10:45–11:30") == 645
    assert evaluate.fast_end_of("10:40-11:20") == 640
    assert evaluate.fast_end_of(None) is None


# ── database tests ───────────────────────────────────────────────────────
DB = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not DB, reason="TEST_DATABASE_URL not set")


class FakeGarmin:
    def __init__(self):
        self.split_calls = 0

    def get_activities_by_date(self, start, end):
        return [a for a in (SEP23, LONG) if start <= a["startTimeLocal"][:10] <= end]

    def get_activity_splits(self, aid):
        self.split_calls += 1
        return SEP23_SPLITS if str(aid) == "24474801626" else LONG_SPLITS


def _fresh_db(monkeypatch, last_seed: str | None):
    """Schema plus seeds up to ``last_seed`` (None = all of them)."""
    from scripts import migrate
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute("drop schema public cascade; create schema public")
    files = [f for f in migrate.files(seed=True)
             if last_seed is None or f.parent.name != "seed" or f.name <= last_seed]
    with psycopg.connect(DB, autocommit=True) as c:
        migrate.apply(c, files)
    monkeypatch.setattr("app.ingest.garmin.LAP_DELAY_S", 0)
    monkeypatch.setattr("app.integrations.weather.hourly_forecast", lambda *a, **k: [])   # no network
    monkeypatch.delenv("GOOGLE_CALENDAR_ICS_URL", raising=False)
    return psycopg.connect(DB, row_factory=dict_row)


@pytest.fixture
def conn(monkeypatch):
    """The plan as it stood in late September (before the mono hold)."""
    with _fresh_db(monkeypatch, "004_sixteen_mile_compromise.sql") as c:
        yield c


@pytest.fixture
def conn_hold(monkeypatch):
    """Seeds up to the Nov 2026 Garmin push: the mono hold not yet cleared in the data."""
    with _fresh_db(monkeypatch, "018_garmin_push_on.sql") as c:
        yield c


@pytest.fixture
def conn_now(monkeypatch):
    """Every seed applied: the current plan."""
    with _fresh_db(monkeypatch, None) as c:
        yield c


def _oura_rows(start: date, n: int, rhr: int, temp: float = -0.1):
    days = [(start + timedelta(days=i)).isoformat() for i in range(n)]
    return ([{"day": d, "score": 80, "temperature_deviation": temp} for d in days], [],
            [{"day": d, "type": "long_sleep", "lowest_heart_rate": rhr, "total_sleep_duration": 25000}
             for d in days])


@needs_db
def test_garmin_sync_is_idempotent_and_matches_plan(conn):
    fake = FakeGarmin()
    for _ in range(2):
        g.sync(conn, fake, date(2026, 9, 20), date(2026, 9, 26), rest_hr=52, max_hr=190)
    conn.commit()
    counts = conn.execute("select (select count(*) from activities) a, (select count(*) from laps) l").fetchone()
    assert counts == {"a": 2, "l": 9}
    assert fake.split_calls == 2            # laps fetched once per activity, not per sync
    assert evaluate.match_planned(conn, date(2026, 9, 20), date(2026, 9, 26)) == 2
    assert evaluate.match_planned(conn, date(2026, 9, 20), date(2026, 9, 26)) == 0
    evaluate.activity_flags(conn, date(2026, 9, 20))
    evaluate.activity_flags(conn, date(2026, 9, 20))
    kinds = [r["kind"] for r in conn.execute("select kind from flags order by kind").fetchall()]
    assert kinds == ["decoupling"]          # the drifting 6-miler; Sep 23 was on plan


@needs_db
def test_hevy_sync_idempotent(conn):
    pages = {1: {"page": 1, "page_count": 1, "workouts": [HEVY_WORKOUT]}}
    for _ in range(2):
        h.sync(conn, ET, fetch=lambda path, page, pageSize: pages[page])
    assert conn.execute("select count(*) n from strength_sets").fetchone()["n"] == 2


@needs_db
def test_hevy_weigh_ins_never_replace_a_scan(conn_now):
    conn = conn_now
    data = {"page": 1, "page_count": 1, "body_measurements": [
        {"date": "2026-10-20", "weight_kg": 72.1}, {"date": "2026-09-18", "weight_kg": 70.0}]}
    out = h.sync_body(conn, fetch=lambda path, page, pageSize: data)
    assert out["weigh_ins"] == 2
    rows = {r["day"].isoformat(): r for r in conn.execute("select * from body_metrics").fetchall()}
    assert rows["2026-10-20"]["weight_lb"] == 159.0 and rows["2026-10-20"]["source"] == "hevy"
    assert rows["2026-09-18"]["source"] == "dexa" and rows["2026-09-18"]["weight_lb"] == 160.0
    from app import today as view
    body = view.build(conn, date(2026, 10, 21))["body"]
    assert body["weight_lb"] == 159.0 and body["bf_pct"] == 19.4 and body["composition_day"] == date(2026, 9, 18)



def test_parse_garmin_weigh_ins_keeps_last_of_day_in_lb():
    from app.ingest import garmin as gi
    rows = gi.parse_weigh_ins({"dateWeightList": [
        {"calendarDate": "2026-12-28", "weight": 72500.0, "bodyFat": 18.2, "muscleMass": 33100, "timestampGMT": 1},
        {"calendarDate": "2026-12-28", "weight": 72100.0, "bodyFat": 18.0, "timestampGMT": 2},
        {"calendarDate": "2026-12-27", "weight": 72800.0, "bodyFat": None},
        {"calendarDate": "2026-12-26", "weight": None}]})
    by = {r["day"]: r for r in rows}
    assert set(by) == {"2026-12-28", "2026-12-27"}
    assert by["2026-12-28"]["weight_lb"] == 159.0 and by["2026-12-28"]["bf_pct"] == 18.0
    assert by["2026-12-27"]["bf_pct"] is None


@needs_db
def test_garmin_weigh_ins_beat_hevy_but_not_dexa(conn_now):
    from app.ingest import garmin as gi, hevy as h
    conn = conn_now

    class C:
        def get_body_composition(self, start, end):
            return {"dateWeightList": [{"calendarDate": "2026-10-20", "weight": 72100.0, "bodyFat": 18.4},
                                       {"calendarDate": "2026-09-18", "weight": 75000.0}]}
    assert gi.sync_weigh_ins(conn, C(), date(2026, 10, 21))["weigh_ins"] == 2
    rows = {r["day"].isoformat(): r for r in conn.execute("select * from body_metrics").fetchall()}
    assert rows["2026-10-20"]["source"] == "garmin" and rows["2026-10-20"]["weight_lb"] == 159.0
    assert rows["2026-09-18"]["source"] == "dexa"            # the scan wins
    data = {"page": 1, "page_count": 1, "body_measurements": [{"date": "2026-10-20", "weight_kg": 80.0}]}
    h.sync_body(conn, fetch=lambda path, page, pageSize: data)
    assert conn.execute("select weight_lb from body_metrics where day = '2026-10-20'").fetchone()["weight_lb"] == 159.0


@needs_db
def test_long_run_gate_go_pending_fallback(conn):
    plan = conn.execute("select * from planned_workouts where plan_date = '2026-10-03' and sport = 'run'").fetchone()
    conn.execute("update profile set resting_hr_baseline = 52")
    # Oct 2, every return run done at easy HR, 3 normal mornings -> GO
    for d in ("2026-09-23", "2026-09-25", "2026-09-26", "2026-09-29", "2026-09-30", "2026-10-01"):
        conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport,
                        distance_m, duration_s, avg_hr) values ('garmin', %s, %s, %s, 'run', 5000, 2000, 136)""",
                     (d, d + " 07:00", d))
    conn.execute("update planned_workouts set status = 'done' where sport = 'run' and plan_date < '2026-10-03'")
    readiness, sleep_scores, sleeps = _oura_rows(date(2026, 9, 29), 3, rhr=54)
    conn.execute("select 1")
    for day in o.merge_days(readiness, sleep_scores, sleeps).values():
        conn.execute("insert into recovery (day, readiness, resting_hr, temp_deviation_c) values (%s, %s, %s, %s)",
                     (day["day"], day["readiness"], day["resting_hr"], day["temp_deviation_c"]))
    assert evaluate.long_run_gate(conn, plan, date(2026, 10, 2))["verdict"] == "go"
    # Earlier in the week -> pending (runs still to do)
    assert evaluate.long_run_gate(conn, plan, date(2026, 9, 28))["verdict"] == "pending"
    # A hard easy run -> fallback to 10
    conn.execute("update activities set avg_hr = 151 where local_date = '2026-09-30'")
    g2 = evaluate.long_run_gate(conn, plan, date(2026, 10, 2))
    assert g2["verdict"] == "fallback" and g2["fallback_mi"] == 10


@needs_db
def test_today_view(conn):
    from app import today as view
    t = view.build(conn, date(2026, 9, 25))
    assert t["phase"]["name"] == "Return to training"
    assert t["health"]["status"] == "return"
    assert [s["title"] for s in t["sessions"]] == ["Easy run"]
    assert [d["date"] for d in t["next_days"]] == [date(2026, 9, 26), date(2026, 9, 27), date(2026, 9, 28), date(2026, 9, 29)]
    # Oct 3's go/no-go is visible all week, and pending until the runs happen.
    gate = t["long_run_gate"]
    assert gate["date"] == date(2026, 10, 3) and gate["verdict"] == "pending"
    # Each session gets a best time inside the training windows (Friday: after 4:30 PM).
    bt = t["sessions"][0]["best_time"]
    assert bt["label"] and (bt["start"][11:16] >= "16:30")
    assert t["timing_note"] == "work calendar not connected"


@needs_db
def test_mono_hold_rebase(conn_hold):
    from app import db, today as view, travel
    from app.periodization.phases import validate_phases
    validate_phases(db.load_phases(conn_hold))
    t = view.build(conn_hold, date(2026, 10, 5))
    assert t["health"]["status"] == "hold" and not t["sessions"]
    assert t["phase"]["name"] == "Health hold (mono)"
    assert t["phase"]["start"] == date(2026, 9, 15)                 # one hold from Sep 15
    names = [r["name"] for r in t["races"]]
    assert names == ["IRONMAN Lake Placid", "IRONMAN 70.3 Puerto Rico"]   # A race first; MCM and Jan marathon dropped
    # The early "clearance" is superseded: Sep 25 is inside the mono hold.
    assert view.build(conn_hold, date(2026, 9, 25))["health"]["status"] == "hold"
    assert t["fuel"]["kcal"] == round(1850 * 1.35, -1) and t["body"]["bf_pct"] == 19.4   # hold: maintenance
    stops = travel.load(conn_hold)
    assert travel.place_for(stops, date(2026, 11, 12)).name == "Tokyo"
    assert travel.place_for(stops, date(2026, 11, 24)).name == "Home"


def _history(conn, start=date(2026, 7, 27), end=date(2026, 9, 13)):
    d, i = start, 0
    while d < end:
        for off, mi in ((1, 4), (2, 5), (3, 4), (5, 8 + (d - start).days // 14)):
            dd = d + timedelta(days=off)
            conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport,
                            distance_m, duration_s, avg_hr) values ('manual', %s, %s, %s, 'run', %s, %s, 138)""",
                         (f"h{i}", dd, dd, mi * 1609.344, mi * 660))
            i += 1
        d += timedelta(days=7)


@needs_db
def test_generator_respects_hold_return_and_travel(conn_hold):
    from app.planning import generator
    _history(conn_hold)
    weeks = generator.generate(conn_hold, date(2026, 10, 5), weeks=8, today=date(2026, 10, 4))
    assert weeks[0].drafts == [] and weeks[0].suppressed          # inside the mono hold
    drafts = [x for w in weeks for x in w.drafts]
    assert min(x.date for x in drafts) == date(2026, 10, 15)      # nothing before expected clearance
    ret = [x for x in drafts if x.date <= date(2026, 11, 4)]
    assert all(x.zone in ("Z1", "Z2") for x in ret)
    assert all(x.structure.get("provisional") for x in drafts)    # not cleared yet
    assert all(x.kind != "heavy" for x in ret if x.sport == "strength")
    long_ret = [x.distance_mi for x in ret if x.is_long and x.sport == "run"]
    assert long_ret == sorted(long_ret) and max(long_ret) <= 8.0
    assert not [x for x in drafts if x.date in (date(2026, 11, 6), date(2026, 11, 21))]   # flight days
    trip = [x for x in drafts if date(2026, 11, 7) <= x.date <= date(2026, 11, 21)]
    assert trip and all(x.sport == "run" or x.kind == "bodyweight" for x in trip)
    assert all("brief" in x.structure for x in drafts)
    rows = conn_hold.execute("select count(*) n, bool_and(structure ? 'preview') p from planned_workouts "
                            "where source = 'generator' and plan_date >= '2026-10-12'").fetchone()
    assert rows["n"] == len(drafts) and rows["p"]       # weeks after the first are previews


@needs_db
def test_generator_is_idempotent(conn_now):
    from app.planning import generator
    _history(conn_now)
    for _ in range(2):
        generator.generate(conn_now, date(2026, 10, 12), weeks=3, today=date(2026, 10, 4))
    n = conn_now.execute("select count(*) n from planned_workouts where source = 'generator'").fetchone()["n"]
    m = sum(len(w.drafts) for w in generator.generate(conn_now, date(2026, 10, 12), weeks=3, today=date(2026, 10, 4)))
    assert n == m


@needs_db
def test_weekly_report_saves_and_replans(conn_hold, monkeypatch):
    from app import reports
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _history(conn_hold)
    r = reports.build(conn_hold, date(2026, 9, 28), today=date(2026, 10, 4))
    assert r["summary"]["health"]["status"] == "hold"
    assert r["summary"]["decision"]["factor"] == 1.0
    assert "Narrative unavailable" in r["narrative"] and r["model"] is None
    assert reports.list_reports(conn_hold)[0]["week_start"] == date(2026, 9, 28)
    # Re-planned: the next week is in the hold (empty), previews follow clearance.
    n = conn_hold.execute("select count(*) n from planned_workouts where source = 'generator'").fetchone()["n"]
    assert n > 0 and r["summary"]["next_week"] == []
    # Computed sections follow the narrative: weight check, bench checkpoint, next week's weights.
    assert "**Body weight**" in r["narrative"] and "**Bench**" in r["narrative"]
    assert "**Dec 20 checkpoint**" in r["narrative"] and r["summary"]["checkpoint"]["rows"]
    assert "Next week's weights" in r["narrative"] and r["summary"]["next_weights"]["days"]


def test_report_decision_rules():
    from app import reports
    base = {"health": {"status": "clear"}, "compliance": 0.9, "flags": {"stop": [], "warn": []},
            "recovery": {"avg_readiness": 80, "avg_resting_hr": 47, "resting_hr_baseline": 46},
            "worst_decoupling": 0.02}
    assert reports.decide(base)["factor"] == 1.08
    assert reports.decide(base | {"compliance": 0.5})["factor"] == 0.9
    assert reports.decide(base | {"worst_decoupling": 0.07})["factor"] == 1.0
    assert reports.decide(base | {"health": {"status": "return"}})["factor"] == 1.0


@needs_db
def test_pat_gpt_logs_notes_and_can_open_but_not_close_a_hold(conn_hold, monkeypatch):
    from types import SimpleNamespace as NS
    from app import chat, llm
    calls = []

    class Fake:
        class messages:
            @staticmethod
            def create(**kw):
                calls.append(kw)
                if len(calls) == 1:
                    return NS(stop_reason="tool_use", content=[
                        NS(type="tool_use", id="t1", name="log_note",
                           input={"type": "illness", "text": "Sore throat, tired.", "date": "2026-10-05"})])
                return NS(stop_reason="end_turn", content=[NS(type="text", text="Noted. Rest; you're on hold.")])

    monkeypatch.setattr(llm, "client", lambda: Fake)
    monkeypatch.setattr(llm, "model", lambda: "test-model")
    monkeypatch.setattr("app.clock.today", lambda: date(2026, 10, 5))
    r = chat.ask(conn_hold, "Feeling rough, sore throat")
    assert r["reply"].startswith("Noted") and r["actions"][0]["result"]["saved"]
    assert "DATA (JSON" in calls[0]["system"][1]["text"] and '"status": "hold"' in calls[0]["system"][1]["text"]
    assert conn_hold.execute("select type, source from weekly_notes").fetchone() == {"type": "illness", "source": "chat"}
    # A second turn continues the conversation with its history.
    chat.ask(conn_hold, "thanks", r["conversation_id"])
    assert [m["role"] for m in calls[-1]["messages"]] == ["user", "assistant", "user"]
    assert len(chat.messages(conn_hold, r["conversation_id"])) == 4
    # A hold can't be opened twice; ending one needs all three criteria, like the app's button.
    assert chat.run_tool(conn_hold, "start_health_hold", {"kind": "illness", "reason": "x"}, date(2026, 10, 5))["opened"] is False
    half = chat.run_tool(conn_hold, "end_health_hold", {"physician_clearance": True, "fever_free_48h": True,
                                                        "rhr_near_baseline_3d": False}, date(2026, 10, 5))
    assert half["ended"] is False and "rhr_near_baseline_3d" in half["error"]


@needs_db
def test_pat_gpt_reads_data_but_never_keys_or_writes(conn_now):
    from app import chat
    r = chat.query_data(conn_now, "select count(*) as n from races")
    assert r["rows"][0]["n"] >= 1
    assert "error" in chat.query_data(conn_now, "delete from races")
    assert "error" in chat.query_data(conn_now, "select access_token from integrations")
    assert "error" in chat.query_data(conn_now, "with x as (delete from races returning 1) select * from x")
    assert conn_now.execute("select count(*) as n from races").fetchone()["n"] >= 1


@needs_db
def test_old_report_never_plans_into_the_hold_or_the_past(conn_hold, monkeypatch):
    from app import reports
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _history(conn_hold)
    reports.build(conn_hold, date(2026, 9, 21), today=date(2026, 10, 4))     # a late report
    rows = conn_hold.execute("select min(plan_date) d from planned_workouts where source = 'generator'").fetchone()
    assert rows["d"] >= date(2026, 10, 15)          # nothing before expected clearance, nothing in the past


@needs_db
def test_pat_gpt_always_replies_even_after_many_tool_rounds(conn_now, monkeypatch):
    """"Update my runs" used to end in "(no answer)": the model was still calling tools when
    the round limit hit. Now a last call without tools asks for a plain reply."""
    from types import SimpleNamespace as NS
    from app import chat, llm
    calls = []

    class Fake:
        class messages:
            @staticmethod
            def create(**kw):
                calls.append(kw)
                if kw.get("tool_choice") == {"type": "none"}:
                    return NS(stop_reason="end_turn", content=[NS(type="text", text="I re-planned both weeks.")])
                return NS(stop_reason="tool_use", content=[
                    NS(type="tool_use", id=f"t{len(calls)}", name="get_plan_window",
                       input={"start": "2026-11-09", "end": "2026-11-15"})])

    monkeypatch.setattr(llm, "client", lambda: Fake)
    monkeypatch.setattr(llm, "model", lambda: "test-model")
    monkeypatch.setattr("app.clock.today", lambda: date(2026, 11, 8))
    r = chat.ask(conn_now, "update my runs for Japan")
    assert r["reply"] == "I re-planned both weeks."
    assert len(calls) == chat.MAX_TOOL_ROUNDS + 1 and calls[-1]["messages"][-1]["role"] == "user"
    assert calls[-1]["messages"][-1]["content"][-1]["type"] == "text"      # the nudge rides on the tool results
