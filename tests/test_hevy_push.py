"""This week's lifting -> Hevy routines (Dec 1 2026)."""
from datetime import date, timedelta

import pytest

from app.integrations import hevy_push as hp
from tests.test_ingest import _fresh_db, needs_db

WS = date(2026, 12, 21)                      # a Base 3 week: Push / Pull / Legs


class FakeHevy:
    def __init__(self):
        self.puts, self.posts = [], []
        self.routines = [{"id": f"r{i}", "title": t} for i, t in enumerate(
            ["Legs — Ironman 26–27 (Thu)", "Pull — Ironman 26–27 (Wed)", "Push — Ironman 26–27 (Tue)",
             "Push — Prep/Base (Dashboard)"])]
        self.titles = ["Bench Press (Barbell)", "Incline Bench Press (Dumbbell)", "Overhead Press (Barbell)",
                       "Chest Fly (Dumbbell)", "Triceps Pushdown", "Lateral Raise (Dumbbell)", "Bent Over Row (Barbell)",
                       "Pull Up", "Lat Pulldown (Cable)", "Romanian Deadlift (Barbell)", "Face Pull",
                       "Bicep Curl (Dumbbell)", "Hammer Curl (Dumbbell)", "Lying Neck Curls", "Squat (Barbell)", "Cable Fly Crossovers", "Chest Dip",
                       "Leg Press (Machine)", "Leg Extension (Machine)", "Seated Leg Curl (Machine)",
                       "Overhead Triceps Extension (Cable)", "Standing Calf Raise (Machine)"]       # no neck extension

    def get(self, path, **p):
        if path == "/exercise_templates":
            return {"page_count": 1, "exercise_templates": [{"id": f"t{i}", "title": t} for i, t in enumerate(self.titles)]}
        if path == "/routines":
            return {"page_count": 1, "routines": self.routines}
        return {"routine": {"id": path.split("/")[-1], "title": "Old", "notes": "",
                            "exercises": [{"exercise_template_id": "t0", "sets": [{"type": "normal", "reps": 5, "index": 0}]}]}}

    def put(self, path, body):
        self.puts.append((path, body))
        return {}

    def post(self, path, body):
        self.posts.append((path, body))
        return {"routine": [{"id": "new"}]}


@pytest.fixture
def conn(monkeypatch):
    with _fresh_db(monkeypatch, None) as c:
        c.execute("update health_episodes set closed_on = '2026-12-20' where closed_on is null")
        from app.planning import generator
        generator.generate(c, WS, weeks=1, today=WS, use_calendar=False)
        yield c


@needs_db
def test_only_approved_weeks(conn):
    assert "no approved week" in hp.sync(conn, WS, api=FakeHevy())["skipped"]


@needs_db
def test_writes_the_weeks_sessions_into_his_three_routines(conn):
    conn.execute("insert into plan_approvals (week_start, sessions) values (%s, '{}')", (WS,))
    api = FakeHevy()
    out = hp.sync(conn, WS, api=api)
    assert [p for p, _ in api.puts] == ["/routines/r2", "/routines/r1", "/routines/r0"]   # Push, Pull, Legs by name
    push = api.puts[0][1]["routine"]
    assert "Push" in push["title"] and push["title"].startswith(("Mon", "Tue", "Wed", "Thu"))
    bench = push["exercises"][0]
    assert bench["exercise_template_id"] == "t0" and bench["rest_seconds"] == 180
    assert len(bench["sets"]) == 5 and bench["sets"][1]["reps"] == 8            # top set + 4 back-offs of 8
    incline = push["exercises"][1]
    assert incline["sets"][0]["rep_range"] == {"start": 8, "end": 12} and incline["rest_seconds"] == 90
    assert "How:" in incline["notes"]
    assert out["missing_templates"] == ["Lying Neck Extension"]                  # left out, reported
    assert hp.sync(conn, WS, api=FakeHevy())["unchanged"] == 3                   # nothing changed: no writes
    assert hp.kg(145) == pytest.approx(65.771, abs=0.001)


@needs_db
def test_sunday_programs_the_coming_week_once_approved(conn):
    sunday = WS - timedelta(days=1)
    assert hp.target_week(conn, sunday) is None
    conn.execute("insert into plan_approvals (week_start, sessions) values (%s, '{}')", (WS,))
    assert hp.target_week(conn, sunday) == WS
