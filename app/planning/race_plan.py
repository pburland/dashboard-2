"""Race plans for both 2027 races (step 4 Nov 29; per race and power-first Dec 2 2026).

Each race is read from its config (races + race_profiles) and his own tests; any
number resting on missing data says so and stays provisional until the late
rehearsals (May 8 for Happy Valley, Jul/Aug for Chattanooga).

  HAPPY VALLEY (B race, May 23)   70.3, still-water swim, hilly bike (~3,400 ft)
    swim   T-pace (CSS) + 3 s/100, no current; wetsuit / swimskin by the rules
    bike   POWER FIRST (pedals by Feb 15): flats 72-78% FTP, climbs 85-90% FTP,
           never above 95% on Centre Hall; heart rate is the ceiling (bike LTHR)
    run    heart rate under 95% of run LTHR, pace as information only
    fuel   bike 75-80 g carbs/hour, run 45-50 (Patrick, Dec 2); fluids and sodium
           are a separate lever: cool day 500-750 ml/h, warm 750-1,000
    kit    cold-day and warm-day versions (decided from the forecast in race week)
  CHATTANOOGA (A race, Sep 26)     full distance, river swim with current, rollers
    bike   power 65-72% FTP, climbs under 80%, heart rate 85-90% of bike LTHR;
           the targets tighten from his Happy Valley result (see from_result)
    run    heart rate under 90% of run LTHR; walk Barton Avenue and aid stations
    fuel   bike 90, run 60 g carbs/hour
After a race: the debrief card (10 days) and the race-file analysis, saved on
the race (races.result), which then sets Chattanooga's starting targets.
"""
from __future__ import annotations

from datetime import date, timedelta

HV = "IRONMAN 70.3 Pennsylvania Happy Valley"
CHATT = "IRONMAN Chattanooga"
RACE = CHATT                                       # kept for older callers

SPEC = {
    HV: {"swim_yd": 2112, "bike_mi": 56, "run_mi": 13.1, "swim_offset_s": 3, "transitions_min": 8,
         "bike_power": {"flat": (0.72, 0.78), "climb": (0.85, 0.90), "max": 0.95}, "bike_speed_factor": 0.88,
         "run_cap": 0.95, "run_pace_factor": (1.08, 1.18), "carbs": {"bike": (75, 80), "run": (45, 50)},
         "carb_load_days": 1, "default_hours": {"bike": 3.25, "run": 2.0}},
    CHATT: {"swim_yd": 4224, "bike_mi": 116, "run_mi": 26.2, "swim_offset_s": 5, "transitions_min": 15,
            "bike_power": {"flat": (0.65, 0.72), "climb": (0.72, 0.80), "max": 0.85}, "bike_speed_factor": 0.95,
            "bike_hr": (0.85, 0.90), "run_cap": 0.90, "run_pace_factor": (1.25, 1.40),
            "carbs": {"bike": (90, 90), "run": (60, 60)}, "carb_load_days": 2,
            "default_hours": {"bike": 6.0, "run": 4.75}},
}
DEBRIEF = ["Finish time and splits: how did they compare with the plan?",
           "What went to plan (pacing, fueling, transitions)?",
           "What went wrong, and when did it start?",
           "Gut, heat, cramps or pain: anything?",
           "One thing you'll change for the next race."]


def _profile(conn, race: str = CHATT) -> dict:
    r = conn.execute("""select r.id, r.name, r.race_date, r.goal_time::text as goal, r.result, p.profile
                        from races r join race_profiles p on p.race_id = r.id where r.name = %s""", (race,)).fetchone()
    return dict(r) if r else {}


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m // 60}:{m % 60:02d}"


# ── wetsuit ───────────────────────────────────────────────────────────────
def wetsuit(temp_f: float, rules: dict | None = None) -> dict:
    rules = rules or {"legal_max_f": 76.1, "banned_above_f": 83.8}
    legal, banned = rules["legal_max_f"], rules["banned_above_f"]
    if temp_f <= legal:
        return {"call": "wetsuit", "text": f"{temp_f:g}°F: wetsuit legal. Wear it: faster and more buoyant. "
                                            "Swimskin stays in the bag."}
    if temp_f > banned:
        return {"call": "swimskin", "text": f"{temp_f:g}°F: wetsuits banned. Swimskin in the main wave."}
    if temp_f >= 80:
        return {"call": "swimskin", "text": f"{temp_f:g}°F: wetsuit optional (separate wave, no awards or slots), but "
                                             "at 80°F+ neoprene risks overheating. Swimskin in the main wave."}
    return {"call": "your choice", "text": f"{temp_f:g}°F: wetsuit optional. Wetsuit wave: a few minutes faster and "
                                           "more buoyant, but no age-group awards or slots and a later start. "
                                           "Swimskin: main wave, cooler. With no slot ambition, the wetsuit wave is "
                                           "the faster day."}


