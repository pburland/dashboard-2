"""Bike FTP tests with a bad power signal are thrown out (Dec 20 2026).

The test file is built here to the pattern of Patrick's Dec 16 test (no personal data is committed:
.gitignore keeps *.fit out): a 20-minute lap of 1,200 s with 622 s of power (165 W), 495 s at 0 W
(204 of them pedalling) and 83 s with no reading, and the KICKR listed twice, over ANT+ and Bluetooth.
The hand analysis of the real file found the same counts.
"""
import io
from datetime import date, datetime, timedelta, timezone
from functools import cache

from app import fitness_tests as ft
from app.ingest import fit_power, garmin as g
from tests.test_ingest import needs_db
from tests.test_zones_system import _test_session, conn, lap  # noqa: F401  (fixture)

T0 = datetime(2026, 12, 16, 23, 4, 3, tzinfo=timezone.utc)


def dec16_seconds():
    """(second, power, cadence) for the 20 minutes, the dropouts scattered through it; 43 s have no record."""
    import random
    kinds = ["on"] * 622 + ["zero_pedalling"] * 204 + ["zero"] * 291 + ["no_power"] * 40 + ["no_record"] * 43
    random.Random(16).shuffle(kinds)
    row = {"on": (165, 85), "zero_pedalling": (0, 80), "zero": (0, 0), "no_power": (None, None)}
    return [(s, *row[k]) for s, k in enumerate(kinds) if k != "no_record"]


SECONDS = dec16_seconds()


@cache
def dec16_fit() -> bytes:
    from fit_tool.fit_file_builder import FitFileBuilder
    from fit_tool.profile.messages.device_info_message import DeviceInfoMessage
    from fit_tool.profile.messages.file_id_message import FileIdMessage
    from fit_tool.profile.messages.lap_message import LapMessage
    from fit_tool.profile.messages.record_message import RecordMessage
    from fit_tool.profile.profile_type import FileType, Manufacturer, SourceType
    ms = lambda t: int(t.timestamp() * 1000)                    # noqa: E731
    b = FitFileBuilder(auto_define=True)
    m = FileIdMessage()
    m.type, m.manufacturer, m.time_created = FileType.ACTIVITY, Manufacturer.GARMIN.value, ms(T0)
    b.add(m)
    for src, kind in ((SourceType.ANTPLUS, 17), (SourceType.BLUETOOTH_LOW_ENERGY, 11)):
        d = DeviceInfoMessage()
        d.timestamp, d.manufacturer, d.product, d.source_type = ms(T0), Manufacturer.WAHOO_FITNESS.value, 40, src
        d.device_type, d.serial_number = kind, 263240985
        b.add(d)
    for s, p, c in SECONDS:
        r = RecordMessage()
        r.timestamp = ms(T0 + timedelta(seconds=s))
        if p is not None:
            r.power, r.cadence = p, c
        b.add(r)
    l = LapMessage()                                             # noqa: E741
    l.timestamp, l.start_time, l.total_timer_time, l.total_elapsed_time = ms(T0 + timedelta(seconds=1200)), ms(T0), 1200.0, 1200.0
    l.avg_power = 101
    b.add(l)
    return b.build().to_bytes()


def kickr(src, **kind):
    return {"source_type": src, "manufacturer": "wahoo_fitness", "product": 40, "serial_number": 263240985, **kind}


def test_dec16_file_reads_as_half_dropouts_and_a_double_paired_kickr():
    sig = fit_power.check(dec16_fit())
    assert (sig["seconds"], sig["dropout_s"], sig["missing_s"], sig["zero_pedalling_s"]) == (1200, 578, 83, 204)
    assert sig["dropout_pct"] == 0.482 and sig["signal_w"] == 165
    assert sig["double_paired"] == ["Wahoo smart trainer (ANT+ and Bluetooth)"]


def test_the_zipped_original_download_reads_the_same():
    import io
    import zipfile
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("25419385362_ACTIVITY.fit", dec16_fit())
    assert fit_power.check(z.getvalue())["dropout_s"] == 578


def test_one_connection_or_a_double_paired_heart_strap_is_not_flagged():
    assert fit_power.double_paired([kickr("antplus", antplus_device_type="fitness_equipment")]) == []
    hr = [{"source_type": s, "manufacturer": "garmin", "product": 3, "antplus_device_type": "heart_rate"}
          for s in ("antplus", "bluetooth_low_energy")]
    assert fit_power.double_paired(hr) == []
    local = [kickr("local", device_type=11), kickr("antplus", antplus_device_type="bike_power")]
    assert fit_power.double_paired(local) == []
    both = [kickr("antplus", antplus_device_type="fitness_equipment"), kickr("bluetooth_low_energy", device_type=11)]
    assert fit_power.double_paired(both) == ["Wahoo smart trainer (ANT+ and Bluetooth)"]


