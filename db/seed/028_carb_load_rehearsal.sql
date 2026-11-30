-- 2026-11-30: the carb-load rehearsal before the August race simulation (approved Nov 29 2026).
insert into reminders (due_on, kind, title, detail) values
  ('2027-08-25', 'task', 'Carb-load rehearsal (Thu-Fri)',
   'Before Saturday''s race simulation: eat race-week style for 2 days, about 8-10 g of carbs per kg a day '
   '(~550-700 g), low fibre, normal protein. Note how you feel on the ride.')
on conflict (title) do nothing;
