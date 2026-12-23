create extension if not exists pgcrypto;
create extension if not exists pg_cron;
create extension if not exists pg_net with schema extensions;
create extension if not exists supabase_vault with schema vault;

create type public.generation_job_type as enum ('initial', 'adjustment');
create type public.generation_job_status as enum ('pending', 'running', 'done', 'failed');
create type public.workout_status as enum ('scheduled', 'completed');

create function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  reminders_enabled boolean not null default false,
  reminder_email text,
  last_reminder_sent_at timestamptz,
  last_reminder_attempt_at timestamptz,
  health_data_consent boolean not null default false,
  health_data_consent_at timestamptz,
  signup_experiment text,
  signup_experiment_variant text check (signup_experiment_variant in ('A', 'B')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint profile_signup_experiment_valid check (
    (signup_experiment is null and signup_experiment_variant is null)
    or (
      signup_experiment = 'signup_questionnaire_copy_v1'
      and signup_experiment_variant is not null
      and signup_experiment_variant in ('A', 'B')
    )
  )
);

create table public.questionnaires (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references auth.users(id) on delete cascade,
  age integer not null check (age between 14 and 100),
  height_cm numeric(5, 2) not null check (height_cm between 120 and 230),
  weight_kg numeric(5, 2) not null check (weight_kg between 30 and 250),
  sessions_per_week smallint not null default 2 check (sessions_per_week between 2 and 4),
  experience text not null check (experience in ('beginner', 'intermediate')),
  goal text not null check (goal in ('general_fitness', 'strength', 'mobility')),
  equipment text[] not null default array['bodyweight']::text[],
  injuries text[] not null default array[]::text[],
  consent_health_data boolean not null check (consent_health_data),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint questionnaire_equipment_allowed check (
    equipment <@ array['bodyweight', 'dumbbells', 'resistance_bands', 'pull_up_bar', 'gym']::text[]
  ),
  constraint questionnaire_injuries_allowed check (
    injuries <@ array['knee', 'back', 'shoulder', 'wrist', 'ankle']::text[]
  )
);

create table public.exercises (
  id uuid primary key,
  slug text not null unique,
  name text not null,
  description text not null,
  difficulty text not null check (difficulty in ('beginner', 'intermediate')),
  muscle_groups text[] not null default array[]::text[],
  equipment text[] not null default array[]::text[],
  contraindications text[] not null default array[]::text[],
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

create table public.programs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  job_type public.generation_job_type not null,
  is_active boolean not null default false,
  title text not null,
  summary text not null,
  created_at timestamptz not null default now()
);

create unique index programs_one_active_per_user
  on public.programs(user_id) where is_active;

create table public.program_weeks (
  id uuid primary key default gen_random_uuid(),
  program_id uuid not null references public.programs(id) on delete cascade,
  week_number integer not null check (week_number between 1 and 4),
  sessions jsonb not null check (jsonb_typeof(sessions) = 'array'),
  created_at timestamptz not null default now(),
  unique (program_id, week_number)
);

create table public.generation_jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  job_type public.generation_job_type not null,
  status public.generation_job_status not null default 'pending',
  attempt_count integer not null default 0 check (attempt_count between 0 and 3),
  fallback_used boolean not null default false,
  error_message text,
  program_id uuid references public.programs(id) on delete set null,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  completed_at timestamptz
);

create index generation_jobs_queue_idx
  on public.generation_jobs(status, created_at);
create index generation_jobs_user_created_idx
  on public.generation_jobs(user_id, created_at desc);

create table public.workouts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  program_id uuid not null references public.programs(id) on delete cascade,
  week_number integer not null check (week_number between 1 and 4),
  session_index integer not null check (session_index between 0 and 3),
  title text not null,
  exercises jsonb not null check (jsonb_typeof(exercises) = 'array'),
  scheduled_date date not null,
  status public.workout_status not null default 'scheduled',
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (program_id, week_number, session_index)
);

create index workouts_user_date_idx
  on public.workouts(user_id, scheduled_date);

