"""Bike-test signal checks from the activity's original FIT file (Dec 20 2026).

The Dec 16 FTP test read 101 W because the KICKR's power dropped out for about
half of the 20 minutes (0 W while pedalling, or no reading at all), and the
KICKR was paired to the watch twice, over ANT+ and Bluetooth. Garmin's lap
summary can't show either problem, so for a bike test the app downloads the
original file and reads:

  - every second of the 20-minute lap: power above 0, 0 W, or no reading;
  - the connected sensors: one trainer or power meter seen over two links.

``read_fit`` is the only part that touches the file format; the checks take
plain dicts so they are tested without a FIT file.
"""
from __future__ import annotations

import io
import zipfile
from datetime import datetime, timedelta

POWER_TYPES = {"bike_power", "fitness_equipment", "bike_trainer", 11, 17}   # ANT+ 11/17; names from the profile
LINKS = {"antplus": "ANT+", "bluetooth_low_energy": "Bluetooth", "bluetooth": "Bluetooth", "ant": "ANT"}
PEDALLING_RPM = 40


def _fit_bytes(blob: bytes) -> bytes:
    """Garmin's "original" download is a zip holding one .fit; accept a bare .fit too."""
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".fit"))
            return z.read(name)
    return blob


def read_fit(blob: bytes) -> dict:
    """The parts of a FIT file the checks need: laps, per-second records, sensors."""
    import fitdecode

    laps, records, devices = [], [], []
    with fitdecode.FitReader(io.BytesIO(_fit_bytes(blob)), check_crc=fitdecode.CrcCheck.DISABLED,
                             error_handling=fitdecode.ErrorHandling.IGNORE) as fit:
        for frame in fit:
            if frame.frame_type != fitdecode.FIT_FRAME_DATA:
                continue
            f = {x.name: x.value for x in frame.fields}
            if frame.name == "record" and f.get("timestamp"):
                records.append({"t": f["timestamp"], "power": f.get("power"), "cadence": f.get("cadence")})
            elif frame.name == "lap" and f.get("start_time"):
                laps.append({"start": f["start_time"], "timer_s": f.get("total_timer_time"),
                             "elapsed_s": f.get("total_elapsed_time"), "avg_power_w": f.get("avg_power")})
            elif frame.name == "device_info":
                devices.append(f)
    return {"laps": laps, "records": records, "devices": devices}


def test_lap(laps: list[dict]) -> dict | None:
    """The 20-minute effort: the same choice as fitness_tests.bike_result (an 18-22 min lap with the most power)."""
    twenty = [l for l in laps if 1080 <= (l.get("timer_s") or 0) <= 1320 and l.get("avg_power_w")]
    return max(twenty, key=lambda l: l["avg_power_w"]) if twenty else None


def power_signal(fit: dict) -> dict | None:
    """Second by second through the test lap: how much of it had a real power reading."""
    lap = test_lap(fit["laps"])
    if not lap:
        return None
    start: datetime = lap["start"]
    secs = int(round(lap.get("elapsed_s") or lap["timer_s"]))
    end = start + timedelta(seconds=secs)
    by_sec = {}
    for r in fit["records"]:
        if start <= r["t"] < end:
            by_sec[int((r["t"] - start).total_seconds())] = r
    on = [r["power"] for r in by_sec.values() if r["power"]]
    zero = [r for r in by_sec.values() if r["power"] == 0]
    missing = secs - len(by_sec) + sum(1 for r in by_sec.values() if r["power"] is None)
    dropped = len(zero) + missing
    return {
        "seconds": secs,
        "dropout_s": dropped,
        "dropout_pct": round(dropped / secs, 3) if secs else 0.0,
        "zero_pedalling_s": sum(1 for r in zero if (r["cadence"] or 0) > PEDALLING_RPM),
        "missing_s": missing,
        "signal_w": round(sum(on) / len(on)) if on else None,
    }


def _name(d: dict) -> str:
    kind = d.get("antplus_device_type") or d.get("ble_device_type") or d.get("device_type")
    what = "power meter" if kind in ("bike_power", 11) else "smart trainer"
    maker = str(d.get("manufacturer") or "").replace("_fitness", "").replace("_", " ").title()
    return f"{maker} {what}".strip()


def double_paired(devices: list[dict]) -> list[str]:
    """Trainers or power meters connected over more than one link (e.g. the KICKR over ANT+ and Bluetooth).

    The watch then has two sources for the same power and can drop between them. A device is
    recognised by maker + product (+ serial when both copies report one)."""
    groups: dict[tuple, dict] = {}
    for d in devices:
        src = d.get("source_type")
        if src not in LINKS:
            continue
        kinds = {d.get(k) for k in ("antplus_device_type", "ble_device_type", "device_type")}
        if not kinds & POWER_TYPES:
            continue
        key = (d.get("manufacturer"), d.get("product"))
        g = groups.setdefault(key, {"links": set(), "serials": set(), "dev": d})
        g["links"].add(LINKS[src])
        if d.get("serial_number"):
            g["serials"].add(d["serial_number"])
    return [f"{_name(g['dev'])} ({' and '.join(sorted(g['links']))})"
            for g in groups.values() if len(g["links"]) > 1 and len(g["serials"]) <= 1]


def check(blob: bytes) -> dict | None:
    """Both checks on one downloaded file; None if the test lap isn't in it."""
    fit = read_fit(blob)
    sig = power_signal(fit)
    if sig is None:
        return None
    return {**sig, "double_paired": double_paired(fit["devices"])}
