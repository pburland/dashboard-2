-- 2026-11-30: dated reminders approved Nov 29 2026 (Chattanooga rebuild, steps 2 and 5).
insert into reminders (due_on, kind, title, detail) values
  ('2027-01-15', 'medical', 'Doctor''s OK for Cotopaxi',
   'First time above 4,000 m, an 8-day trip with the summit mid-trip, about 4-5 months after mono. Ask about the '
   'spleen, the acclimatization schedule (guided trips usually spend 5-7 days on 2-3 warm-up peaks first), and '
   'altitude-sickness medication. Also tell the app the trip dates so the 70.3 choice can be checked.'),
  ('2027-02-01', 'gear', 'Bike fit',
   'Before rides longer than 2.5 hours (pending since the Eagleman foot and back pain).'),
  ('2027-04-01', 'prompt', 'Pick an open-water swim spot',
   'Monthly open-water sighting swims run May-September: Lake Anna, Sandy Point, or a pool with sighting drills.'),
  ('2027-04-15', 'gear', 'Power meter pedals',
   'Before the rollers build (Build 1 from Jun 7), so rolling rides can be paced by power.'),
  ('2027-05-01', 'gear', 'Tri suit', 'For open-water swims and the long rehearsal bricks.'),
  ('2027-07-01', 'gear', 'Swimskin', 'Test it in open water before the race (wetsuit may be optional or banned).')
on conflict (title) do nothing;