create table public.workout_sets (
  id uuid primary key default gen_random_uuid(),
  workout_id uuid not null references public.workouts(id) on delete cascade,
  exercise_id uuid not null references public.exercises(id),
  set_number integer not null check (set_number between 1 and 4),
  reps_completed integer not null check (reps_completed between 0 and 100),
  weight_kg numeric(6, 2) not null default 0 check (weight_kg between 0 and 500),
  created_at timestamptz not null default now(),
  unique (workout_id, exercise_id, set_number)
);

create table public.reminders (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  reminder_type text not null check (reminder_type in ('weekly_workout')),
  sent_at timestamptz not null default now(),
  recipient text not null,
  status text not null check (status in ('sent', 'failed')),
  error_message text
);

create index reminders_user_sent_idx
  on public.reminders(user_id, sent_at desc);

create table public.events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  event_name text not null check (
    event_name in (
      'sign_up',
      'questionnaire_completed',
      'program_created',
      'workout_completed',
      'weekly_adjustment_requested'
    )
  ),
  properties jsonb not null default '{}'::jsonb check (jsonb_typeof(properties) = 'object'),
  created_at timestamptz not null default now()
);

create index events_user_name_created_idx
  on public.events(user_id, event_name, created_at);

create view public.weekly_funnel_metrics
with (security_invoker = true)
as
with event_totals as (
  select
    date_trunc('week', created_at)::date as week_start,
    count(distinct user_id) filter (where event_name = 'sign_up') as signups,
    count(distinct user_id) filter (where event_name = 'program_created') as programs_created
  from public.events
  group by date_trunc('week', created_at)::date
),
users_with_two_workouts as (
  select
    date_trunc('week', created_at)::date as week_start,
    user_id
  from public.events
  where event_name = 'workout_completed'
  group by date_trunc('week', created_at)::date, user_id
  having count(*) >= 2
),
workout_totals as (
  select week_start, count(*) as users_with_two_workouts
  from users_with_two_workouts
  group by week_start
)
select
  event_totals.week_start,
  event_totals.signups,
  event_totals.programs_created,
  coalesce(workout_totals.users_with_two_workouts, 0) as users_with_two_workouts
from event_totals
left join workout_totals using (week_start);

create view public.signup_questionnaire_experiment_metrics
with (security_invoker = true)
as
with assigned_users as (
  select
    user_id,
    max(properties ->> 'variant') as variant
  from public.events
  where event_name = 'sign_up'
    and properties ->> 'experiment' = 'signup_questionnaire_copy_v1'
    and properties ->> 'variant' in ('A', 'B')
  group by user_id
),
completed_users as (
  select distinct user_id
  from public.events
  where event_name = 'questionnaire_completed'
    and properties ->> 'experiment' = 'signup_questionnaire_copy_v1'
    and properties ->> 'variant' in ('A', 'B')
)
select
  assigned_users.variant,
  count(*)::bigint as registered_users,
  count(completed_users.user_id)::bigint as questionnaire_completions,
  round(
    count(completed_users.user_id)::numeric / nullif(count(*), 0),
    4
  ) as completion_rate
from assigned_users
left join completed_users using (user_id)
group by assigned_users.variant;

create function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  consent boolean;
  experiment_name text;
  experiment_variant text;
begin
  consent := coalesce((new.raw_user_meta_data ->> 'health_data_consent')::boolean, false);
  experiment_name := new.raw_user_meta_data ->> 'signup_experiment';
  experiment_variant := new.raw_user_meta_data ->> 'signup_experiment_variant';
  insert into public.profiles (
    user_id,
    reminder_email,
    health_data_consent,
    health_data_consent_at,
    signup_experiment,
    signup_experiment_variant
  )
  values (
    new.id,
    new.email,
    consent,
    case when consent then now() else null end,
    case
      when experiment_name = 'signup_questionnaire_copy_v1'
        and experiment_variant in ('A', 'B')
      then experiment_name
      else null
    end,
    case
      when experiment_name = 'signup_questionnaire_copy_v1'
        and experiment_variant in ('A', 'B')
      then experiment_variant
      else null
    end
  )
  on conflict (user_id) do nothing;

  insert into public.events (user_id, event_name, properties)
  values (
    new.id,
    'sign_up',
    case
      when experiment_name = 'signup_questionnaire_copy_v1'
        and experiment_variant in ('A', 'B')
      then jsonb_build_object(
        'experiment', experiment_name,
        'variant', experiment_variant
      )
      else '{}'::jsonb
    end
  );
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