# ── pacing ────────────────────────────────────────────────────────────────
def _recent_bike_mph(conn, today: date) -> float | None:
    r = conn.execute("""select sum(distance_m) as m, sum(coalesce(moving_s, duration_s)) as s from activities
                        where sport = 'bike' and local_date between %s and %s and coalesce(moving_s, duration_s) >= 7200
                          and distance_m > 0""", (today - timedelta(days=56), today)).fetchone()
    return (float(r["m"]) / 1609.344) / (float(r["s"]) / 3600) if r and r["m"] and r["s"] else None


def _pw(ftp, rng) -> str:
    lo, hi = rng
    pct = f"{round(lo * 100)}-{round(hi * 100)}% FTP"
    return f"{round(ftp * lo)}-{round(ftp * hi)} W ({pct})" if ftp else pct


def from_result(conn) -> dict:
    """Chattanooga's starting targets, adjusted from the Happy Valley analysis (if there is one)."""
    hv = _profile(conn, HV).get("result") or {}
    a = hv.get("analysis") or {}
    out = {"source": None, "bike_power": SPEC[CHATT]["bike_power"]["flat"], "run_cap": SPEC[CHATT]["run_cap"],
           "notes": []}
    if not a:
        return out
    out["source"] = "Happy Valley result"
    if_ = (a.get("bike") or {}).get("intensity_factor")
    fade = (a.get("run") or {}).get("decoupling")
    if if_:
        # A full Ironman is ridden ~0.10-0.12 of FTP easier than a 70.3; 0.15 when the 70.3 run faded.
        cut = 0.15 if (fade is not None and fade > 0.08) else 0.12
        lo = max(0.62, min(0.70, round(if_ - cut, 2)))
        hi = min(round(lo + 0.05, 2), 0.75)
        out["bike_power"] = (lo, hi)
        out["notes"].append(f"Happy Valley bike at {if_:.2f} of FTP: Chattanooga starts at "
                            f"{round(lo * 100)}-{round(hi * 100)}%.")
    if fade is not None and fade > 0.08:
        out["run_cap"] = 0.88
        out["notes"].append(f"The Happy Valley run faded ({fade * 100:.0f}% heart-rate drift): Chattanooga's run "
                            "cap starts lower (88% of run LTHR) and the long rides add more race-pace minutes.")
    return out


