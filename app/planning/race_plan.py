"""Chattanooga race plan (step 4, approved Nov 29 2026): pacing, fueling, wetsuit, debrief.

Everything reads the race config (race_profiles) and his own test results; any
number that rests on missing data says so and is marked provisional. The full
model is meant to firm up in July, after the rehearsal rides and a sweat test.

  pacing     swim: T-pace + 5 s/100 (Ironman effort), less the river current
             (the profile's 10-20% assist, unverified). Bike: heart rate capped at
             85-90% of bike LTHR (no outdoor power), never above LTHR on a roller
             for more than ~1 min; time from his recent long rides' speed less 5%
             for rollers, over 116 miles until the guide confirms. Run: heart rate
             capped at 90% of run LTHR, walking Barton Avenue and every aid
             station; time at 1.25-1.40 x threshold pace. Transitions ~15 min.
  nutrition  bike 90 g carbs/hour, run 60 g/hour, sodium 500-1,000 mg/hour until a
             sweat test, caffeine ~3 mg/kg spread over the second half, breakfast
             1.5 g/kg 3 h before, carb load 8-10 g/kg for 2 days.
  wetsuit    IRONMAN rules from the profile: legal up to 76.1°F; 76.2-83.8°F
             optional in a separate wave (no awards or slots); banned above 83.8°F.
"""
from __future__ import annotations

from datetime import date, timedelta

RACE = "IRONMAN Chattanooga"
SWIM_YD = 4224                   # 2.4 miles
IM_SWIM_OFFSET_S = 5             # per 100, over T-pace
T1_T2_MIN = 15
BIKE_HR = (0.85, 0.90)
RUN_HR_CAP = 0.90
RUN_PACE_FACTOR = (1.25, 1.40)
ROLLERS_SPEED_FACTOR = 0.95
CARBS_BIKE, CARBS_RUN = 90, 60
DEBRIEF = ["Finish time and splits: how did they compare with the plan?",
           "What went to plan (pacing, fueling, transitions)?",
           "What went wrong, and when did it start?",
           "Gut, heat, cramps or pain: anything?",
           "One thing you'll change for the next race."]


def _profile(conn) -> dict:
    r = conn.execute("""select r.race_date, r.goal_time::text as goal, p.profile from races r
                        join race_profiles p on p.race_id = r.id where r.name = %s""", (RACE,)).fetchone()
    return dict(r) if r else {}


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m // 60}:{m % 60:02d}"


# ── wetsuit ───────────────────────────────────────────────────────────────
def wetsuit(temp_f: float, rules: dict | None = None) -> dict:
    rules = rules or {"legal_max_f": 76.1, "banned_above_f": 83.8}
    legal, banned = rules["legal_max_f"], rules["banned_above_f"]
    if temp_f <= legal:
        return {"call": "wetsuit", "text": f"{temp_f:g}°F: wetsuit legal. Wear it: faster (often 3-5 min over 2.4 mi "
                                            "for an age-grouper) and more buoyant. Swimskin stays in the bag."}
    if temp_f > banned:
        return {"call": "swimskin", "text": f"{temp_f:g}°F: wetsuits banned. Swimskin in the main wave."}
    if temp_f >= 80:
        return {"call": "swimskin", "text": f"{temp_f:g}°F: wetsuit optional (separate wave, no awards or slots), but "
                                             "at 80°F+ neoprene risks overheating before a long, hot day. Swimskin "
                                             "in the main wave."}
    return {"call": "your choice", "text": f"{temp_f:g}°F: wetsuit optional. Wetsuit wave: ~3-5 min faster and "
                                           "more buoyant, but no age-group awards or slots and a later start. "
                                           "Swimskin: main wave, cooler. With a time goal and no slot ambition, "
                                           "the wetsuit wave is the faster day."}


