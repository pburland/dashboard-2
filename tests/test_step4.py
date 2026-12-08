"""Step 4: travel fatigue, altitude mode, heat strain, rollers readiness, race plan (Nov 30 2026)."""
from datetime import date, datetime, timedelta

from app.analysis import heat_strain, rollers
from app.health import altitude, travel_fatigue, watch
from app.planning import race_plan
from tests.test_checkins import conn  # noqa: F401  (fixture: all seeds, return started)
from tests.test_ingest import needs_db


def _trip(conn, s, e, place, sports=(), tz="America/New_York", mode=None, alt=None):
    conn.execute("""insert into travel (start_date, end_date, place, lat, lng, tz_name, sports, mode, altitude_m)
                    values (%s, %s, %s, 0, 0, %s, %s, %s, %s)""", (s, e, place, tz, list(sports), mode, alt))


@needs_db
def test_travel_fatigue_easy_days(conn):  # noqa: F811
    # Drive to Chattanooga Wed Sep 22, racing there to Sun (can train).
    _trip(conn, date(2027, 9, 22), date(2027, 9, 27), "Chattanooga", ("run", "bike", "swim"), mode="drive")
    assert "long drive" in travel_fatigue.reason_for(conn, date(2027, 9, 23))
    assert travel_fatigue.reason_for(conn, date(2027, 9, 24)) is None
    # A no-training flight day, then 6 hours east (Berlin): 2 easy days.
    _trip(conn, date(2027, 10, 5), date(2027, 10, 5), "flight", ())
    _trip(conn, date(2027, 10, 6), date(2027, 10, 12), "Berlin", ("run",), tz="Europe/Berlin")
    assert "travel day" in travel_fatigue.reason_for(conn, date(2027, 10, 6))
    assert "time-zone change" in travel_fatigue.reason_for(conn, date(2027, 10, 7))
    assert travel_fatigue.reason_for(conn, date(2027, 10, 8)) is None             # 6 h -> 2 days
    from app import checkins
    assert checkins.reason_for(conn, date(2027, 9, 23))                            # the gate sees it


@needs_db
def test_altitude_mode_and_return(conn):  # noqa: F811
    _trip(conn, date(2027, 3, 25), date(2027, 4, 1), "Cotopaxi, Ecuador", (), tz="America/Guayaquil", alt=3800)
    conn.execute("update profile set resting_hr_baseline = 50 where id = 1")
    for i, rhr in enumerate((56, 58, 61)):
        conn.execute("insert into recovery (day, resting_hr, hrv_ms) values (%s, %s, 60)",
                     (date(2027, 3, 25) + timedelta(days=i), rhr))
    st = altitude.status(conn, date(2027, 3, 27))
    assert st["day"] == 3 and st["readings"][-1]["rhr_rise"] == 11 and "Expected" in st["advice"]
    conn.execute("insert into recovery (day, resting_hr) values ('2027-03-28', 72)")
    assert "don't go higher" in altitude.status(conn, date(2027, 3, 28))["advice"]
    # Back: 5 easy days, the watch stays on 14 days (past the Mar 21 end).
    assert "Back from altitude" in travel_fatigue.reason_for(conn, date(2027, 4, 6))
    assert travel_fatigue.reason_for(conn, date(2027, 4, 7)) is None
    assert altitude.watch_extended_to(conn) == date(2027, 4, 15)
    from app.planning import season
    v = season.cotopaxi(conn)["verdict"]
    assert v["resume"] == date(2027, 4, 7) and v["weeks_before_70_3"] == 6 and "Happy Valley" in v["text"]


@needs_db
def test_heat_strain_falls_when_adapting(conn):  # noqa: F811
    act = 0
    for i in range(20):
        d = date(2027, 6, 1) + timedelta(days=i)
        conn.execute("insert into recovery (day, resting_hr, hrv_ms) values (%s, 50, 60) on conflict (day) do nothing", (d,))
    for d, next_rhr in ((date(2027, 6, 21), 56), (date(2027, 6, 23), 55), (date(2027, 6, 25), 55),
                        (date(2027, 7, 20), 51), (date(2027, 7, 22), 51)):
        act += 1
        a = conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, duration_s)
                            values ('manual', %s, %s, %s, 'run', 3600) returning id""",
                         (f"h{act}", datetime.combine(d, datetime.min.time()), d)).fetchone()["id"]
        conn.execute("insert into activity_heat values (%s, %s, 88, 60)", (a, d))
        for k in range(14):
            conn.execute("insert into recovery (day, resting_hr, hrv_ms) values (%s, 50, 60) on conflict (day) do nothing",
                         (d - timedelta(days=k + 1),))
        conn.execute("insert into recovery (day, resting_hr, hrv_ms) values (%s, %s, 55) on conflict (day) do update "
                     "set resting_hr = excluded.resting_hr, hrv_ms = excluded.hrv_ms", (d + timedelta(days=1), next_rhr))
    s = heat_strain.summary(conn, date(2027, 7, 25))
    assert s["sessions"] == 5 and s["trend"] == "adapting" and s["score"] < s["first_score"]


@needs_db
def test_rollers_readiness(conn):  # noqa: F811
    conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, duration_s, moving_s,
                    distance_m, elevation_gain_m, decoupling, raw) values
                    ('manual', 'r1', '2027-07-10 07:00', '2027-07-10', 'bike', 18000, 18000, 140000, 1400, 0.04,
                     '{"activityType": {"typeKey": "road_biking"}}')""")
    r = rollers.score(conn, date(2027, 7, 20))
    assert r["best_climb_m_per_h"] == 280 and r["longest_h"] == 5.0 and 85 <= r["score"] <= 95


