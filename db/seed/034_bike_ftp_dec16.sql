-- Bike FTP test, Wed Dec 16 2026. The KICKR's signal dropped out for ~535 of the 1,200 test seconds (zero
-- power, often with cadence still showing), so the 20-min average read 101 W (FTP 96 W). With the signal up,
-- he held ~165 W; heart rate averaged 161 with no gaps. Patrick (Dec 18): set FTP to 157 W (95% of 165 W),
-- bike LTHR 153 (95% of 161), and the effort to RPE 8. Provisional until the Jan 26 retest.
with p as (
  select id from planned_workouts
  where plan_date = '2026-12-16' and sport = 'bike' and structure->>'gen_key' like '%:test#%' and status <> 'superseded'
  order by id desc limit 1
), fixed as (
  -- the automatic reading (if the app already made one) becomes the hand-corrected result
  update fitness_tests set result = '{"ftp_w": 157, "test_power_w": 165, "bike_lthr": 153, "provisional": true}'::jsonb,
         source = 'manual', status = 'applied',
         reason = 'KICKR power dropouts: corrected by hand from the seconds with signal (Dec 18 2026)'
  where kind = 'bike_ftp' and test_date = '2026-12-16'
  returning id
)
insert into fitness_tests (kind, test_date, planned_workout_id, source, result, status, reason)
select 'bike_ftp', '2026-12-16', (select id from p), 'manual',
       '{"ftp_w": 157, "test_power_w": 165, "bike_lthr": 153, "provisional": true}'::jsonb, 'applied',
       'KICKR power dropouts: corrected by hand from the seconds with signal (Dec 18 2026)'
where not exists (select 1 from fixed) and exists (select 1 from p);     -- only where the Dec 16 test was planned

update check_ins set rpe = 8
where planned_workout_id in (select id from planned_workouts where plan_date = '2026-12-16' and sport = 'bike'
                              and structure->>'gen_key' like '%:test#%');

-- An automatic reading marked invalid would have booked a re-test a week later; the Jan 26 round replaces it.
delete from plan_events where sport = 'bike' and kind = 'test' and event_date = '2026-12-23';
