-- Let the Python server create and replace a user's plan using their own JWT.
-- No service-role key is needed or exposed to the application.
create policy "Programs are insertable by owner"
  on public.programs for insert to authenticated
  with check ((select auth.uid()) = user_id);

create policy "Programs are editable by owner"
  on public.programs for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "Program weeks are insertable by owner"
  on public.program_weeks for insert to authenticated
  with check (exists (
    select 1 from public.programs p
    where p.id = program_id and p.user_id = (select auth.uid())
  ));

grant insert, update on public.programs to authenticated;
grant insert on public.program_weeks to authenticated;
