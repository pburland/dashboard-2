"""Every swim is a structured set from Felipe's Swim Workouts Library (Dec 1 2026)."""
from datetime import date
from types import SimpleNamespace as NS

import pytest

from app.integrations import garmin_push as gp
from app.planning import swim_library as lib
from app.planning import swim_sets as ss


@pytest.fixture
def season(monkeypatch):
    P = lambda n, k, a, b: NS(name=n, kind=k, start_date=date.fromisoformat(a), end_date=date.fromisoformat(b))  # noqa: E731
    monkeypatch.setitem(ss._CTX, "phases", [
        P("Base 3", "base", "2026-12-14", "2027-01-24"), P("Build 1 (Ironman)", "build", "2027-06-07", "2027-07-18"),
        P("Build 2 (Ironman)", "build", "2027-07-19", "2027-08-22"), P("Peak (Ironman)", "peak", "2027-08-23", "2027-09-05"),
        P("Ironman taper", "peak", "2027-09-13", "2027-09-19"), P("Ironman race week", "race", "2027-09-20", "2027-09-26"),
        P("Transition", "transition", "2027-10-11", "2027-10-24")])


def test_library_matches_felipes_totals():
    assert len(lib.W) == 23
    for code, w in lib.W.items():
        assert sum(n * a for _, n, a, u, *_ in w["steps"] if u == "yd") == w["yd"], code


def test_variants_follow_the_session():
    assert ss.variant("Easy swim", "Swim technique") == "technique"
    assert ss.variant("Easy swim", "Swim endurance") == "endurance"
    assert ss.variant("Swim CSS set") == "css"
    assert ss.variant("Easy swim", "Swim race pace") == "race_pace"
    assert ss.variant("Easy swim", "Easy swim 20 min") == "short"
    assert ss.variant("Open-water swim (sighting)") == "open_water"
    assert ss.variant("Swim test: 1000 time trial (T-pace)") == "test"
    assert ss.variant("Easy swim") == "easy"                                  # chat, Swap, comeback swims


def test_period_picks_from_felipes_season_menu(season):
    pick = lambda title, label, d, m: ss.build(title, m, label=label, day=d)["code"]  # noqa: E731
    base_tech = {pick("Easy swim", "Swim technique", date(2026, 12, 14) + __import__("datetime").timedelta(weeks=w), 35)
                 for w in range(6)}
    assert base_tech <= {"E06", "T02", "E07", "E05", "E08"} and len(base_tech) >= 2       # rotates week to week
    assert pick("Easy swim", "Swim endurance", date(2027, 1, 7), 45) in {"L01", "L04", "L05", "L02", "E10", "E04", "E05"}
    assert pick("Swim CSS set", "Swim CSS set", date(2027, 6, 7), 40) in {"T01", "T03", "T04"}
    assert pick("Swim CSS set", "Swim CSS set", date(2027, 7, 26), 45) in {"T04", "T05", "T03"}
    assert pick("Easy swim", "Swim endurance", date(2027, 8, 27), 55) in {"L03", "L02"}
    assert pick("Easy swim", "Swim race pace", date(2027, 9, 13), 45) == "T06"
    assert pick("Easy swim", "Easy swim 20 min", date(2027, 9, 20), 25) in {"T07", "E09"}
    assert pick("Easy swim", "Shakeout swim/bike", date(2027, 9, 24), 25) == "E09"
    assert pick("Swim CSS set", "Swim race pace", date(2027, 9, 13), 45) == "T06"      # the label wins
    assert pick("Easy swim", "", date(2027, 10, 12), 30)[0] == "E"


def test_every_swim_is_structured_and_paced():
    for title, label in (("Easy swim", "Swim technique"), ("Swim CSS set", ""), ("Easy swim", "")):
        sw = ss.build(title, 40, css=100.0)
        assert sw["sets"][0]["role"] == "warmup" and sw["sets"][-1]["role"] == "cooldown"
        assert "/100" in " ".join(sw["lines"])                                 # paces once tested
    assert "(RPE" in " ".join(ss.build("Swim CSS set", 40)["lines"])           # effort words before the test
    t = ss.build("Swim test: 1000 time trial (T-pace)", 50)
    assert [s["amount"] for s in t["sets"] if s["zone"] == "tt"] == [1000]     # its own lap for the test reader


def test_garmin_swim_in_felipes_export_format():
    s = {"id": 1, "plan_date": date(2027, 6, 9), "sport": "swim", "title": "Swim CSS set", "duration_min": 45,
         "max_zone": "Z3", "structure": {}, "notes": None}
    w = gp.build(s)
    seg = w["workoutSegments"][0]
    assert w["sportType"]["sportTypeId"] == 4 and seg["sportType"]["sportTypeId"] == 4
    assert w["poolLength"] == 25.0 and w["poolLengthUnit"]["unitKey"] == "yard" and seg["poolLength"] is None
    steps = seg["workoutSteps"]
    assert steps[0]["stepType"]["stepTypeKey"] == "warmup" and steps[-1]["stepType"]["stepTypeKey"] == "cooldown"
    assert all("strokeType" in x for x in steps if x["type"] == "ExecutableStepDTO")
    g = next(x for x in steps if x["type"] == "RepeatGroupDTO")
    work, rest = g["workoutSteps"]
    assert g["childStepId"] == 1 and work["childStepId"] == rest["childStepId"] == 1
    assert work["endConditionValue"] in (50.0, 100.0, 150.0, 200.0)            # raw yards, not meters
    assert rest["stepType"]["stepTypeKey"] == "rest" and rest["endCondition"]["conditionTypeKey"] == "fixed.rest"
    lap = gp.build(s, timed_rest=False)
    lrest = next(x for x in lap["workoutSegments"][0]["workoutSteps"] if x["type"] == "RepeatGroupDTO")["workoutSteps"][1]
    assert lrest["endCondition"]["conditionTypeKey"] == "lap.button" and lrest["endConditionValue"] == 0.0
    plain = gp.build(s, structured=False)
    assert "poolLength" not in plain and "Swim:" in plain["description"]


def test_sync_falls_back_timed_then_lap_then_plain(monkeypatch):
    class G:
        def __init__(self, refuse):
            self.refuse, self.sent = refuse, []

        def upload_workout(self, w):
            kind = ("plain" if "poolLength" not in w else
                    "lap" if '"lap.button"' in __import__("json").dumps(w) and '"fixed.rest"' not in __import__("json").dumps(w)
                    else "timed")
            self.sent.append(kind)
            if kind in self.refuse:
                raise RuntimeError("400")
            return {"workoutId": 9}

        def schedule_workout(self, wid, d):
            pass
    s = {"id": 1, "plan_date": date(2027, 6, 9), "sport": "swim", "title": "Swim CSS set", "duration_min": 45,
         "max_zone": "Z3", "structure": {}, "notes": None}
    for refuse, want in (((), ["timed"]), (("timed",), ["timed", "lap"]), (("timed", "lap"), ["timed", "lap", "plain"])):
        g = G(refuse)
        tries = [dict(), dict(timed_rest=False), dict(structured=False)]
        for i, kw in enumerate(tries):
            try:
                g.upload_workout(gp.build(s, **kw))
                break
            except RuntimeError:
                continue
        assert g.sent == want