def pacing(conn, today: date, race: str = CHATT) -> dict:
    from app.periodization import zones
    zones.refresh(conn)
    cur = zones.current()
    sp = SPEC[race]
    prof = _profile(conn, race).get("profile") or {}
    legs, missing = {}, []
    css = ((cur.get("swim_css") or {}).get("result") or {}).get("css_s_per_100")
    assist = (prof.get("swim") or {}).get("current_assist") or {"low": 0.0, "high": 0.0}
    if css:
        still = sp["swim_yd"] / 100 * (css + sp["swim_offset_s"]) / 60
        span = (still * (1 - assist["high"]), still * (1 - assist["low"])) if assist["high"] else (still * 0.98, still * 1.04)
        legs["swim"] = {"min": span,
                        "target": f"CSS + {sp['swim_offset_s']} s per 100 ({zones.fmt_pace(css + sp['swim_offset_s'])}"
                                  f"/100 effort)" + ("; the current does the rest (unverified)." if assist["high"]
                                                     else "; still water, sight every 6-8 strokes.")}
    else:
        missing.append("swim CSS test")
    ftp = ((cur.get("bike_ftp") or {}).get("result") or {}).get("ftp_w")
    blthr = zones.bike_lthr()
    adj = from_result(conn) if race == CHATT else None
    bp = dict(sp["bike_power"]) | ({"flat": adj["bike_power"]} if adj and adj["source"] else {})
    ceiling = f"heart rate never above {blthr} bpm" if blthr else "heart rate ceiling after the bike test"
    cap_w = f"{round(ftp * bp['max'])} W" if ftp else f"{round(bp['max'] * 100)}% of FTP"
    target = (f"Power first: flats {_pw(ftp, bp['flat'])}, climbs {_pw(ftp, bp['climb'])}, never above "
              f"{cap_w} even on the steepest pitch; {ceiling}.")
    if race == HV:
        target += " Centre Hall (~3 mi at ~5%): settle at the climb range, ease over the top, recover on the descent."
    if not ftp:
        missing.append("bike FTP test")
    miles = sp["bike_mi"] if race == HV else ((prof.get("bike") or {}).get("miles") or {}).get("alt", 116)
    mph = _recent_bike_mph(conn, today)
    if mph:
        m = miles / (mph * sp["bike_speed_factor"]) * 60
        legs["bike"] = {"min": (m * 0.97, m * 1.05), "target": target + f" Based on {mph:.1f} mph on recent long rides."}
    else:
        legs["bike"] = {"min": None, "target": target}
        missing.append("long rides (2 h+) for bike speed")
    rlthr = zones.run_lthr()
    cap = adj["run_cap"] if adj and adj["source"] else sp["run_cap"]
    tp = ((cur.get("run_lthr") or {}).get("result") or {}).get("threshold_pace_s_per_mi")
    if rlthr:
        rt = f"Heart rate under {round(rlthr * cap)} bpm; pace is information only."
        rt += (" Walk Barton Avenue (both laps) and every aid station." if race == CHATT else
               " Rolling, sun-exposed campus loops: cap the climbs, cool at every aid station even on a cool day.")
    else:
        rt = "Heart rate cap waits for the run test."
        missing.append("run test (LTHR)")
    if tp:
        legs["run"] = {"min": tuple(sp["run_mi"] * tp * f / 60 for f in sp["run_pace_factor"]), "target": rt}
    else:
        legs["run"] = {"min": None, "target": rt}
        if "run test (LTHR)" not in missing:
            missing.append("run threshold pace")
    total = None
    if all(legs.get(k, {}).get("min") for k in ("swim", "bike", "run")):
        total = tuple(sum(legs[k]["min"][i] for k in ("swim", "bike", "run")) + sp["transitions_min"] for i in (0, 1))
    goal = _profile(conn, race).get("goal")
    out = {"race": race, "legs": {k: {"time": f"{hm(v['min'][0])}-{hm(v['min'][1])}" if v.get("min") else None,
                                      "target": v["target"]} for k, v in legs.items()},
           "transitions": f"~{sp['transitions_min']} min", "total": f"{hm(total[0])}-{hm(total[1])}" if total else None,
           "goal": goal, "missing": missing, "provisional": True, "from_result": adj["notes"] if adj else []}
    rehearsal = "the May 8 race simulation" if race == HV else "July's rehearsals"
    out["text"] = ((f"Predicted {out['total']}" + (f" (goal {goal[:5]})" if goal else "") + ".") if total
                   else "Prediction needs: " + ", ".join(missing) + ".") + f" Provisional until {rehearsal}."
    return out


# ── nutrition ─────────────────────────────────────────────────────────────
def nutrition(conn, today: date, race: str = CHATT, bike_h: float | None = None, run_h: float | None = None) -> dict:
    sp = SPEC[race]
    bike_h = bike_h or sp["default_hours"]["bike"]
    run_h = run_h or sp["default_hours"]["run"]
    w = conn.execute("select weight_lb from body_metrics where weight_lb is not null and day <= %s "
                     "order by day desc limit 1", (today,)).fetchone()
    kg = (float(w["weight_lb"]) if w else 150) / 2.2046
    sweat = conn.execute("select 1 from weekly_notes where lower(text) like '%%sweat test%%' limit 1").fetchone()
    caf = round(3 * kg / 10) * 10
    (b_lo, b_hi), (r_lo, r_hi) = sp["carbs"]["bike"], sp["carbs"]["run"]
    rng = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}-{hi}"                         # noqa: E731
    days = "Saturday" if sp["carb_load_days"] == 1 else "Friday and Saturday"
    out = {
        "weight_kg": round(kg, 1),
        "carb_load": f"{days}: {round(8 * kg, -1):.0f}-{round(10 * kg, -1):.0f} g carbs a day, low fibre.",
        "breakfast": f"3 h before the start: ~{round(1.5 * kg, -1):.0f} g carbs (e.g. bagels, honey, banana, "
                     "sports drink), what you rehearsed.",
        "bike": f"{rng(b_lo, b_hi)} g carbs/hour (~{round(b_hi * bike_h, -1):.0f} g): carry your own (Maurten Drink "
                "Mix 160 bottles + Gel 100s) so the plan never depends on an aid station; the course's Maurten and "
                "PH 1000 are top-ups. Start in the first 20 min.",
        "run": f"{rng(r_lo, r_hi)} g carbs/hour (~{round(r_hi * run_h, -1):.0f} g): a Gel 100 every 25-30 min, "
               "cola late if it sits well.",
        "fluids": "Separate lever from carbs: cool day ~500-750 ml/hour, warm day 750-1,000; drink to thirst on top.",
        "sodium": ("From your sweat test." if sweat else
                   "500-1,000 mg/hour (PH 1000 in the bottles) until you do a sweat test; more in the heat."),
        "caffeine": f"~{caf} mg in total (3 mg/kg): CAF 100 late on the bike and half-way through the run.",
        "special_needs": ({"bike": "2 mixed bottles, 3 gels, something savoury, spare tube and CO2.",
                           "run": "gels, salt tabs, dry socks, anti-chafe, a cola or broth if you like it."}
                          if race == CHATT else None),
        "provisional": not sweat,
    }
    return out