# ── pacing ────────────────────────────────────────────────────────────────
def _recent_bike_mph(conn, today: date) -> float | None:
    r = conn.execute("""select sum(distance_m) as m, sum(coalesce(moving_s, duration_s)) as s from activities
                        where sport = 'bike' and local_date between %s and %s and coalesce(moving_s, duration_s) >= 7200
                          and distance_m > 0""", (today - timedelta(days=56), today)).fetchone()
    return (r["m"] / 1609.344) / (r["s"] / 3600) if r and r["m"] and r["s"] else None


def pacing(conn, today: date) -> dict:
    from app.periodization import zones
    zones.refresh(conn)
    cur = zones.current()
    prof = _profile(conn).get("profile") or {}
    legs, missing = {}, []
    css = ((cur.get("swim_css") or {}).get("result") or {}).get("css_s_per_100")
    assist = (prof.get("swim") or {}).get("current_assist") or {"low": 0.10, "high": 0.20}
    if css:
        still = SWIM_YD / 100 * (css + IM_SWIM_OFFSET_S) / 60
        legs["swim"] = {"min": (still * (1 - assist["high"]), still * (1 - assist["low"])),
                        "target": f"T-pace + {IM_SWIM_OFFSET_S} s per 100 ({zones.fmt_pace(css + IM_SWIM_OFFSET_S)}/100 "
                                  "effort); the current does the rest (assist unverified)."}
    else:
        missing.append("swim test (T-pace)")
    blthr = zones.bike_lthr()
    miles = ((prof.get("bike") or {}).get("miles") or {}).get("alt", 116)
    mph = _recent_bike_mph(conn, today)
    if blthr:
        lo, hi = (round(blthr * f) for f in BIKE_HR)
        target = (f"Heart rate {lo}-{hi} bpm on the flats and rollers; never above {blthr} for more than ~1 min "
                  "on a climb: ease over the top.")
    else:
        target = "Heart rate cap waits for the bike test."
        missing.append("bike test (LTHR)")
    if mph:
        m = miles / (mph * ROLLERS_SPEED_FACTOR) * 60
        legs["bike"] = {"min": (m * 0.97, m * 1.05), "target": target + f" Based on {mph:.1f} mph on recent long rides."}
    else:
        legs["bike"] = {"min": None, "target": target}
        missing.append("long rides (2 h+) for bike speed")
    rlthr = zones.run_lthr()
    tp = ((cur.get("run_lthr") or {}).get("result") or {}).get("threshold_pace_s_per_mi")
    if rlthr:
        rt = (f"Heart rate under {round(rlthr * RUN_HR_CAP)} bpm; walk Barton Avenue (both laps), the bridges' "
              "steepest bits and every aid station.")
    else:
        rt = "Heart rate cap waits for the run test."
        missing.append("run test (LTHR)")
    if tp:
        legs["run"] = {"min": tuple(26.2 * tp * f / 60 for f in RUN_PACE_FACTOR), "target": rt}
    else:
        legs["run"] = {"min": None, "target": rt}
        if "run test (LTHR)" not in missing:
            missing.append("run threshold pace")
    total = None
    if all(legs.get(k, {}).get("min") for k in ("swim", "bike", "run")):
        total = tuple(sum(legs[k]["min"][i] for k in ("swim", "bike", "run")) + T1_T2_MIN for i in (0, 1))
    out = {"legs": {k: {"time": f"{hm(v['min'][0])}-{hm(v['min'][1])}" if v.get("min") else None,
                        "target": v["target"]} for k, v in legs.items()},
           "transitions": f"~{T1_T2_MIN} min", "total": f"{hm(total[0])}-{hm(total[1])}" if total else None,
           "goal": _profile(conn).get("goal"), "missing": missing, "provisional": True}
    out["text"] = (f"Predicted {out['total']} (goal {(out['goal'] or '')[:5]})." if total
                   else "Prediction needs: " + ", ".join(missing) + ".") + " Provisional until July's rehearsals."
    return out


