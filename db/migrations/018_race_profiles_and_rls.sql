-- 2026-11-29: race profiles as config (Patrick approved the shape), and row-level
-- security on every table (Supabase flagged a public table in Oct 2026).

-- Races: an A race can be swapped by data. 'superseded' keeps an old A race and its
-- assumptions for comparison; 'candidate' is a race still being decided (not planned to).
alter table races drop constraint if exists races_status_check;
alter table races add constraint races_status_check
  check (status in ('planned','uncertain','dropped','deferred','completed','superseded','candidate'));
alter table races add column if not exists registered_on date;

create table if not exists race_profiles (
  race_id     bigint primary key references races(id) on delete cascade,
  profile     jsonb not null default '{}'::jsonb,     -- swim / bike / run / weather / cutoffs / fuel / travel
  checklist   jsonb not null default '[]'::jsonb,     -- [{item, status, source, verified_on}]
  updated_at  timestamptz not null default now()
);

-- RLS on for every table in public, now and for any table an earlier migration missed.
-- The app connects as the owner, which RLS does not restrict; Supabase's public REST API
-- (anon / authenticated roles) gets nothing, since there are no policies.
do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table %I enable row level security', t);
  end loop;
end $$;
