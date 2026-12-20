-- Swim test (CSS 400 + 200), Fri Dec 18 2026. The app couldn't read it: swim laps weren't downloaded from Garmin.
-- The laps, read by hand, show the watch miscounted the 400: 16 "lengths" in 6:38 (1:39 per 100), faster than
-- the all-out 200 (3:38.5, 1:49 per 100), with several 15-17 s lengths. He likely swam ~14 lengths (350 yd).
-- From 350 yd / 6:38 and the 200 (and the 4 x 100 at 1:46-1:56 that followed), T-pace is about 1:58-2:00
-- per 100 yd, which matches the Dec 14 1,500 yd at 1:58. Patrick (Dec 20): use 1:58 per 100 yd, provisional.
with p as (
  select id from planned_workouts
  where plan_date = '2026-12-18' and sport = 'swim' and structure->>'gen_key' like '%:test#%' and status <> 'superseded'
  order by id desc limit 1
), fixed as (
  update fitness_tests set result = '{"css_s_per_100": 118, "unit": "yd", "method": "estimated by hand (watch miscounted the 400)", "provisional": true}'::jsonb,
         source = 'manual', status = 'applied',
         reason = 'Watch miscounted lengths in the 400: estimated from the 200 and the 100s (Dec 20 2026)'
  where kind = 'swim_css' and test_date = '2026-12-18'
  returning id
)
insert into fitness_tests (kind, test_date, planned_workout_id, source, result, status, reason)
select 'swim_css', '2026-12-18', (select id from p), 'manual',
       '{"css_s_per_100": 118, "unit": "yd", "method": "estimated by hand (watch miscounted the 400)", "provisional": true}'::jsonb,
       'applied', 'Watch miscounted lengths in the 400: estimated from the 200 and the 100s (Dec 20 2026)'
where not exists (select 1 from fixed) and exists (select 1 from p);     -- only where the Dec 18 test was planned

-- The "didn't count" reading booked a re-test a week later (Christmas Day); the estimate replaces it.
delete from plan_events where sport = 'swim' and kind = 'test' and event_date = '2026-12-25';

-- Run test, Sat Dec 19: LTHR read 149 (easy 127-133). Likely low: 12 bpm under the bike test's heart rate,
-- heart rate still climbing (max 158), and run the morning after the swim test plus an easy run.
-- Patrick (Dec 20): keep the old easy range (125-145) and re-test fresh.
update fitness_tests set status = 'rejected'
where kind = 'run_lthr' and test_date = '2026-12-19' and status = 'pending';
