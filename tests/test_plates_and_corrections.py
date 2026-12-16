"""Barbell loads from real plates, back-offs by pulling plates, and corrected activities (Dec 15 2026)."""
from datetime import date, datetime
from types import SimpleNamespace as N

from app import plates
from tests.test_checkins import conn  # noqa: F401  (fixture)
from tests.test_ingest import needs_db


def _rec(top, bo=None, last="", role="top"):
    return N(exercise="Bench Press (Barbell)", load_lb=top, backoff=(2, 8, bo) if bo else None, plates="",
             last=last, role=role, note="")


def test_every_barbell_load_is_buildable():
    assert plates.loadable(110) == 105 and plates.loadable(110, up=True) == 115 and plates.loadable(112) == 115
    r = _rec(110)
    plates.fit(r)
    assert r.load_lb == 105 and r.plates == "25 + 5 each side of the 45 bar"


def test_back_offs_come_from_pulling_plates():
    r = _rec(95, 85.5)                       # Patrick's example: 95 then 85 needs 10 + 10 + 5, not a 25
    plates.fit(r)
    assert (r.load_lb, r.backoff[2]) == (95, 85) and r.plates.startswith("10 + 10 + 5 each side")
    assert "take the 5 off" in r.plates
    r = _rec(135, 115)
    plates.fit(r)
    assert r.backoff[2] == 115 and "25 + 10 + 10" in r.plates and "take the 10 off" in r.plates


def test_small_progressions_hold_the_weight_and_add_a_rep():
    r = _rec(159, last="155 × 5 @ RPE 7")    # +4 lb wanted; the next load is +10
    r.target_lb = 159
    plates.fit(r)
    assert r.load_lb == 155 and "10 lb steps" in r.note


@needs_db
def test_a_corrected_swim_survives_the_next_garmin_sync(conn):  # noqa: F811
    from app import corrections
    from app.ingest import garmin
    act = {"provider": "garmin", "external_id": "s1", "start_local": datetime(2026, 12, 14, 18, 45),
           "start_utc": None, "local_date": date(2026, 12, 14), "sport": "swim", "title": "Easy swim",
           "distance_m": 342.9, "duration_s": 974.6, "moving_s": 900, "avg_hr": 141, "max_hr": 168,
           "elevation_gain_m": None, "calories": 177, "aerobic_te": None, "avg_power_w": None,
           "norm_power_w": None, "load_trimp": None, "decoupling": None, "raw": {}}
    garmin.store(conn, act, [])
    out = corrections.correct(conn, date(2026, 12, 14), "swim", distance_yd=1500, pace_s_per_100yd=118, rest_s=140)
    assert out["now"]["moving_s"] == 1770 and out["now"]["duration_s"] == 1910
    garmin.store(conn, act, [])                                    # Garmin's numbers come back...
    row = conn.execute("select distance_m, moving_s, duration_s from activities where external_id = 's1'").fetchone()
    assert round(row["distance_m"], 1) == 1371.6 and row["moving_s"] == 1770 and row["duration_s"] == 1910


def test_test_workouts_build_for_garmin():
    """A swim refactor once dropped _test_steps, so every test workout failed to send (Dec 16 2026)."""
    from app.integrations import garmin_push as gp
    for sport, secs in (("bike", [1200, 300, 600, 1200, 600]), ("run", [900, 600, 1200, 300])):
        w = gp.build({"sport": sport, "plan_date": date(2026, 12, 16), "title": "test", "duration_min": 60,
                      "max_zone": "Z4", "structure": {"gen_key": f"{sport}:test#1"}, "notes": ""})
        assert [int(x["endConditionValue"]) for x in w["workoutSegments"][0]["workoutSteps"]] == secs
