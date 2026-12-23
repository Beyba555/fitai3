alter table public.questionnaires
  add column if not exists sessions_per_week smallint not null default 2
  check (sessions_per_week between 2 and 4);
