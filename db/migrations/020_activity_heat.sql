-- Summer heat exposure (approved Nov 29 2026): the peak heat index during each
-- outdoor run or ride, read from the weather the morning after.
create table activity_heat (
  activity_id   bigint primary key references activities(id) on delete cascade,
  local_date    date not null,
  heat_index_f  real not null,
  minutes       real not null
);
create index on activity_heat (local_date);
alter table activity_heat enable row level security;
