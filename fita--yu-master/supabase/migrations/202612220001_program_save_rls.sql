-- Ensure authenticated users can create and replace their own generated plans.
-- Safe to run more than once; every policy is added only when missing.
do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'programs'
      and policyname = 'Programs are insertable by owner'
  ) then
    create policy "Programs are insertable by owner"
      on public.programs for insert to authenticated
      with check ((select auth.uid()) = user_id);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'programs'
      and policyname = 'Programs are editable by owner'
  ) then
    create policy "Programs are editable by owner"
      on public.programs for update to authenticated
      using ((select auth.uid()) = user_id)
      with check ((select auth.uid()) = user_id);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'program_weeks'
      and policyname = 'Program weeks are insertable by owner'
  ) then
    create policy "Program weeks are insertable by owner"
      on public.program_weeks for insert to authenticated
      with check (exists (
        select 1 from public.programs p
        where p.id = program_id and p.user_id = (select auth.uid())
      ));
  end if;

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

grant insert, update on public.programs to authenticated;
grant insert on public.program_weeks, public.workouts to authenticated;

notify pgrst, 'reload schema';