def test_wetsuit_helper():
    assert race_plan.wetsuit(74)["call"] == "wetsuit"
    assert race_plan.wetsuit(78)["call"] == "your choice"
    assert race_plan.wetsuit(81)["call"] == "swimskin" and race_plan.wetsuit(85)["call"] == "swimskin"


@needs_db
def test_pacing_nutrition_and_debrief(conn):  # noqa: F811
    p = race_plan.pacing(conn, date(2027, 7, 1))
    assert p["provisional"] and p["total"] is None and "bike FTP test" in p["missing"]
    n = race_plan.nutrition(conn, date(2027, 7, 1))
    assert "90 g" in n["bike"] and "500-1,000 mg" in n["sodium"]
    assert race_plan.debrief_due(conn, date(2027, 9, 26)) is None                 # race day itself
    due = race_plan.debrief_due(conn, date(2027, 9, 27))
    assert len(due["questions"]) == 5
    race_plan.save_debrief(conn, date(2027, 9, 28), ["12:41", "fueling", "", "", "pace the bike lower"])
    assert race_plan.debrief_due(conn, date(2027, 9, 29)) is None
    assert race_plan.overview(conn, date(2027, 7, 1))["wetsuit_rules"]["legal_max_f"] == 76.1



@needs_db
def test_happy_valley_plan_power_first_and_kit(conn):  # noqa: F811
    from app.periodization import zones
    conn.execute("""insert into fitness_tests (kind, test_date, status, result, source)
                    values ('bike_ftp', '2027-01-26', 'applied', '{"ftp_w": 250, "bike_lthr": 160}', 'manual')""")
    p = race_plan.pacing(conn, date(2027, 5, 1), race_plan.HV)
    zones._CURRENT.clear()
    bike = p["legs"]["bike"]["target"]
    assert "flats 180-195 W (72-78% FTP)" in bike and "climbs 212-225 W (85-90% FTP)" in bike
    assert "never above 238 W" in bike and "heart rate never above 160" in bike and "Centre Hall" in bike
    assert "Goal" not in p["text"] and "May 8 race simulation" in p["text"]
    n = race_plan.nutrition(conn, date(2027, 5, 1), race_plan.HV)
    assert n["bike"].startswith("75-80 g") and n["run"].startswith("45-50 g") and "Saturday" in n["carb_load"]
    assert "Separate lever" in n["fluids"] and n["special_needs"] is None
    assert "arm warmers" in race_plan.kit(race_plan.HV)["cold"] and race_plan.kit(race_plan.CHATT) is None
    ov = race_plan.overview(conn, date(2027, 5, 1))
    assert [r["name"] for r in ov["races"]] == [race_plan.HV, race_plan.CHATT]


@needs_db
def test_race_file_analysis_feeds_chattanooga(conn):  # noqa: F811
    conn.execute("""insert into fitness_tests (kind, test_date, status, result, source) values
                    ('bike_ftp', '2027-04-20', 'applied', '{"ftp_w": 250, "bike_lthr": 160}', 'manual'),
                    ('run_lthr', '2027-04-24', 'applied', '{"lthr": 170, "threshold_pace_s_per_mi": 480}', 'manual')""")
    d = date(2027, 5, 23)
    for sport, secs, hr, np_, dec in (("swim", 2400, None, None, None), ("bike", 11400, 150, 205, None),
                                      ("run", 7800, 166, None, 0.11)):
        conn.execute("""insert into activities (provider, external_id, start_local, local_date, sport, distance_m,
                        duration_s, avg_hr, norm_power_w, decoupling) values ('manual', %s, %s, %s, %s, 1000, %s, %s, %s, %s)""",
                     (f"hv-{sport}", datetime(2027, 5, 23, 7), d, sport, secs, hr, np_, dec))
    assert race_plan.analyze(conn, race_plan.HV, d) is None                     # not before the race is over
    a = race_plan.analyze(conn, race_plan.HV, d + timedelta(days=1))
    assert a["bike"]["intensity_factor"] == 0.82 and a["run"]["decoupling"] == 0.11
    assert any("fade" in n for n in a["notes"]) and any("cap" in n for n in a["notes"])
    adj = race_plan.from_result(conn)
    assert adj["source"] == "Happy Valley result" and adj["run_cap"] == 0.88
    assert adj["bike_power"] == (0.67, 0.72)                                     # 0.82 - 0.15 (run faded), 5 pts wide
    cp = race_plan.pacing(conn, date(2027, 6, 1), race_plan.CHATT)
    assert cp["from_result"] and "under 150 bpm" in cp["legs"]["run"]["target"]   # 88% of 170
    from app.ingest import evaluate
    assert evaluate.race_analysis(conn, d + timedelta(days=2)) == []             # already analysed
    # Friel Ch. 7: the faded run gives 6 weeks of Ironman base; Build 1 starts later.
    from app.planning import volume
    ph = {p.name: p for p in __import__("app.db", fromlist=["x"]).load_phases(conn)}
    assert ph["Ironman base"].end_date == date(2027, 7, 11) and ph["Build 1 (Ironman)"].start_date == date(2027, 7, 12)
    assert race_plan._profile(conn, race_plan.HV)["result"]["ironman_base"]["weeks"] == 6
    assert volume.set_ironman_base(conn, d + timedelta(days=3)) is None          # once


@needs_db
def test_debrief_per_race(conn):  # noqa: F811
    due = race_plan.debrief_due(conn, date(2027, 5, 24))
    assert due["race"] == race_plan.HV
    race_plan.save_debrief(conn, date(2027, 5, 25), ["4:58", "", "", "", "climb slower"])
    assert race_plan.debrief_due(conn, date(2027, 5, 26)) is None
    assert race_plan.debrief_due(conn, date(2027, 9, 27))["race"] == race_plan.CHATT
