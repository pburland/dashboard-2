-- 2026-11-29: Lake Placid sold out; Patrick registered for IRONMAN Chattanooga (Sep 26 2027,
-- general entry, Flex Up refund protection, USAT membership required). Lake Placid is kept as
-- a superseded race with its profile, so the comparison survives. Texas 70.3 is a candidate
-- next to Puerto Rico until the spring 70.3 is chosen (it must leave room for Chattanooga and
-- must not collide with Cotopaxi, March 2027). Uncertain course numbers are ranges with a
-- verify flag, per Patrick's rule; nothing marked uncertain is hard-coded.

update races set status = 'superseded',
       notes = coalesce(notes, '') || ' 2026-11-29: superseded: sold out for general entry; replaced by IRONMAN Chattanooga.'
 where name = 'IRONMAN Lake Placid' and status <> 'superseded';

insert into races (name, race_date, distance, priority, status, registered_on, notes)
select 'IRONMAN Chattanooga', '2027-09-26', '140.6', 1, 'planned', '2026-11-29',
       'A race. Registered Nov 29 2026 (general entry $1,012, Flex Up refund protection, USAT membership required). '
       'Goal time pending confirmation (20% faster than the Eagleman-equivalent full distance).'
 where not exists (select 1 from races where name = 'IRONMAN Chattanooga');

update races set notes = coalesce(notes, '') || ' 2026-11-29: B race candidate (undecided vs 70.3 Texas); '
       'must leave room for Chattanooga and not collide with Cotopaxi (March 2027).'
 where name = 'IRONMAN 70.3 Puerto Rico' and notes not like '%undecided vs 70.3 Texas%';

insert into races (name, race_date, distance, priority, status, decision_date, notes)
select 'IRONMAN 70.3 Texas', '2027-04-04', '70.3', 2, 'candidate', '2027-01-31',
       'Galveston. B race candidate next to Puerto Rico (Mar 14). Not planned to until chosen.'
 where not exists (select 1 from races where name = 'IRONMAN 70.3 Texas');

-- Lake Placid, archived with the assumptions the plan was built on.
insert into race_profiles (race_id, profile, checklist)
select id, '{
  "status_note": "Superseded Nov 29 2026 (sold out). Kept for comparison.",
  "swim": {"km": 3.8, "type": "lake, two loops (Mirror Lake)"},
  "bike": {"miles": {"expected": 112}, "elevation_m": {"low": 2300, "high": 2600, "verify": false, "source": "plan assumption: ~2,500 m, hilly"}, "terrain": "long climbs"},
  "run": {"miles": 26.2, "terrain": "rolling-hilly, two loops"},
  "weather": {"month": "late July", "note": "warm; heat acclimation assumed from the Virginia summer"},
  "plan_assumptions": {"peak": "2027-07-25", "taper": "1 week + race week", "long_ride_cap_min": 360, "long_run_cap_min": 180}
}'::jsonb, '[]'::jsonb
  from races where name = 'IRONMAN Lake Placid'
on conflict (race_id) do nothing;

-- Chattanooga: the approved profile shape. [V] verified by Patrick from IRONMAN's course page
-- and race data; [U] uncertain: stored as a range with verify = true.
insert into race_profiles (race_id, profile, checklist)
select id, '{
  "swim": {
    "km": 3.8, "type": "river, point-to-point, downstream (Tennessee River)",
    "start_format": "rolling start from a dock 2.4 mi upstream; exit at Ross''s Landing",
    "current_assist": {"low": 0.10, "high": 0.20, "verify": true,
                       "source": "rough range vs still water; varies with dam releases"},
    "water_temp_f": {"expected": 77, "history": [{"year": 2026, "f": 76}, {"year": 2025, "f": 77}]},
    "wetsuit_rules": {"legal_max_f": 76.1, "optional_band_f": [76.1, 83.8], "banned_above_f": 83.8,
                      "optional_wave_note": "separate non-competitive wave: no age-group awards or slots"},
    "plan": "pack wetsuit AND swimskin; decide on race morning"
  },
  "bike": {
    "miles": {"expected": 112, "alt": 116, "verify": true,
              "note": "2026 used a 116-mile bike (three loops on US-27, new 2025 course). Train and fuel for 116 until the 2027 guide confirms."},
    "elevation_m": {"low": 1310, "high": 1500, "verify": true,
                    "sources": ["Triathlete ~1,310 m", "metrica ~1,483 m", "keirolabs up to ~1,894 m on the long-bike measurement"]},
    "terrain": "rollers: continuous short rollers, no long climbs, no flat recovery",
    "laps": 3, "road": "US-27, dedicated lane, parallel to the Cumberland Plateau"
  },
  "run": {
    "miles": 26.2, "laps": 2, "elevation_m": 350, "shade": "low; long exposed concrete Riverwalk",
    "named_hills": [{"name": "Barton Avenue", "grade_pct": 7, "times": 2},
                    {"name": "Veterans Bridge and other bridge crossings", "times": 2},
                    {"name": "climb out of T2 past the Aquarium", "times": 1}]
  },
  "weather": {
    "official": {"high_f": 81, "low_f": 64, "water_f": 77},
    "history": [{"year": 2026, "high_f": 84, "low_f": 57}, {"year": 2025, "high_f": 86, "low_f": 69},
                {"year": 2024, "high_f": 73, "low_f": 67}],
    "humidity_pct": [64, 80], "climatology_c": [17, 27], "wind": "~3.3 m/s from the north",
    "heat_index_risk": "run heat index can exceed 90°F; 2016 outlier 97°F with a 107°F heat index"
  },
  "cutoffs": {"swim": "2:20", "bike": "5:30 PM", "total_hours": 17, "provisional": true,
              "note": "unverified for 2027"},
  "reference": {"median_finish_2026": "13:06"},
  "fuel_on_course": ["Maurten GEL 100", "Maurten GEL 100 CAF 100", "Maurten Gel 160 (full distance)",
                     "Precision Fuel & Hydration PH 1000"],
  "travel": {"mode": "drive", "hours": 9, "arrive": "Wednesday or Thursday", "bike_transport": "in the car"}
}'::jsonb, '[
  {"item": "Bike distance: 112 or 116 miles", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Official bike elevation", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Run course incl. Barton Avenue hill", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Swim start format and current outlook", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Wetsuit rule bands", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Cutoff times", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Aid stations and nutrition brands", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "T1/T2 layout and bike check-in day", "status": "unverified", "source": "2027 athlete guide"},
  {"item": "Athlete check-in times", "status": "unverified", "source": "2027 athlete guide"}
]'::jsonb
  from races where name = 'IRONMAN Chattanooga'
on conflict (race_id) do nothing;
