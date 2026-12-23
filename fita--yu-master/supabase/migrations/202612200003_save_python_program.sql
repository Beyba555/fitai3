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

  update public.programs
    set is_active = false
    where user_id = v_user_id and is_active;

  insert into public.programs (user_id, job_type, is_active, title, summary)
  values (v_user_id, 'initial', true, p_program->>'title', p_program->>'summary')
  returning id into v_program_id;

  for v_week in 1..4 loop
    insert into public.program_weeks (program_id, week_number, sessions)
    values (v_program_id, v_week, p_program->'sessions');
  end loop;

  return v_program_id;
end;
$$;

revoke all on function public.save_python_program(jsonb, jsonb) from public, anon;
grant execute on function public.save_python_program(jsonb, jsonb) to authenticated;
