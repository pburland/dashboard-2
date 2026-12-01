"""Every swim is a structured set (Patrick, Dec 1 2026)."""
from datetime import date

from app.integrations import garmin_push as gp
from app.planning import swim_sets as ss


def _yd(sw):
    return sum(s["reps"] * s["dist"] for s in sw["sets"])


def test_variants_follow_the_session():
    assert ss.variant("Easy swim", "Swim technique") == "technique"
    assert ss.variant("Easy swim", "Swim endurance") == "endurance"
    assert ss.variant("Swim CSS set") == "css"
    assert ss.variant("Easy swim", "Swim race pace") == "race_pace"
    assert ss.variant("Easy swim", "Easy swim 20 min") == "short"
    assert ss.variant("Open-water swim (sighting)") == "open_water"
    assert ss.variant("Swim test: 1000 time trial (T-pace)") == "test"
    assert ss.variant("Easy swim") == "easy"                                  # chat, swap, comeback swims


def test_every_swim_has_warm_up_main_and_cool_down_sized_to_the_minutes():
    for label in ("Swim technique", "Swim endurance", "Swim CSS set", "Swim race pace", "Easy swim 20 min", ""):
        for mins in (20, 35, 45, 60):
            sw = ss.build("Easy swim", mins, label=label)
            roles = [s["role"] for s in sw["sets"]]
            assert roles[0] == "warmup" and roles[-1] == "cooldown" and "main" in roles, (label, mins)
            assert abs(_yd(sw) - mins * ss.YD_PER_MIN_NO_TEST) <= max(250, 0.25 * mins * ss.YD_PER_MIN_NO_TEST), (label, mins)
            assert all(line[0].isupper() for line in sw["lines"])


def test_paces_from_t_pace_once_tested():
    sw = ss.build("Swim CSS set", 45, css=100.0)                               # T-pace 1:40/100
    main = next(s for s in sw["sets"] if s["role"] == "main")
    assert main["target"].startswith("1:40/100") and 6 <= main["reps"] <= 20
    assert ss.build("Easy swim", 30)["sets"][0]["target"] == "easy, RPE 3"     # before the test: effort words


def test_test_swim_has_the_1000_as_its_own_step():
    sw = ss.build("Swim test: 1000 time trial (T-pace)", 50)
    assert [s["dist"] for s in sw["sets"] if s["role"] == "main"] == [1000]


def test_garmin_gets_distance_steps_repeats_and_rest():
    s = {"id": 1, "plan_date": date(2026, 12, 7), "sport": "swim", "title": "Swim CSS set", "duration_min": 45,
         "max_zone": "Z3", "structure": {}, "notes": None}
    w = gp.build(s)
    steps = w["workoutSegments"][0]["workoutSteps"]
    assert w["poolLength"] == 25.0 and w["poolLengthUnit"]["unitKey"] == "yard"
    assert steps[0]["stepType"]["stepTypeKey"] == "warmup" and steps[-1]["stepType"]["stepTypeKey"] == "cooldown"
    rep = next(x for x in steps if x["stepType"]["stepTypeKey"] == "repeat" and x["numberOfIterations"] >= 6)
    assert [c["stepType"]["stepTypeKey"] for c in rep["workoutSteps"]] == ["interval", "rest"]
    assert abs(rep["workoutSteps"][0]["endConditionValue"] - 91.44) < 0.01      # 100 yd
    assert "Main:" in w["description"]
    plain = gp.build(s, structured=False)                                       # the fallback still carries the set
    assert "Main:" in plain["description"] and "poolLength" not in plain


def test_structured_swim_refused_falls_back_to_plain():
    class G:
        calls = []

        def upload_workout(self, w):
            self.calls.append("poolLength" in w)
            if "poolLength" in w:
                raise RuntimeError("400 bad request")
            return {"workoutId": 7}

        def schedule_workout(self, wid, d):
            pass
    import pytest  # noqa: F401
    g = G()
    s = {"id": 1, "plan_date": date(2026, 12, 7), "sport": "swim", "title": "Easy swim", "duration_min": 30,
         "max_zone": "Z2", "structure": {}, "notes": None}
    made = None
    try:
        made = g.upload_workout(gp.build(s))
    except Exception:
        made = g.upload_workout(gp.build(s, structured=False))
    assert made == {"workoutId": 7} and g.calls == [True, False]
