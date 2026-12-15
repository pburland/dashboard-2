-- Corrections to a recorded activity (Dec 15 2026: a pool swim Garmin under-counted).
-- The Garmin sync re-writes activities, so corrections live here and are re-applied after every sync.
create table if not exists activity_corrections (
  id           bigint generated always as identity primary key,
  provider     text not null,
  external_id  text not null,
  distance_m   real,
  moving_s     real,
  duration_s   real,
  note         text,
  created_at   timestamptz not null default now(),
  unique (provider, external_id)
);
alter table activity_corrections enable row level security;
