"""Friel Ch. 7 changes (Patrick approved Dec 8 2026): weekly hours, recovery cadence, Ironman base
length after Happy Valley, taper weeks."""
from datetime import date, datetime, timedelta

from app import db
from app.analysis.validator import History
from app.planning import generator, volume
from app.planning.generator import Draft
from app.periodization.phases import phase_for
from tests.test_checkins import conn  # noqa: F401  (fixture: all seeds, return started)
from tests.test_ingest import needs_db


def _ph(conn, d):
    return phase_for(db.load_phases(conn), d)


def _clear(conn):
    conn.execute("update health_episodes set closed_on = '2026-12-01' where closed_on is null")


@needs_db
def test_friel_hours_by_period_and_column(conn):  # noqa: F811
    feb = date(2027, 2, 1)
    assert volume.friel_hours(conn, feb, _ph(conn, feb), 0, False) == (11.0, "500 h/yr, base3 week 1")
    assert volume.friel_hours(conn, feb, _ph(conn, feb), 2, True)[0] == 7.0           # recovery week
    jun = date(2027, 6, 21)                                                            # Chattanooga build: 600
    assert volume.friel_hours(conn, jun, _ph(conn, jun), 0, False) == (15.5, "600 h/yr, build1 week 1")
    aug = date(2027, 8, 23)
    assert _ph(conn, aug).name == volume.RACE_SPECIFIC
    assert volume.friel_hours(conn, aug, _ph(conn, aug), 0, False)[0] == 14.5        # Friel's Build 2 row
    for d, h in ((date(2027, 9, 6), 13.0), (date(2027, 9, 13), 10.0), (date(2027, 5, 10), 8.5)):
        assert volume.friel_hours(conn, d, _ph(conn, d), 0, False)[0] == h            # peak weeks
    assert volume.friel_hours(conn, date(2027, 5, 24), _ph(conn, date(2027, 5, 24)), 0, False) is None


def test_fill_lengthens_easy_sessions_only():
    d = date(2027, 2, 2)
    easy = Draft(d, "bike", "easy", "Bike Z2", duration_min=50)
    long = Draft(d, "bike", "long", "Long ride", duration_min=120, is_long=True)
    key = Draft(d, "bike", "threshold", "Bike threshold", duration_min=60)
    swim = Draft(d, "swim", "endurance", "Swim endurance", duration_min=50)
    run = Draft(d, "run", "easy", "Easy run", duration_min=40, distance_mi=3.5)
    drafts = [easy, long, key, swim, run]
    before = volume.planned_min(drafts, "base")                     # 320 + 3 lifts x 60
    added = volume.fill(drafts, before + 70, "base", {"bike": (1, 6), "swim": (0.5, 2.5)})
    assert added == 70 and easy.duration_min == 90 and key.duration_min == 90         # 40 + 30: Z2 after the set
    assert swim.duration_min == 50 and long.duration_min == 120 and run.duration_min == 40
    assert "easy Z2 to finish" in key.notes
    more = volume.fill(drafts, volume.planned_min(drafts, "base") + 60, "base", {"bike": (1, 6), "swim": (0.5, 2.5)},
                       open_days=[d, d + timedelta(days=1)])
    added_ride = [x for x in drafts if x.structure.get("added_for_hours")]
    assert more == 60 and swim.duration_min == 60 and [x.date for x in added_ride] == [d + timedelta(days=1)]
    assert added_ride[0].duration_min == 50                                           # the day without a ride


@needs_db
def test_week_reaches_toward_friel_hours_with_a_10pct_ramp(conn):  # noqa: F811
    _clear(conn)
    ws = date(2027, 2, 1)
    for k in (1, 2, 3):                       # the last 3 weeks: 9 h each
        conn.execute("""insert into planned_workouts (plan_date, sport, title, duration_min, status, source)
                        values (%s, 'bike', 'Ride', 540, 'done', 'generator')""", (ws - timedelta(days=7 * k),))
    hist = History([(ws - timedelta(days=6), 4.0)], [10, 10, 10, 10])
    wp = generator.plan_week(conn, ws, basis_mi=10, hist=hist, today=ws - timedelta(days=1))
    h = wp.inputs["hours"]
    assert h["friel_hours"] == 11.0 and h["target_hours"] == 9.9                       # 9 h x 1.10
    assert h["added_min"] == 0                       # the week already has ~10 h: the ramp holds it there


