-- Step 4 of the Chattanooga rebuild (approved Nov 29 2026).
-- Travel: how he travels (drive / flight) and the altitude of a stop, for the
-- travel-fatigue easy days and altitude mode (Cotopaxi).
alter table travel add column mode text check (mode in ('drive', 'flight', 'other'));
alter table travel add column altitude_m integer;
-- Post-race debrief answers go in the weekly notes.
alter table weekly_notes drop constraint weekly_notes_type_check;
alter table weekly_notes add constraint weekly_notes_type_check check (type in
  ('injury','illness','untracked_activity','context','nutrition','travel','mental','equipment','race_debrief'));