def kit(race: str) -> dict | None:
    """Cold-day and warm-day kit (Happy Valley's wide May weather band)."""
    if race != HV:
        return None
    return {"cold": "Low 50s or rain: arm warmers and a vest or gilet for the first hour of the bike (in the T1 bag), "
                    "full-finger gloves optional, socks; wetsuit almost certainly legal. Warm up well on the shuttle side.",
            "warm": "Mid-to-high 70s, humid: tri suit only, sunscreen, cap and ice/water over the head on the run; "
                    "more fluid and sodium; wetsuit may be optional (swimskin).",
            "decide": "Pick in race week from the State College forecast; pack both."}


# ── after the race ───────────────────────────────────────────────────────
def debrief_due(conn, today: date) -> dict | None:
    """The 5-question debrief for the latest race in the last 10 days, until answered."""
    for race in (HV, CHATT):
        d = _profile(conn, race).get("race_date")
        if not d or not (d < today <= d + timedelta(days=10)):
            continue
        done = conn.execute("select 1 from weekly_notes where type = 'race_debrief' and note_date >= %s and text like %s",
                            (d, f"{race}%")).fetchone()
        if not done:
            return {"race": race, "race_date": d, "questions": DEBRIEF}
    return None


def save_debrief(conn, today: date, answers: list[str], race: str | None = None) -> dict:
    due = debrief_due(conn, today)
    race = race or (due and due["race"]) or CHATT
    text = "\n".join(f"{q} {a.strip()}" for q, a in zip(DEBRIEF, answers) if a and a.strip())
    if not text:
        raise ValueError("answer at least one question")
    conn.execute("""insert into weekly_notes (week_start, note_date, type, text, source)
                    values (%s, %s, 'race_debrief', %s, 'manual')""",
                 (today - timedelta(days=today.weekday()), today, f"{race} debrief:\n{text}"))
    conn.commit()
    return {"saved": True, "race": race}