# ── nutrition ─────────────────────────────────────────────────────────────
def nutrition(conn, today: date, bike_h: float = 6.0, run_h: float = 4.75) -> dict:
    w = conn.execute("select weight_lb from body_metrics where weight_lb is not null and day <= %s "
                     "order by day desc limit 1", (today,)).fetchone()
    kg = (w["weight_lb"] if w else 150) / 2.2046
    sweat = conn.execute("select 1 from weekly_notes where lower(text) like '%%sweat test%%' limit 1").fetchone()
    caf = round(3 * kg / 10) * 10
    return {
        "weight_kg": round(kg, 1),
        "carb_load": f"Fri and Sat: {round(8 * kg, -1):.0f}-{round(10 * kg, -1):.0f} g carbs a day, low fibre.",
        "breakfast": f"3 h before the start: ~{round(1.5 * kg, -1):.0f} g carbs (e.g. bagels, honey, banana, "
                     "sports drink), what you rehearsed.",
        "bike": f"{CARBS_BIKE} g carbs/hour (~{round(CARBS_BIKE * bike_h, -1):.0f} g): Maurten Drink Mix 160 "
                "(40 g/bottle) + Gel 100 or Gel 160 every 30-40 min; start in the first 20 min. "
                "Take the on-course drink at the aid stations to top up.",
        "run": f"{CARBS_RUN} g carbs/hour (~{round(CARBS_RUN * run_h, -1):.0f} g): a Gel 100 every 20-25 min, "
               "cola in the last 10 miles if it sits well.",
        "sodium": ("From your sweat test." if sweat else
                   "500-1,000 mg/hour (PH 1000 in the bottles) until you do a sweat test; more in the heat."),
        "caffeine": f"~{caf} mg in total (3 mg/kg): CAF 100 at about bike hour 4 and half-way through the run.",
        "special_needs": {"bike": "2 mixed bottles, 3 gels, something savoury, spare tube and CO2.",
                          "run": "gels, salt tabs, dry socks, anti-chafe, a cola or broth if you like it."},
        "provisional": not sweat,
    }


def debrief_due(conn, today: date) -> dict | None:
    """The 5-question debrief, from race day + 1 for 10 days, until answered."""
    p = _profile(conn)
    d = p.get("race_date")
    if not d or not (d < today <= d + timedelta(days=10)):
        return None
    done = conn.execute("select 1 from weekly_notes where type = 'race_debrief' and note_date >= %s",
                        (d,)).fetchone()
    return None if done else {"race": RACE, "race_date": d, "questions": DEBRIEF}


def save_debrief(conn, today: date, answers: list[str]) -> dict:
    d = _profile(conn).get("race_date") or today
    text = "\n".join(f"{q} {a.strip()}" for q, a in zip(DEBRIEF, answers) if a and a.strip())
    if not text:
        raise ValueError("answer at least one question")
    conn.execute("""insert into weekly_notes (week_start, note_date, type, text, source)
                    values (%s, %s, 'race_debrief', %s, 'manual')""",
                 (today - timedelta(days=today.weekday()), today, f"{RACE} debrief:\n{text}"))
    conn.commit()
    return {"saved": True}


def overview(conn, today: date) -> dict:
    """Everything for the Season page's race card."""
    from app.analysis import heat_exposure, heat_strain, rollers
    prof = _profile(conn).get("profile") or {}
    return {"pacing": pacing(conn, today), "nutrition": nutrition(conn, today),
            "wetsuit_rules": (prof.get("swim") or {}).get("wetsuit_rules"),
            "water_temp_expected_f": ((prof.get("swim") or {}).get("water_temp_f") or {}).get("expected"),
            "rollers": rollers.score(conn, today), "heat_strain": heat_strain.summary(conn, today),
            "heat_exposure": heat_exposure.status(conn, today) if 6 <= today.month <= 9 else None}
