-- Step 2 of the Chattanooga rebuild (approved Nov 29 2026).
-- Heat illness: a check-in can report heat symptoms; each heat illness (reported or
-- read from the next morning's signals) is a heat_event. Effects: easy only for 48 h,
-- and heat limits 5°F lower for the rest of the season (app/health/heat_illness.py).
alter table check_ins add column heat_symptoms boolean not null default false;

create table heat_events (
  id          bigint generated always as identity primary key,
  event_on    date not null,
  source      text not null check (source in ('checkin', 'signals', 'manual')),
  detail      text not null default '',
  created_at  timestamptz not null default now(),
  unique (event_on, source)
);
alter table heat_events enable row level security;

-- Dated to-dos the app reminds him about (medical check, gear deadlines, prompts).
create table reminders (
  id          bigint generated always as identity primary key,
  due_on      date not null,
  kind        text not null default 'task' check (kind in ('task', 'gear', 'medical', 'prompt')),
  title       text not null unique,
  detail      text not null default '',
  done_on     date
);
alter table reminders enable row level security;
