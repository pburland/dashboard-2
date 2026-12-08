-- 2026-12-02: the B race is DECIDED: IRONMAN 70.3 Pennsylvania Happy Valley, Sun May 23 2027 (Patrick's answers, Dec 2).
-- Archive (not delete) the Puerto Rico / Texas branch; the season, calories, lifting calendar, swim
-- test, test rounds, open items, race-week checklist and the race trip are re-derived from both races.

-- ── races ───────────────────────────────────────────────────────────────
update races set status = 'superseded', notes = coalesce(notes, '') || ' 2026-12-02: superseded by 70.3 Happy Valley (May 23).'
 where name in ('IRONMAN 70.3 Puerto Rico', 'IRONMAN 70.3 Texas') and status <> 'superseded';
insert into races (name, race_date, distance, priority, status, notes)
select 'IRONMAN 70.3 Pennsylvania Happy Valley', '2027-05-23', '70.3', 2, 'planned',
       'B race (decided Dec 2 2026). Hilly bike (~3,400 ft). State College, PA. Not registered yet (open item).'
 where not exists (select 1 from races where name = 'IRONMAN 70.3 Pennsylvania Happy Valley');
insert into race_profiles (race_id, profile, checklist)
select id, '{"edition": "5th (inaugural Jul 2 2023; 2024 Jun 30; 2026 Jun 14 as North American Championship)", "series": "IRONMAN Pro Series stop (2,500 pts)", "championship_2027": {"value": "North American Championship?", "verify": true, "note": "one third-party source claims it; not confirmed on ironman.com"}, "location": "State College, PA", "swim": {"miles": 1.2, "km": 1.9, "venue": "Foster Joseph Sayers Reservoir, Bald Eagle State Park, Howard, PA", "format": {"value": "single loop, beach start and finish", "verify": true, "note": "course page: two right turns; 2024 guide: clockwise triangle"}, "start": "rolling self-seeded beach start", "current": "none: still-water reservoir (targets are still-water)", "water_temp_f": {"expected": 76, "low": 71, "high": 77, "verify": true, "history": [{"year": 2024, "f": 77}, {"year": 2025, "f": 71}]}, "wetsuit_rules": {"legal_max_f": 76.1, "optional_band_f": [76.1, 83.8], "banned_above_f": 83.8, "verify": true, "note": "confirm the 2027 ruling in the athlete guide"}, "start_time": {"value": "AG 7:05 AM (2026)", "verify": true}, "plan": "pack wetsuit AND swimskin; decide on race morning"}, "bike": {"miles": {"expected": 56, "verify": false}, "km": 90, "route": "point-to-point: Bald Eagle State Park (T1) -> Beaver Stadium (T2)", "elevation_m": {"low": 864, "high": 1097, "anchor": 1036, "verify": true, "sources": ["2024 athlete guide 3,400 ft (~1,036 m)", "fe26 1,097 m", "metrica 864 m", "triathlon.mx ~1,055 m"]}, "terrain": "first ~20 mi flat to rolling, then punchy rollers and climbs", "named_climbs": {"value": ["Beaver Bluff (early)", "Old Main Grind (middle)", "Nittany Summit (late)"], "alt": ["Hubler''s Ridge Road", "Centre Hall Mountain"], "verify": true, "note": "course-page names may be rebrands of the 2024 guide''s names"}, "signature_climb": {"name": "Centre Hall / Nittany Summit", "miles": 3, "avg_grade_pct": 5, "max_grade_pct": [7, 9], "after": "technical descent with an enforced speed limit"}, "finish_approach": "final ~8 km uphill drag to Beaver Stadium, short University Drive rollers", "surface": "100% paved, quiet country roads", "wind": "valley crosswinds 8-16 km/h, prevailing SW ~4.5 m/s", "indoor": "ROUVY has the official course"}, "run": {"miles": 13.1, "laps": 2, "route": "Penn State campus, through the Beaver Stadium tunnel", "surface": "asphalt/concrete, minimal shade", "elevation_m": {"low": 114, "high": 170, "verify": true, "sources": ["metrica 114 m", "fe26 / triathlon.mx ~170 m"]}, "finish": {"value": "outside or inside Beaver Stadium", "verify": true, "note": "course page: just outside (revamped course); marketing: inside; 2023-2026 inside at the 50"}, "aid_stations": "about every mile: water, PF&H, cola, Maurten, pretzels, chips, bananas, oranges"}, "weather": {"official": {"high_f": 62, "low_f": 50, "water_f": 76}, "history": [{"year": 2024, "high_f": 77, "low_f": 57, "water_f": 77}, {"year": 2025, "high_f": 57, "low_f": 46, "water_f": 71}, {"year": 2026, "high_f": 51, "low_f": 46, "note": "cold front, afternoon storms"}], "climatology": {"air_f": [52, 72], "wind": "SW 4.5 m/s"}, "scenarios": {"cold": "low 50s, rain possible: arm warmers / vest", "warm": "mid-to-high 70s, humid, afternoon storms possible"}, "heat_risk": "low-moderate (vs high for Chattanooga)", "altitude_m": [328, 900]}, "cutoffs": {"provisional": true, "verify": true, "swim": "1:10 after the last athlete starts", "bike": "dismount line 6 h after the last athlete starts; intermediate ~mile 31.3 (11:40 AM in 2024)", "total": "8:30 after the last athlete starts", "transitions": "close 10 min after swim and bike cutoffs", "note": "2024 guide and 2026 reports"}, "fuel_on_course": {"gels": ["Maurten GEL 100", "Maurten GEL 100 CAF 100", "Maurten Solid 160"], "hydration": "Precision Fuel & Hydration PH 1000 (1,000 mg sodium/L)", "bike_aid": "every 12-15 mi", "note": "carbs and fluids/sodium are separate levers"}, "travel": {"mode": "drive", "hours": [4, 4.5], "miles": [200, 215], "routes": ["I-66 / I-81 / I-99", "I-270 / US-15 / Harrisburg / I-81 / I-99"], "route": null, "arrive": "Thu May 20", "leave": "Tue May 25", "transitions": "split: T1 Bald Eagle State Park, T2 Beaver Stadium (~25 min apart)", "shuttles": {"value": "T2 -> T1, 4:00-6:00 AM race morning (2026)", "verify": true}, "saturday": {"value": "bike check-in at T1 9 AM-5 PM; run bag at T2; athlete check-in (2026)", "verify": true}}, "registration": {"status": "open item", "price_usd": [509, 553], "usat": "one-day add-on", "flex": "Flex90 eligible", "note": "2026 sold out; general entry open Dec 1 2026"}, "plan_assumptions": {"b_race": true, "taper": "1 week + race week", "decided": "2026-12-02"}}'::jsonb, '[{"item": "Race date Sun May 23 2027", "status": "verified", "source": "ironman.com", "verified_on": "2026-12-01"}, {"item": "2027 North American Championship status", "status": "unverified", "source": null, "verified_on": null}, {"item": "Swim course shape (two right turns vs clockwise triangle)", "status": "unverified", "source": null, "verified_on": null}, {"item": "Water temperature and the 2027 wetsuit ruling", "status": "unverified", "source": null, "verified_on": null}, {"item": "2027 start times", "status": "unverified", "source": null, "verified_on": null}, {"item": "Bike elevation (864-1,097 m; anchor 3,400 ft)", "status": "unverified", "source": null, "verified_on": null}, {"item": "Bike climb names (Nittany Summit etc. vs Hubler''s Ridge / Centre Hall)", "status": "unverified", "source": null, "verified_on": null}, {"item": "Run finish inside or outside Beaver Stadium", "status": "unverified", "source": null, "verified_on": null}, {"item": "Run elevation (114-170 m)", "status": "unverified", "source": null, "verified_on": null}, {"item": "Cutoffs (swim, bike incl. intermediate, total)", "status": "unverified", "source": null, "verified_on": null}, {"item": "Aid-station nutrition brands", "status": "unverified", "source": null, "verified_on": null}, {"item": "Check-in, bike check-in hours and race-morning shuttles", "status": "unverified", "source": null, "verified_on": null}]'::jsonb from races where name = 'IRONMAN 70.3 Pennsylvania Happy Valley'
on conflict (race_id) do update set profile = excluded.profile, checklist = excluded.checklist;

-- Season rewrite from 2026-12-14: version 'pa' (generated by app/planning/season.py).
-- The period running on that day ends the day before; later periods are replaced.
update planned_workouts set phase_id = null where phase_id in (select id from phases where start_date >= '2026-12-14');
delete from phase_days where phase_id in (select id from phases where start_date >= '2026-12-14');
delete from phases where start_date >= '2026-12-14';
update phases set end_date = date '2026-12-14' - 1 where start_date < '2026-12-14' and end_date >= '2026-12-14';

insert into phases (name, kind, start_date, end_date, note) values
  ('Base 3', 'base', '2026-12-14', '2027-01-31', 'Muscle block 1: lifting 3x/wk (hypertrophy), calorie surplus. Aerobic volume; tests Dec 16/18/19.'),
  ('Base 4 (hills)', 'base', '2027-02-01', '2027-03-28', 'Max-strength block (heavy 3-5 reps, to Apr 11). Hills and low-cadence torque start; long rides hilly. Cotopaxi (March, ~8 days) sits here: altitude mode, then 5 easy days. Surplus to Feb 28, then maintenance.'),
  ('Build 1 (70.3)', 'build', '2027-03-29', '2027-04-18', 'Climbing intervals (ROUVY Happy Valley course), hilly bricks, run tempo. Lifting 2x/wk: max strength to Apr 11, then maintenance.'),
  ('Build 2 (70.3)', 'build', '2027-04-19', '2027-05-02', 'Race-specific: Centre Hall climb repeats, hilly bricks. First wetsuit lake swim (~Apr 30). Calories at maintenance.'),
  ('70.3 race prep', 'peak', '2027-05-03', '2027-05-09', 'Last week of Build 2, kept hard on purpose (not a recovery week): Centre Hall repeats, the race-simulation brick Sat May 8, second wetsuit lake swim.'),
  ('70.3 taper', 'peak', '2027-05-10', '2027-05-16', 'B-race taper: half lifting volume, last heavy legs Thu May 13. Sauna or hot bath 3-4x this week and next.'),
  ('70.3 race week', 'race', '2027-05-17', '2027-05-23', 'IRONMAN 70.3 Pennsylvania Happy Valley (B race), Sun May 23. Drive to State College Thursday; Saturday bike check-in at T1 and run bag at T2; shuttles T2 -> T1 4-6 AM race morning.'),
  ('Recovery after the 70.3', 'transition', '2027-05-24', '2027-05-30', 'Easy week (in State College to Tue May 25). Race debrief and race-file analysis.'),
  ('Ironman base', 'base', '2027-05-31', '2027-06-20', 'Short muscle/strength block (3x/wk) and aerobic base for Chattanooga, built from the Happy Valley result.'),
  ('Build 1 (Ironman)', 'build', '2027-06-21', '2027-08-01', 'Long ride grows toward 5 h, bricks, rollers and hills for Chattanooga; long Ironman sessions start ~15 weeks out. Lifting 2x/wk to keep the muscle.'),
  ('Build 2 (Ironman)', 'build', '2027-08-02', '2027-08-22', 'Race-pace work in the heat, rehearsal rides, gut training at race carb rates. Lifting 2x/wk maintenance.'),
  ('Race-specific block (Ironman)', 'peak', '2027-08-23', '2027-09-05', 'Highest load before the taper (Friel calls this Build 2: race-specific, no recovery week). One heavy full-body session a week. Calories at maintenance, full fueling.'),
  ('Ironman step-down', 'peak', '2027-09-06', '2027-09-12', 'Taper week 1 (Friel peak week 1): a race-like long ride (~4 h) with a brick, race-pace work every 3-4 days, otherwise easy. About 13 h.'),
  ('Ironman taper', 'peak', '2027-09-13', '2027-09-19', 'Taper week 2 (Friel peak week 2): long ride ~2.5 h with race-pace blocks, long run under 75 min, otherwise easy. About 10 h. Last heavy lifting early in the week.'),
  ('Ironman race week', 'race', '2027-09-20', '2027-09-26', 'IRONMAN Chattanooga (A race), Sun Sep 26. Drive down Wed or Thu. Carb-load the last 36-48 h.'),
  ('Reverse taper', 'transition', '2027-09-27', '2027-10-10', 'Two weeks after Chattanooga: rest first, then short easy sessions only as you feel ready. No intensity, no long sessions. Fill in the race debrief.'),
  ('Transition', 'transition', '2027-10-11', '2027-10-24', 'Easy, unstructured training. Then the off-season strength block (bench 225 / squat 315) with a calorie surplus.');

insert into phase_days (phase_id, day_of_week, strength_label, endurance_label)
select p.id, t.dow, t.strength, t.endurance from phases p join (values
  ('Base 3', 0, null, 'Swim technique'),
  ('Base 3', 1, 'Push (bench heavy, hypertrophy)', 'Run easy + strides'),
  ('Base 3', 2, 'Pull (row heavy + RDL, hypertrophy)', 'Bike Z2'),
  ('Base 3', 3, 'Legs (squat heavy, hypertrophy)', 'Swim endurance'),
  ('Base 3', 4, null, 'Run easy'),
  ('Base 3', 5, null, 'Long bike Z2'),
  ('Base 3', 6, null, 'Long run'),
  ('Base 4 (hills)', 0, null, 'Swim technique'),
  ('Base 4 (hills)', 1, 'Push (max strength, heavy 3-5)', 'Run easy + strides'),
  ('Base 4 (hills)', 2, 'Pull (max strength, heavy 3-5)', 'Bike torque (low-cadence climbs)'),
  ('Base 4 (hills)', 3, 'Legs (max strength, heavy 3-5)', 'Swim endurance'),
  ('Base 4 (hills)', 4, null, 'Run easy'),
  ('Base 4 (hills)', 5, null, 'Long bike Z2 (hilly)'),
  ('Base 4 (hills)', 6, null, 'Long run'),
  ('Build 1 (70.3)', 0, null, 'Swim CSS set'),
  ('Build 1 (70.3)', 1, 'Push + squat (heavy)', 'Run easy'),
  ('Build 1 (70.3)', 2, 'Pull (row heavy)', 'Bike climbing intervals'),
  ('Build 1 (70.3)', 3, null, 'Run tempo'),
  ('Build 1 (70.3)', 4, null, 'Swim endurance'),
  ('Build 1 (70.3)', 5, null, 'Long bike (hilly) + brick run'),
  ('Build 1 (70.3)', 6, null, 'Long run'),
  ('Build 2 (70.3)', 0, null, 'Swim CSS set'),
  ('Build 2 (70.3)', 1, 'Push + squat (heavy)', 'Run easy'),
  ('Build 2 (70.3)', 2, 'Pull (row heavy)', 'Bike climbing intervals'),
  ('Build 2 (70.3)', 3, null, 'Run tempo'),
  ('Build 2 (70.3)', 4, null, 'Swim endurance'),
  ('Build 2 (70.3)', 5, null, 'Long bike (hilly) + brick run'),
  ('Build 2 (70.3)', 6, null, 'Long run'),
  ('70.3 race prep', 0, null, 'Swim CSS set'),
  ('70.3 race prep', 1, 'Push + squat (heavy)', 'Run easy'),
  ('70.3 race prep', 2, 'Pull (row heavy)', 'Bike climbing intervals'),
  ('70.3 race prep', 3, null, 'Run tempo'),
  ('70.3 race prep', 4, null, 'Swim endurance'),
  ('70.3 race prep', 5, null, 'Long bike (hilly) + brick run'),
  ('70.3 race prep', 6, null, 'Long run'),
  ('70.3 taper', 0, null, 'Swim race pace'),
  ('70.3 taper', 1, 'Push (light: half sets)', 'Bike race-pace intervals'),
  ('70.3 taper', 2, 'Pull (light: half sets)', 'Run with race-pace miles'),
  ('70.3 taper', 3, 'Legs (last heavy: 2 x 3 at ~80%)', 'Swim + easy bike'),
  ('70.3 taper', 4, null, 'Rest'),
  ('70.3 taper', 5, null, 'Race-rehearsal brick'),
  ('70.3 taper', 6, null, 'Long run (shortening)'),
  ('70.3 race week', 0, null, 'Easy swim 20 min'),
  ('70.3 race week', 1, 'Upper (light primer)', 'Short bike with race-pace bursts'),
  ('70.3 race week', 2, null, 'Short run with race-pace bursts'),
  ('70.3 race week', 3, null, 'Rest / drive to State College'),
  ('70.3 race week', 4, null, 'Shakeout swim/bike'),
  ('70.3 race week', 5, null, 'Rest, bike check-in at T1'),
  ('70.3 race week', 6, null, 'Rest'),
  ('Recovery after the 70.3', 0, null, 'Rest'),
  ('Recovery after the 70.3', 1, null, 'Swim easy'),
  ('Recovery after the 70.3', 2, 'Full-body (light restart)', 'Bike easy'),
  ('Recovery after the 70.3', 3, null, 'Run easy'),
  ('Recovery after the 70.3', 4, 'Push + pull (moderate)', 'Swim easy'),
  ('Recovery after the 70.3', 5, null, 'Bike Z2'),
  ('Recovery after the 70.3', 6, null, 'Run easy'),
  ('Ironman base', 0, null, 'Swim technique'),
  ('Ironman base', 1, 'Push (bench heavy, hypertrophy)', 'Run easy + strides'),
  ('Ironman base', 2, 'Pull (row heavy + RDL, hypertrophy)', 'Bike Z2'),
  ('Ironman base', 3, 'Legs (squat heavy, hypertrophy)', 'Swim endurance'),
  ('Ironman base', 4, null, 'Run easy'),
  ('Ironman base', 5, null, 'Long bike Z2'),
  ('Ironman base', 6, null, 'Long run'),
  ('Build 1 (Ironman)', 0, null, 'Swim CSS set'),
  ('Build 1 (Ironman)', 1, 'Push + squat (heavy top sets, fewer sets)', 'Run easy'),
  ('Build 1 (Ironman)', 2, null, 'Bike threshold'),
  ('Build 1 (Ironman)', 3, 'Pull (row heavy) + hinge 2 sets', 'Run tempo'),
  ('Build 1 (Ironman)', 4, null, 'Swim endurance'),
  ('Build 1 (Ironman)', 5, null, 'Long bike + brick run'),
  ('Build 1 (Ironman)', 6, null, 'Long run'),
  ('Build 2 (Ironman)', 0, null, 'Swim CSS set'),
  ('Build 2 (Ironman)', 1, 'Push + squat (heavy top sets, fewer sets)', 'Run easy'),
  ('Build 2 (Ironman)', 2, null, 'Bike threshold'),
  ('Build 2 (Ironman)', 3, 'Pull (row heavy) + hinge 2 sets', 'Run tempo'),
  ('Build 2 (Ironman)', 4, null, 'Swim endurance'),
  ('Build 2 (Ironman)', 5, null, 'Long bike + brick run'),
  ('Build 2 (Ironman)', 6, null, 'Long run'),
  ('Race-specific block (Ironman)', 0, null, 'Swim CSS set'),
  ('Race-specific block (Ironman)', 1, 'Full-body heavy (2 x 3-5 at 80-85%)', 'Run easy'),
  ('Race-specific block (Ironman)', 2, null, 'Bike race-pace intervals'),
  ('Race-specific block (Ironman)', 3, null, 'Run with race-pace miles'),
  ('Race-specific block (Ironman)', 4, null, 'Swim endurance'),
  ('Race-specific block (Ironman)', 5, null, 'Long bike + brick run'),
  ('Race-specific block (Ironman)', 6, null, 'Long run'),
  ('Ironman step-down', 0, null, 'Swim race pace'),
  ('Ironman step-down', 1, 'Full-body (moderate: 2 x 5 at ~75%)', 'Run easy'),
  ('Ironman step-down', 2, null, 'Bike race-pace intervals'),
  ('Ironman step-down', 3, null, 'Run with race-pace miles'),
  ('Ironman step-down', 4, null, 'Swim endurance'),
  ('Ironman step-down', 5, null, 'Long bike + brick run (shortening)'),
  ('Ironman step-down', 6, null, 'Long run (shortening)'),
  ('Ironman taper', 0, null, 'Swim race pace'),
  ('Ironman taper', 1, 'Full-body (last heavy: 2 x 3 at ~80%)', 'Run easy'),
  ('Ironman taper', 2, null, 'Bike race-pace intervals'),
  ('Ironman taper', 3, null, 'Run with race-pace miles'),
  ('Ironman taper', 4, null, 'Swim endurance'),
  ('Ironman taper', 5, null, 'Long bike Z2 (shortening)'),
  ('Ironman taper', 6, null, 'Long run (shortening)'),
  ('Ironman race week', 0, null, 'Easy swim 20 min'),
  ('Ironman race week', 1, 'Upper (light primer)', 'Short bike with race-pace bursts'),
  ('Ironman race week', 2, null, 'Short run with race-pace bursts'),
  ('Ironman race week', 3, null, 'Rest / travel'),
  ('Ironman race week', 4, null, 'Shakeout swim/bike'),
  ('Ironman race week', 5, null, 'Rest, bike check-in'),
  ('Ironman race week', 6, null, 'Rest'),
  ('Reverse taper', 0, null, 'Rest'),
  ('Reverse taper', 1, null, 'Rest'),
  ('Reverse taper', 2, null, 'Swim easy'),
  ('Reverse taper', 3, null, 'Rest'),
  ('Reverse taper', 4, null, 'Bike easy'),
  ('Reverse taper', 5, null, 'Rest'),
  ('Reverse taper', 6, null, 'Run easy'),
  ('Transition', 0, null, 'Rest'),
  ('Transition', 1, null, 'Swim easy'),
  ('Transition', 2, null, 'Bike easy'),
  ('Transition', 3, 'Full-body (light)', 'Run easy'),
  ('Transition', 4, null, 'Rest'),
  ('Transition', 5, null, 'Bike Z2'),
  ('Transition', 6, null, 'Run easy')
) as t(phase, dow, strength, endurance) on t.phase = p.name and p.start_date >= '2026-12-14';

-- ── calories (Option A, muscle goal): surplus Dec 14 - Feb 28, then maintenance to Sep 26 ──
update goals set target = jsonb_set(target, '{nutrition_plan,surplus_blocks}', '[{"name": "muscle block 1", "from": "2026-12-14", "to": "2027-02-28", "kcal_lift": 350, "kcal_other": 150}, {"name": "off-season surplus", "from": "2027-10-01", "to": "2028-01-31", "kcal_lift": 400, "kcal_other": 300}]'::jsonb)
 where name = 'Daily targets' and target ? 'nutrition_plan';
update goals set notes = 'Changed Nov 29 2026 (was recomposition); dates re-derived Dec 2 2026 for Happy Valley. '
       'Surplus Dec 14 - Feb 28 (+350 lifting days / +150 other); maintenance with full fueling from Mar 1 through '
       'Cotopaxi, Happy Valley (May 23) and Chattanooga (Sep 26); off-season surplus Oct 2027 - Jan 2028; lean out '
       'Feb - Apr 2028. If weight rises faster than 0.5 lb a week two weeks running, the surplus drops by 150.'
 where name = 'Build muscle, then lean out';

-- ── strength: max-strength block Feb 1 - Apr 11; checkpoints re-spaced from 145 / 145 ──
update goals set target = jsonb_set(target, '{checkpoints}', '[["2027-01-31",160],["2027-04-11",175],["2027-06-20",180],["2027-09-26",185]]'),
       notes = 'From ~145 (Nov 30 2026). Muscle block to Jan 31, max-strength block Feb 1 - Apr 11 (ends 6 weeks before '
               'Happy Valley), maintenance to the 70.3, a short block in June, Ironman maintenance. Stretch 195.'
 where name = 'Bench press 185 lb';
update goals set target = jsonb_set(target, '{checkpoints}', '[["2027-01-31",160],["2027-04-11",170],["2027-06-20",175],["2027-09-26",185]]'),
       notes = 'From ~145 (Nov 30 2026). Same calendar as bench; legs take the most interference from running and '
               'riding. Stretch 205.'
 where name = 'Squat 185 lb';

-- ── tests: the swim test becomes the 400 + 200 CSS test; three more rounds scheduled ──
update plan_events set title = 'Swim test: CSS 400 + 200', duration_min = 45,
       notes = 'Felipe''s X01: 300 easy with drills, 4 x 50 building, full rest (press lap), 400 all-out even, '
               '5 min rest (press lap), 200 all-out even, rest, 4 x 100 at your new CSS, 200 easy. '
               'CSS per 100 = (400 time - 200 time) / 2. Press lap right before and after each time trial.'
 where sport = 'swim' and kind = 'test' and event_date = '2026-12-18';
insert into plan_events (event_date, sport, kind, title, duration_min, zone, notes)
select d::date, e.sport, 'test', e.title, e.duration_min, e.zone, e.notes
  from plan_events e
  join (values ('bike', '2027-01-26'), ('swim', '2027-01-28'), ('run', '2027-01-30'),
               ('bike', '2027-03-09'), ('swim', '2027-03-11'), ('run', '2027-03-13'),
               ('bike', '2027-04-20'), ('swim', '2027-04-22'), ('run', '2027-04-24')) as t(sport, d)
    on t.sport = e.sport
 where e.kind = 'test' and e.event_date between '2026-12-16' and '2026-12-19'
on conflict (event_date, sport) do nothing;

-- ── open items, gear deadlines and the Happy Valley race-week checklist ──
update reminders set due_on = '2027-02-15', detail = 'Moved up (Dec 2 2026): climbs at Happy Valley are paced by power '
       '(heart rate as the ceiling), so the pedals are needed for the 70.3 climbing block.'
 where title = 'Power meter pedals';
update reminders set due_on = '2027-04-15', detail = 'Moved up (Dec 2 2026): Happy Valley water is often 71-77°F, '
       'borderline for wetsuits. Test it in a lake in early May.'
 where title = 'Swimskin';
update reminders set detail = 'Two wetsuit lake swims before Happy Valley (~May 2 and ~May 9; water ~60-65°F, never '
       'alone), then monthly sighting swims Jun-Sep for Chattanooga.'
 where title = 'Pick an open-water swim spot';
insert into reminders (due_on, kind, title, detail) values
  ('2027-01-15', 'task', 'Happy Valley: register', 'General entry open (~$509-$553 incl. fees, tier-dependent); the 2026 '
   'race sold out. Add the USAT one-day licence at checkout; Flex90 available.'),
  ('2027-01-15', 'task', 'Happy Valley: book lodging in State College', 'Thu May 20 - Tue May 25 (4-5 nights). College '
   'town on race weekend: book early.'),
  ('2027-01-05', 'prompt', 'Cotopaxi: tell Coach the trip dates', 'So altitude mode, the 5 easy days back and the March '
   'test round can be placed.'),
  ('2027-01-03', 'gear', 'Buy Maurten gels and PH 1000', 'Gut training on long sessions from January (you''re new to '
   'them): start at ~60 g carbs/hour and build to 75-80 by May.'),
  ('2027-01-20', 'gear', 'Check your bike gearing', 'Cassette and chainrings (a bike shop can read them). For Centre Hall '
   '(~3 mi at 5%, pitches 7-9%) a wider cassette (11-32 or 11-34) may help; decide before the climbing block.'),
  ('2027-02-01', 'gear', 'Sign up for ROUVY', 'Official Happy Valley course for the indoor climbing sessions on the KICKR.'),
  ('2027-04-15', 'prompt', 'Happy Valley: who''s coming?', 'Spectators or a second driver for the trip.'),
  ('2027-05-01', 'prompt', 'Happy Valley: choose the drive route', 'I-66 / I-81 / I-99 or I-270 / US-15 / Harrisburg '
   '/ I-81 / I-99 (~4-4.5 h).'),
  ('2027-05-03', 'task', 'Happy Valley race week: bike service', 'Tune-up, tyres, chain, brake pads (descents!). Ride it '
   'once after.'),
  ('2027-05-16', 'task', 'Happy Valley race week: pack list', 'Two transitions: T1 bag (swim -> bike: helmet, shoes, '
   'glasses, nutrition) and T2 bag (bike -> run: shoes, race belt, cap, gels). Wetsuit AND swimskin. Cold-day kit '
   '(arm warmers, vest, gloves) and warm-day kit. Race fuel for 75-80 g/h bike, 45-50 g/h run.'),
  ('2027-05-20', 'task', 'Happy Valley race week: drive to State College', 'Thursday, ~4-4.5 h: stop every 2 h, '
   'drink. Easy day Friday.'),
  ('2027-05-21', 'task', 'Happy Valley race week: athlete check-in and chip pickup', 'Hours to verify in the 2027 '
   'athlete guide. Bring ID; buy the USAT one-day licence if not done.'),
  ('2027-05-22', 'task', 'Happy Valley race week: bike check-in at T1, run bag at T2', 'T1 Bald Eagle State Park '
   '(9 AM-5 PM in 2026; verify), T2 Beaver Stadium (~25 min apart). Decide cold-day vs warm-day kit from the forecast.'),
  ('2027-05-23', 'task', 'Happy Valley race morning: shuttle T2 -> T1', 'Shuttles 4:00-6:00 AM in 2026 (verify). '
   'Breakfast 3 h before; wetsuit call at the start.'),
  ('2027-05-25', 'task', 'Happy Valley: drive home (Tue)', '~4-4.5 h; an easy day after.')
on conflict (title) do nothing;

-- ── the race trip (drive): Thu May 20 out, Tue May 25 back ──
insert into travel (start_date, end_date, place, lat, lng, tz_name, sports, note, mode)
values ('2027-05-20', '2027-05-20', 'Drive to State College, PA', 40.7934, -77.8600, 'America/New_York', '{}',
        'Happy Valley 70.3 trip', 'drive'),
       ('2027-05-21', '2027-05-24', 'State College, PA (Happy Valley 70.3)', 40.7934, -77.8600, 'America/New_York',
        '{run,bike,swim}', 'Happy Valley 70.3 trip', null),
       ('2027-05-25', '2027-05-25', 'Drive home from State College', 38.8816, -77.0910, 'America/New_York', '{}',
        'Happy Valley 70.3 trip', 'drive');