def test_dropouts_make_the_test_invalid_and_name_the_double_pairing():
    r = {"ftp_w": 96, "test_power_w": 101, "hr_coverage": 1.0, "bike_lthr": 153, "signal": fit_power.check(dec16_fit())}
    why = ft.invalid_reason("bike_ftp", r, None, 8)
    assert why.startswith("power dropped out for 10 of the 20 minutes (48%") and "101 W average is too low" in why
    assert "165 W" in why and "Wahoo smart trainer (ANT+ and Bluetooth) was paired to the watch twice" in why


def test_a_clean_signal_counts():
    sig = {"seconds": 1200, "dropout_s": 20, "dropout_pct": 0.017, "signal_w": 172, "double_paired": []}
    r = {"ftp_w": 162, "test_power_w": 170, "hr_coverage": 1.0, "signal": sig}
    assert ft.invalid_reason("bike_ftp", r, None, 9) is None


def test_without_the_file_a_high_lap_vi_is_read_as_dropouts():
    laps = [{"lap_index": 1, "distance_m": 0, "duration_s": 1200, "avg_hr": 161, "max_hr": 179,
             "avg_power_w": 101, "norm_power_w": 136}]
    r = ft.bike_result(laps)
    assert r["test_np_w"] == 136
    assert "1.35x the average" in ft.invalid_reason("bike_ftp", r, None, 8)
    laps[0] |= {"avg_power_w": 160, "norm_power_w": 166}
    assert ft.invalid_reason("bike_ftp", ft.bike_result(laps), None, 8) is None


def test_garmin_lap_normalized_power_is_parsed():
    (l,) = g.parse_laps({"lapDTOs": [{"lapIndex": 11, "duration": 1200.0, "averagePower": 101.0,
                                      "normalizedPower": 136.0}]})
    assert l["norm_power_w"] == 136.0


@needs_db
def test_process_reads_the_fit_file_for_a_bike_test(conn):  # noqa: F811
    d = date(2026, 12, 16)
    _test_session(conn, d, "bike", [lap(0, 0, 1200, 130, 110), lap(1, 0, 1200, 161, 101)])
    asked = []
    (t,) = ft.process(conn, d, fetch_fit=lambda ext: asked.append(ext) or dec16_fit())
    assert asked == [f"t{d}bike"]
    assert t["status"] == "invalid" and "dropped out" in t["reason"] and t["result"]["signal"]["signal_w"] == 165
    assert conn.execute("select 1 from plan_events where sport = 'bike' and event_date = %s",
                        (d + timedelta(days=7),)).fetchone()


@needs_db
def test_a_failed_download_still_reads_the_test(conn):  # noqa: F811
    d = date(2026, 12, 16)
    _test_session(conn, d, "bike", [lap(0, 0, 1200, 130, 110), lap(1, 0, 1200, 165, 170)])

    def broken(ext):
        raise RuntimeError("Garmin said no")
    (t,) = ft.process(conn, d, fetch_fit=broken)
    assert t["status"] == "applied" and t["result"]["ftp_w"] == 162 and "signal" not in t["result"]


def test_test_cards_and_watch_workouts_carry_the_pre_test_checklist():
    s = [{"sport": "bike", "status": "planned", "structure": {"gen_key": "bike:test#1"}},
         {"sport": "bike", "status": "planned", "structure": {"gen_key": "bike:easy#1"}},
         {"sport": "run", "status": "done", "structure": {"gen_key": "run:test#1"}}]
    ft.attach_checklists(s)
    assert any("once only" in x for x in s[0]["structure"]["pre_test"])
    assert "pre_test" not in s[1]["structure"] and "pre_test" not in s[2]["structure"]
    from app.integrations import garmin_push as gp
    w = gp.build({"sport": "bike", "plan_date": date(2027, 1, 26), "title": "Bike test", "duration_min": 70,
                  "max_zone": "Z4", "structure": {"gen_key": "bike:test#1"}, "notes": ""})
    assert w["description"].startswith("Before you start: Pair the KICKR to the watch once only")
    sw = gp.build({"sport": "swim", "plan_date": date(2027, 1, 26), "title": "Swim test: 400 + 200", "duration_min": 45,
                   "max_zone": "Z4", "structure": {"gen_key": "swim:test#1"}, "notes": ""})
    assert sw["description"].startswith("Before you start: Check the watch's pool length")
