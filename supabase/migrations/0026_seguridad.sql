-- ClipForge · Parte 3 (seguridad). Se puede correr varias veces.

-- 1) rate_limit era la única tabla sin RLS: sin políticas, solo la service role (la web y el worker) puede tocarla.
alter table public.rate_limit enable row level security;
revoke all on public.rate_limit from anon, authenticated;

-- 2) Limpieza: los contadores viejos no sirven de nada y la tabla crece con cada IP que prueba el login.
create or replace function public.rl_purge(p_horas int default 24)
returns int
language plpgsql
security definer
set search_path = public
as $$
declare n int;
begin
  delete from public.rate_limit where ventana_inicio < now() - make_interval(hours => p_horas);
  get diagnostics n = row_count;
  return n;
end;
$$;

revoke all on function public.rl_purge(int) from public, anon, authenticated;
grant execute on function public.rl_purge(int) to service_role;