create trigger profiles_updated_at
  before update on public.profiles
  for each row execute function public.set_updated_at();

create trigger questionnaires_updated_at
  before update on public.questionnaires
  for each row execute function public.set_updated_at();

create function public.log_signup_questionnaire_completion()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  experiment_name text;
  experiment_variant text;
begin
  select
    p.signup_experiment,
    p.signup_experiment_variant
  into experiment_name, experiment_variant
  from public.profiles p
  where p.user_id = new.user_id;

  if experiment_name = 'signup_questionnaire_copy_v1'
    and experiment_variant in ('A', 'B')
  then
    insert into public.events (user_id, event_name, properties)
    values (
      new.user_id,
      'questionnaire_completed',
      jsonb_build_object(
        'experiment', experiment_name,
        'variant', experiment_variant
      )
    );
  end if;

  return new;
end;
$$;

create trigger questionnaire_completed_event
  after insert on public.questionnaires
  for each row execute function public.log_signup_questionnaire_completion();

create function public.create_generation_job(p_job_type public.generation_job_type)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  current_user_id uuid := auth.uid();
  new_job_id uuid;
begin
  if current_user_id is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  if not exists (
    select 1
    from public.questionnaires q
    where q.user_id = current_user_id
      and q.consent_health_data
  ) then
    raise exception 'A consented questionnaire is required' using errcode = '23514';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(current_user_id::text, 0));

  if p_job_type = 'initial' and exists (
    select 1
    from public.generation_jobs j
    where j.user_id = current_user_id
      and j.job_type = 'initial'
      and j.created_at >= date_trunc('day', now())
  ) then
    raise exception 'Daily generation limit reached' using errcode = 'P0001';
  end if;

  if p_job_type = 'adjustment' and exists (
    select 1
    from public.generation_jobs j
    where j.user_id = current_user_id
      and j.job_type = 'adjustment'
      and j.created_at >= now() - interval '7 days'
  ) then
    raise exception 'Weekly adjustment limit reached' using errcode = 'P0001';
  end if;

  insert into public.generation_jobs (user_id, job_type)
  values (current_user_id, p_job_type)
  returning id into new_job_id;

  if p_job_type = 'adjustment' then
    insert into public.events (user_id, event_name)
    values (current_user_id, 'weekly_adjustment_requested');
  end if;
  return new_job_id;
end;
$$;

create function public.claim_next_generation_job()
returns setof public.generation_jobs
language plpgsql
security definer
set search_path = ''
as $$
declare
  claimed public.generation_jobs;
begin
  update public.generation_jobs
  set status = 'failed',
      completed_at = now(),
      error_message = 'Превышено число попыток обработки. Попробуйте позже.'
  where attempt_count >= 3
    and (
      status = 'pending'
      or (status = 'running' and started_at < now() - interval '5 minutes')
    );

  select *
  into claimed
  from public.generation_jobs
  where attempt_count < 3
    and (
      status = 'pending'
      or (status = 'running' and started_at < now() - interval '5 minutes')
    )
  order by created_at
  for update skip locked
  limit 1;

  if not found then
    return;
  end if;

  update public.generation_jobs
  set status = 'running',
      attempt_count = attempt_count + 1,
      started_at = now(),
      error_message = null
  where id = claimed.id
  returning * into claimed;

  return next claimed;
end;
$$;

