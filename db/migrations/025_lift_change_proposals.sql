-- Lifting changes Patrick asks for in the Coach chat (Dec 28 2026): sets, reps, weights or
-- exercises for one week. Held as a proposal; once he confirms, the week's weights use them
-- and the Hevy routines are rewritten.
create table if not exists lift_change_proposals (
  id               bigint generated always as identity primary key,
  week_start       date not null,
  changes          jsonb not null,
  reason           text not null default '',
  conversation_id  bigint,
  status           text not null default 'pending' check (status in ('pending', 'applied', 'cancelled')),
  created_at       timestamptz not null default now(),
  decided_at       timestamptz
);
alter table lift_change_proposals enable row level security;
