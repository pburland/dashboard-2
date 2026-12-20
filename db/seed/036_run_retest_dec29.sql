-- Run LTHR re-test, Tue Dec 29 2026 (Patrick chose it Dec 20). The Dec 19 test read LTHR 149, likely low:
-- run the morning after the swim test plus an easy run, heart rate still climbing at the end. This one replaces
-- the Tuesday easy run; Monday is an easy swim, so the legs come in fresh. Flat route, daylight.
insert into plan_events (event_date, sport, kind, title, duration_min, zone, notes) values
  ('2026-12-29', 'run', 'test', 'Run test: 30-min heart-rate (LTHR)', 50, 'Z4',
   'Re-test: the Dec 19 test came out low. 15 min easy with 3 strides, then 30 min as hard as you can hold evenly '
   '(flat route, no stops), 5 min easy. Go harder than last time: Dec 19 held 9:15 per mile for the last 20 minutes '
   'at 149 bpm, so start near that pace and push on from there. By the end it should feel like a 9 out of 10. '
   'Your average heart rate over the last 20 minutes is your LTHR; the zones get set from it.')
on conflict (event_date, sport) do nothing;
