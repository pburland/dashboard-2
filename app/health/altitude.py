"""Altitude mode for Cotopaxi (feature 5, approved Nov 29-30 2026).

A travel stop at 2,500 m or higher (travel.altitude_m) is altitude mode:
  * no workouts are planned (Patrick: acclimatization and trek days are logged
    as easy "altitude hiking" in Garmin; summit and travel days are rest);
  * the relapse watch ignores RHR and HRV there (altitude raises resting HR and
    lowers HRV in everyone) and stays on for 14 days after, even past the 70.3;
  * Today shows each morning's resting HR and HRV against his sea-level baseline,
    with plain thresholds: up to +10 bpm is expected in the first days; +20 or
    rising day after day, or a headache with nausea, means stay put or go down
    and tell the guide. That is guidance, never a diagnosis.
  * the 5 days after return are easy (travel_fatigue), then normal training.
"""
from __future__ import annotations

from datetime import date, timedelta

ALTITUDE_M = 2500
WATCH_DAYS_AFTER = 14


def stops(conn) -> list[dict]:
    return conn.execute("select * from travel where coalesce(altitude_m, 0) >= %s order by start_date",
                        (ALTITUDE_M,)).fetchall()


def days_at_altitude(conn) -> set[date]:
    out = set()
    for r in stops(conn):
        out |= {r["start_date"] + timedelta(days=i) for i in range((r["end_date"] - r["start_date"]).days + 1)}
    return out


def watch_extended_to(conn) -> date | None:
    """The relapse watch stays on until this day after the latest altitude trip."""
    s = stops(conn)
    return max(r["end_date"] for r in s) + timedelta(days=WATCH_DAYS_AFTER) if s else None


def status(conn, today: date) -> dict | None:
    """Altitude mode for Today, while at altitude (None otherwise)."""
    trip = next((r for r in stops(conn) if r["start_date"] <= today <= r["end_date"]), None)
    if not trip:
        return None
    base = (conn.execute("select resting_hr_baseline from profile where id = 1").fetchone() or {}).get(
        "resting_hr_baseline")
    rows = conn.execute("""select day, resting_hr, hrv_ms from recovery where day between %s and %s order by day""",
                        (trip["start_date"], today)).fetchall()
    hrv_base = conn.execute("""select avg(hrv_ms) as v from recovery where day between %s and %s""",
                            (trip["start_date"] - timedelta(days=30), trip["start_date"] - timedelta(days=1))
                            ).fetchone()["v"]
    days = [{"day": r["day"], "resting_hr": r["resting_hr"], "hrv_ms": r["hrv_ms"],
             "rhr_rise": (r["resting_hr"] - base) if (base and r["resting_hr"]) else None} for r in rows]
    rises = [x["rhr_rise"] for x in days if x["rhr_rise"] is not None]
    if rises and (rises[-1] >= 20 or (len(rises) >= 3 and rises[-1] > rises[-2] > rises[-3] and rises[-1] >= 12)):
        advice = ("Resting HR is well up and/or still rising: don't go higher today. Rest, drink, and tell your "
                  "guide; a headache with nausea or unusual breathlessness means go down.")
    else:
        advice = ("Expected at altitude: resting HR up to ~10 bpm over baseline and lower HRV for the first days. "
                  "Hike easy, eat and drink well; log hikes in Garmin.")
    n = (today - trip["start_date"]).days + 1
    return {"place": trip["place"], "altitude_m": trip["altitude_m"], "day": n,
            "days": (trip["end_date"] - trip["start_date"]).days + 1, "baseline_rhr": base,
            "baseline_hrv": round(float(hrv_base)) if hrv_base else None, "readings": days, "advice": advice}