@needs_db
def test_week_is_filled_toward_friel_hours(conn):  # noqa: F811
    _clear(conn)
    ws = date(2027, 2, 1)
    hist = History([(ws - timedelta(days=6), 4.0)], [10, 10, 10, 10])
    wp = generator.plan_week(conn, ws, basis_mi=10, hist=hist, today=ws - timedelta(days=1))
    h = wp.inputs["hours"]
    assert h["target_hours"] == 11.0 and h["added_min"] > 0
    assert abs(volume.planned_min(wp.drafts, "base") / 60 - 11.0) <= 0.5


@needs_db
def test_base_cadence_moves_to_every_4th_week_when_stable(conn):  # noqa: F811
    assert volume.every(conn, "base", date(2027, 2, 8)) == 3
    assert volume.decide_base_cadence(conn, date(2027, 1, 30)) is None                 # not before Jan 31
    conn.execute("update profile set resting_hr_baseline = 50 where id = 1")
    for i in range(35):
        conn.execute("insert into recovery (day, resting_hr, hrv_ms) values (%s, 58, 60)",
                     (date(2027, 1, 31) - timedelta(days=i),))
    v = volume.decide_base_cadence(conn, date(2027, 1, 31))
    assert v["every"] == 3 and "resting HR 58" in v["why"]                             # not stable yet
    conn.execute("update recovery set resting_hr = 51 where day > '2027-01-24'")
    conn.execute("insert into recovery (day, resting_hr, hrv_ms) values ('2027-02-01', 51, 60)")
    assert volume.decide_base_cadence(conn, date(2027, 2, 1))["every"] == 4
    assert volume.every(conn, "base", date(2027, 2, 8)) == 4
    assert volume.every(conn, "base", date(2027, 1, 25)) == 3                          # only from Feb 1
    assert volume.every(conn, "build", date(2027, 4, 5)) == 3                          # build stays
    assert volume.decide_base_cadence(conn, date(2027, 2, 2)) is None                  # locked


def test_ironman_base_weeks_from_the_run():
    assert volume.ironman_base_weeks({"run": {"decoupling": 0.03}})[0] == 3
    assert volume.ironman_base_weeks({"run": {"decoupling": 0.06}})[0] == 4
    assert volume.ironman_base_weeks({"run": {"decoupling": 0.11}})[0] == 6
    assert volume.ironman_base_weeks({})[0] == 3


@needs_db
def test_ironman_taper_follows_friel_peak_weeks(conn):  # noqa: F811
    _clear(conn)
    ws = date(2027, 9, 13)
    hist = History([(ws - timedelta(days=7 * k + 1), 16.0) for k in range(4)], [30, 30, 30, 30])
    wp = generator.plan_week(conn, ws, basis_mi=30, hist=hist, today=ws - timedelta(days=1))
    ride = next(x for x in wp.drafts if x.sport == "bike" and x.kind == "long")
    run = next(x for x in wp.drafts if x.sport == "run" and x.kind == "long")
    assert ride.duration_min <= 150 and run.duration_min <= 77                          # ~75 min
    total = sum(x.duration_min or 0 for x in wp.drafts if x.sport in ("run", "bike", "swim"))
    assert total + volume._strength_min(wp.drafts, "peak") <= 10 * 60
    step = generator.plan_week(conn, date(2027, 9, 6), basis_mi=30, hist=hist, today=date(2027, 9, 5))
    assert next(x for x in step.drafts if x.sport == "bike" and x.kind == "long").duration_min <= 240


@needs_db
def test_a_stopped_session_no_longer_empties_the_week(conn):  # noqa: F811
    _clear(conn)
    ws = date(2027, 9, 13)                    # no run history at all: the long run is stopped, the rest stays
    generator.generate(conn, ws, weeks=1, today=ws - timedelta(days=1))
    n = conn.execute("select count(*) as n from planned_workouts where plan_date between %s and %s",
                     (ws, ws + timedelta(days=6))).fetchone()["n"]
    assert n >= 5
