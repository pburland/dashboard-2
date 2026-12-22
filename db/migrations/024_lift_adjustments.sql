-- Lift check-ins propose instead of easing automatically (Patrick, Dec 22 2026): a strength
-- session checked in as painful, "felt bad" or RPE 10 proposes 10% lighter on that session
-- the next week. Nothing changes until he approves it.
create table if not exists lift_adjustments (
  id           bigint generated always as identity primary key,
  check_in_id  bigint not null unique references check_ins (id) on delete cascade,
  session      text not null,               -- push / pull / legs / upper / full-body
  week_start   date not null,               -- the Monday of the week it applies to
  factor       real not null default 0.9,
  reason       text not null,
  status       text not null default 'pending' check (status in ('pending', 'applied', 'dismissed')),
  created_at   timestamptz not null default now(),
  decided_at   timestamptz
);
alter table lift_adjustments enable row level security;
