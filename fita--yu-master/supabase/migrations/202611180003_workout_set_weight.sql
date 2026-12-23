alter table public.workout_sets
  add column if not exists weight_kg numeric(6, 2) not null default 0
  check (weight_kg between 0 and 500);

create or replace function public.complete_workout(p_workout_id uuid, p_sets jsonb)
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
    from jsonb_to_recordset(p_sets) as submitted(
      exercise_id uuid,
      set_number integer,
      reps_completed integer,
      weight_kg numeric
    )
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
    raise exception 'Results contain an invalid exercise, set, or weight' using errcode = '22023';
  end if;

  if (
    select count(*) <> count(distinct (submitted.exercise_id, submitted.set_number))
    from jsonb_to_recordset(p_sets) as submitted(
      exercise_id uuid,
      set_number integer,
      reps_completed integer,
      weight_kg numeric
    )
  ) then
    raise exception 'Duplicate workout set results' using errcode = '22023';
  end if;

  if not exists (
    select 1
    from jsonb_to_recordset(p_sets) as submitted(
      exercise_id uuid,
      set_number integer,
      reps_completed integer,
      weight_kg numeric
    )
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