create function public.activate_program(p_program_id uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  owner_id uuid;
begin
  select user_id into owner_id
  from public.programs
  where id = p_program_id;

  if owner_id is null then
    raise exception 'Program not found' using errcode = 'P0002';
  end if;

  delete from public.workouts w
  using public.programs p
  where w.program_id = p.id
    and p.user_id = owner_id
    and p.id <> p_program_id
    and w.status = 'scheduled';

  update public.programs
  set is_active = false
  where user_id = owner_id and is_active;

  update public.programs
  set is_active = true
  where id = p_program_id;
end;
$$;

create function public.accept_program_adjustment(p_program_id uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  if not exists (
    select 1
    from public.programs p
    join public.generation_jobs j on j.program_id = p.id
    where p.id = p_program_id
      and p.user_id = auth.uid()
      and p.job_type = 'adjustment'
      and not p.is_active
      and j.status = 'done'
  ) then
    raise exception 'A completed adjustment proposal was not found' using errcode = 'P0002';
  end if;

  perform public.activate_program(p_program_id);
end;
$$;

create function public.complete_workout(p_workout_id uuid, p_sets jsonb)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  workout_row public.workouts;
  expected_set_count integer;
  actual_set_count integer;
begin
  if auth.uid() is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;
  if p_sets is null
    or jsonb_typeof(p_sets) <> 'array'
    or jsonb_array_length(p_sets) > 16
  then
    raise exception 'Invalid workout results' using errcode = '22023';
  end if;

  select * into workout_row
  from public.workouts
  where id = p_workout_id
    and user_id = auth.uid()
    and status = 'scheduled'
    and exists (
      select 1 from public.programs p
      where p.id = program_id and p.is_active
    )
  for update;

  if not found then
    raise exception 'Scheduled workout not found' using errcode = 'P0002';
  end if;

  select coalesce(sum((exercise ->> 'sets')::integer), 0)
  into expected_set_count
  from jsonb_array_elements(workout_row.exercises) as exercise;

  actual_set_count := jsonb_array_length(p_sets);
  if actual_set_count <> expected_set_count then
    raise exception 'Results must include every planned set' using errcode = '22023';
  end if;

  if exists (
    select 1
    from jsonb_to_recordset(p_sets) as submitted(exercise_id uuid, set_number integer, reps_completed integer, weight_kg numeric)
    where submitted.exercise_id is null
      or submitted.set_number is null
      or submitted.reps_completed is null
      or submitted.weight_kg is null
      or submitted.set_number < 1
      or submitted.set_number > 4
      or submitted.reps_completed < 0
      or submitted.reps_completed > 100
      or submitted.weight_kg < 0
      or submitted.weight_kg > 500
      or not exists (
        select 1
        from jsonb_array_elements(workout_row.exercises) as planned
        where planned ->> 'exerciseId' = submitted.exercise_id::text
          and submitted.set_number <= (planned ->> 'sets')::integer
      )
  ) then
    raise exception 'Results contain an invalid exercise or set' using errcode = '22023';
  end if;

  if (
    select count(*) <> count(distinct (submitted.exercise_id, submitted.set_number))
    from jsonb_to_recordset(p_sets) as submitted(exercise_id uuid, set_number integer, reps_completed integer, weight_kg numeric)
  ) then
    raise exception 'Duplicate workout set results' using errcode = '22023';
  end if;

  if not exists (
    select 1
    from jsonb_to_recordset(p_sets) as submitted(exercise_id uuid, set_number integer, reps_completed integer, weight_kg numeric)
    where submitted.reps_completed > 0
  ) then
    raise exception 'At least one set must contain completed repetitions' using errcode = '22023';
  end if;

  insert into public.workout_sets (
    workout_id,
    exercise_id,
    set_number,
    reps_completed,
    weight_kg
  )
  select
    p_workout_id,
    submitted.exercise_id,
    submitted.set_number,
    submitted.reps_completed,
    submitted.weight_kg
  from jsonb_to_recordset(p_sets) as submitted(
    exercise_id uuid,
    set_number integer,
    reps_completed integer,
    weight_kg numeric
  );

  update public.workouts
  set status = 'completed', completed_at = now()
  where id = p_workout_id;

  insert into public.events (user_id, event_name)
  values (auth.uid(), 'workout_completed');
  return p_workout_id;
end;
$$;

create function public.reschedule_workout(p_workout_id uuid, p_scheduled_date date)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;
  if p_scheduled_date < current_date or p_scheduled_date > current_date + 14 then
    raise exception 'Date must be within the next 14 days' using errcode = '22023';
  end if;

  update public.workouts
  set scheduled_date = p_scheduled_date
  where id = p_workout_id
    and user_id = auth.uid()
    and status = 'scheduled'
    and exists (
      select 1 from public.programs p
      where p.id = program_id and p.is_active
    );

  if not found then
    raise exception 'Scheduled workout not found' using errcode = 'P0002';
  end if;
end;
$$;

alter table public.profiles enable row level security;
alter table public.questionnaires enable row level security;
alter table public.exercises enable row level security;
alter table public.programs enable row level security;
alter table public.program_weeks enable row level security;
alter table public.generation_jobs enable row level security;
alter table public.workouts enable row level security;
alter table public.workout_sets enable row level security;
alter table public.reminders enable row level security;
alter table public.events enable row level security;

create policy "Profiles are readable by owner"
  on public.profiles for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "Profiles are insertable by owner"
  on public.profiles for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy "Profiles are editable by owner"
  on public.profiles for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "Questionnaires are readable by owner"
  on public.questionnaires for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "Questionnaires are insertable by owner"
  on public.questionnaires for insert to authenticated
  with check ((select auth.uid()) = user_id and consent_health_data);
create policy "Questionnaires are editable by owner"
  on public.questionnaires for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id and consent_health_data);

create policy "Active exercises are readable"
  on public.exercises for select to authenticated
  using (is_active);

create policy "Programs are readable by owner"
  on public.programs for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "Program weeks are readable by owner"
  on public.program_weeks for select to authenticated
  using (exists (
    select 1 from public.programs p
    where p.id = program_id and p.user_id = (select auth.uid())
  ));
create policy "Generation jobs are readable by owner"
  on public.generation_jobs for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "Workouts are readable by owner"
  on public.workouts for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "Workout sets are readable by owner"
  on public.workout_sets for select to authenticated
  using (exists (
    select 1 from public.workouts w
    where w.id = workout_id and w.user_id = (select auth.uid())
  ));
create policy "Reminders are readable by owner"
  on public.reminders for select to authenticated
  using ((select auth.uid()) = user_id);
revoke all on function public.create_generation_job(public.generation_job_type) from public, anon;
revoke all on function public.claim_next_generation_job() from public, anon, authenticated;
revoke all on function public.activate_program(uuid) from public, anon, authenticated;
revoke all on function public.accept_program_adjustment(uuid) from public, anon;
revoke all on function public.complete_workout(uuid, jsonb) from public, anon;
revoke all on function public.reschedule_workout(uuid, date) from public, anon;
grant execute on function public.create_generation_job(public.generation_job_type) to authenticated;
grant execute on function public.claim_next_generation_job() to service_role;
grant execute on function public.activate_program(uuid) to service_role;
grant execute on function public.accept_program_adjustment(uuid) to authenticated;
grant execute on function public.complete_workout(uuid, jsonb) to authenticated;
grant execute on function public.reschedule_workout(uuid, date) to authenticated;

grant select on public.exercises to authenticated;
grant select on public.profiles, public.questionnaires, public.programs,
  public.program_weeks, public.generation_jobs, public.workouts,
  public.workout_sets, public.reminders to authenticated;
grant update (reminders_enabled, reminder_email) on public.profiles to authenticated;
grant insert, update on public.questionnaires to authenticated;
revoke all on public.weekly_funnel_metrics from public, anon, authenticated;
grant select on public.weekly_funnel_metrics to service_role;
revoke all on public.signup_questionnaire_experiment_metrics from public, anon, authenticated;
grant select on public.signup_questionnaire_experiment_metrics to service_role;
grant usage, select on all sequences in schema public to authenticated;