def analyze(conn, race: str, today: date) -> dict | None:
    """Race-file analysis: the race-day swim, bike and run files against the plan. Saved on
    races.result.analysis. Garmin multisport files that arrive as one activity are reported, not split."""
    p = _profile(conn, race)
    d = p.get("race_date")
    if not d or today <= d:
        return None
    acts = conn.execute("""select id, sport, title, distance_m, coalesce(moving_s, duration_s) as s, avg_hr, max_hr,
                                  avg_power_w, norm_power_w, decoupling, elevation_gain_m
                           from activities where local_date = %s order by start_local""", (d,)).fetchall()
    if not acts:
        return None
    by = {a["sport"]: a for a in acts if a["sport"] in ("swim", "bike", "run")}
    from app.periodization import zones
    zones.refresh(conn)
    ftp = ((zones.current().get("bike_ftp") or {}).get("result") or {}).get("ftp_w")
    blthr, rlthr = zones.bike_lthr(), zones.run_lthr()
    sp = SPEC[race]
    out, notes = {"race": race, "date": str(d)}, []
    if not by and any(a["sport"] == "other" for a in acts):
        out["note"] = ("Garmin saved the race as one multisport activity; splitting it into legs needs a small change "
                       "to the Garmin import (not made: the import is left alone unless you say so).")
    if "swim" in by:
        s = by["swim"]
        out["swim"] = {"minutes": round(s["s"] / 60, 1),
                       "pace_per_100yd": round(s["s"] / ((s["distance_m"] or 1) / 0.9144) * 100) if s["distance_m"] else None}
    if "bike" in by:
        b = by["bike"]
        np_ = b["norm_power_w"] or b["avg_power_w"]
        bike = {"minutes": round(b["s"] / 60, 1), "avg_hr": b["avg_hr"], "np_w": np_,
                "intensity_factor": round(np_ / ftp, 2) if (np_ and ftp) else None,
                "climb_m": b["elevation_gain_m"]}
        if bike["intensity_factor"]:
            lo, hi = sp["bike_power"]["flat"]
            word = "above" if bike["intensity_factor"] > hi + 0.04 else "on" if bike["intensity_factor"] >= lo else "under"
            notes.append(f"Bike at {bike['intensity_factor']:.2f} of FTP: {word} plan ({round(lo*100)}-{round(hi*100)}%).")
        if blthr and b["avg_hr"]:
            bike["avg_hr_pct_lthr"] = round(b["avg_hr"] / blthr, 2)
        laps = conn.execute("select avg_hr from laps where activity_id = %s and avg_hr is not null order by lap_index",
                            (b["id"],)).fetchall()
        if blthr and laps:
            over = sum(1 for l in laps if l["avg_hr"] > blthr)
            bike["laps_over_hr_ceiling"] = over
            if over:
                notes.append(f"{over} bike lap(s) averaged above your heart-rate ceiling ({blthr}): likely the climbs.")
        out["bike"] = bike
    if "run" in by:
        r = by["run"]
        run = {"minutes": round(r["s"] / 60, 1), "avg_hr": r["avg_hr"], "decoupling": r["decoupling"]}
        if rlthr and r["avg_hr"]:
            run["avg_hr_pct_lthr"] = round(r["avg_hr"] / rlthr, 2)
            if r["avg_hr"] > rlthr * sp["run_cap"]:
                notes.append(f"Run heart rate averaged above the cap ({round(rlthr * sp['run_cap'])}).")
        if r["decoupling"] is not None:
            notes.append(f"Run heart-rate drift {r['decoupling'] * 100:.0f}%"
                         + (": a fade, so pacing or fueling earlier in the day needs a look." if r["decoupling"] > 0.08
                            else ": held together well."))
        out["run"] = run
    legs = [out[k]["minutes"] for k in ("swim", "bike", "run") if k in out]
    if len(legs) == 3:
        out["moving_minutes"] = round(sum(legs), 1)
    out["notes"] = notes
    res = dict(p.get("result") or {}) | {"analysis": out}
    from psycopg.types.json import Jsonb
    conn.execute("update races set result = %s where id = %s", (Jsonb(res), p["id"]))
    conn.commit()
    return out


def overview(conn, today: date) -> dict:
    """Everything for the Season page's race cards: one per upcoming (or just-finished) race."""
    from app.analysis import heat_exposure, heat_strain, rollers
    races = []
    for race in (HV, CHATT):
        p = _profile(conn, race)
        if not p or (p["race_date"] and p["race_date"] < today - timedelta(days=21)):
            continue
        prof = p.get("profile") or {}
        races.append({"name": race, "date": p["race_date"], "pacing": pacing(conn, today, race),
                      "nutrition": nutrition(conn, today, race), "kit": kit(race),
                      "wetsuit_rules": (prof.get("swim") or {}).get("wetsuit_rules"),
                      "water_temp_expected_f": ((prof.get("swim") or {}).get("water_temp_f") or {}).get("expected"),
                      "analysis": (p.get("result") or {}).get("analysis")})
    first = races[0] if races else {}
    return {"races": races,
            # kept for the older single-race card
            "pacing": first.get("pacing"), "nutrition": first.get("nutrition"),
            "wetsuit_rules": first.get("wetsuit_rules"), "water_temp_expected_f": first.get("water_temp_expected_f"),
            "rollers": rollers.score(conn, today), "heat_strain": heat_strain.summary(conn, today),
            "heat_exposure": heat_exposure.status(conn, today) if 6 <= today.month <= 9 else None}
