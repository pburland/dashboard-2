-- 2026-11-30: Chattanooga race-week checklist (approved Nov 29 2026). Shown on Today
-- from 2 weeks before each item; times marked "verify" wait for the 2027 athlete guide.
insert into reminders (due_on, kind, title, detail) values
  ('2027-09-13', 'task', 'Race week: bike service booked',
   'Tune-up, new tubes or sealant, chain, brake pads. Ride it once after the service.'),
  ('2027-09-20', 'task', 'Race week: pack list',
   'Wetsuit AND swimskin, race kit, both helmets/shoes, nutrition for the plan (bike + run + special needs), '
   'bike tools, pump, spare tubes, race belt, body glide, sunscreen, Garmin charger, ID, IRONMAN registration.'),
  ('2027-09-22', 'task', 'Race week: drive to Chattanooga (~9 h)',
   'Leave Wednesday (or Thursday). Stop every 2 h to walk; drink; compression socks. Easy day after arrival, '
   'no driving on Saturday.'),
  ('2027-09-23', 'task', 'Race week: athlete check-in and packet pickup',
   'Times to verify in the 2027 athlete guide. Bring ID and the USAT/one-day licence.'),
  ('2027-09-23', 'task', 'Race week: bike shop check in Chattanooga',
   'Quick safety check after the drive; know where the shop is in case something breaks.'),
  ('2027-09-24', 'task', 'Race week: course drive and Riverwalk shakeout',
   'Drive the bike course (US-27 rollers) and look at Barton Avenue; 20 min shakeout on the Riverwalk.'),
  ('2027-09-24', 'task', 'Race week: wetsuit or swimskin decision',
   'Check the water temperature and the official wetsuit call; use the wetsuit helper on the Season page.'),
  ('2027-09-25', 'task', 'Race week: bike check-in and gear bags',
   'Bike and gear bags in (times to verify); special-needs bags packed; tyres to race pressure on race morning.')
on conflict (title) do nothing;
