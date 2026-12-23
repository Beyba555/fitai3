-- database: :memory:
do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'workouts'
      and policyname = 'Workouts are insertable by owner'
  ) then
    create policy "Workouts are insertable by owner"
      on public.workouts for insert to authenticated
      with check (
        (select auth.uid()) = user_id
        and exists (
          select 1 from public.programs p
          where p.id = program_id and p.user_id = (select auth.uid())
        )
      );
  end if;
end;
$$;

grant insert on public.workouts to authenticated;

create or replace function public.save_python_program(p_profile jsonb, p_program jsonb)
returns uuid
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_user_id uuid := auth.uid();
  v_program_id uuid;
  v_week integer;
  v_session record;
  v_session_count integer;
begin
  if v_user_id is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  insert into public.questionnaires (
    user_id, age, height_cm, weight_kg, sessions_per_week,
    experience, goal, equipment, injuries, consent_health_data
  ) values (
    v_user_id,
    (p_profile->>'age')::integer,
    (p_profile->>'height_cm')::numeric,
    (p_profile->>'weight_kg')::numeric,
    (p_profile->>'sessions_per_week')::smallint,
    p_profile->>'experience',
    p_profile->>'goal',
    array(select jsonb_array_elements_text(coalesce(p_profile->'equipment', '[]'::jsonb))),
    array(select jsonb_array_elements_text(coalesce(p_profile->'injuries', '[]'::jsonb))),
    true
  )
  on conflict (user_id) do update set
    age = excluded.age,
    height_cm = excluded.height_cm,
    weight_kg = excluded.weight_kg,
    sessions_per_week = excluded.sessions_per_week,
    experience = excluded.experience,
    goal = excluded.goal,
    equipment = excluded.equipment,
    injuries = excluded.injuries,
    consent_health_data = true,
    updated_at = now();

  update public.programs set is_active = false
  where user_id = v_user_id and is_active;

  insert into public.programs (user_id, job_type, is_active, title, summary)
  values (v_user_id, 'initial', true, p_program->>'title', p_program->>'summary')
  returning id into v_program_id;

  v_session_count := jsonb_array_length(p_program->'sessions');
  if v_session_count < 2 or v_session_count > 4 then
    raise exception 'Program must contain two to four sessions' using errcode = '22023';
  end if;

  for v_week in 1..4 loop
    insert into public.program_weeks (program_id, week_number, sessions)
    values (v_program_id, v_week, p_program->'sessions');

    for v_session in
      select value, ordinality
      from jsonb_array_elements(p_program->'sessions') with ordinality
    loop
      insert into public.workouts (
        user_id, program_id, week_number, session_index, title, exercises, scheduled_date
      ) values (
        v_user_id,
        v_program_id,
        v_week,
        (v_session.ordinality - 1)::integer,
        v_session.value->>'title',
        v_session.value->'exercises',
        current_date + ((v_week - 1) * 7)
          + floor((v_session.ordinality - 1) * 7.0 / v_session_count)::integer
      );
    end loop;
  end loop;

  return v_program_id;
end;
$$;

create or replace function public.complete_python_workout(p_workout_id uuid)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  update public.workouts
  set status = 'completed', completed_at = now()
  where id = p_workout_id
    and user_id = auth.uid()
    and status = 'scheduled'
    and exists (
      select 1 from public.programs p
      where p.id = public.workouts.program_id and p.is_active
    );

  if not found then
    raise exception 'Scheduled workout not found' using errcode = 'P0002';
  end if;

  insert into public.events (user_id, event_name)
  values (auth.uid(), 'workout_completed');

  return p_workout_id;
end;
$$;

revoke all on function public.complete_python_workout(uuid) from public, anon;
grant execute on function public.complete_python_workout(uuid) to authenticated;

notify pgrst, 'reload schema';
