-- ClipForge — Parte 6 (paquete en inglés, derechos, campañas/series y reciclaje). Se puede correr varias veces.

-- 1) Traducción del paquete y resultado del chequeo de derechos, por clip.
alter table public.clips add column if not exists pack_en jsonb;
alter table public.clips add column if not exists copyright jsonb;

-- 2) Lista propia de derechos: lo que NO quieres publicar (canales, URLs, frases).
create table if not exists public.copyright_watchlist (
  id        bigserial primary key,
  patron    text not null,
  tipo      text not null default 'texto' check (tipo in ('texto', 'url')),
  nota      text,
  creado_en timestamptz not null default now()
);
create unique index if not exists copyright_watchlist_patron on public.copyright_watchlist (lower(patron));
alter table public.copyright_watchlist enable row level security;
revoke all on public.copyright_watchlist from anon, authenticated;

-- 3) Campañas y series: agrupan clips por programa, temporada o tema.
create table if not exists public.campaigns (
  id         uuid primary key default gen_random_uuid(),
  nombre     text not null,
  serie      text,
  plataforma text,
  objetivo   text,
  estado     text not null default 'activa' check (estado in ('activa', 'pausada', 'terminada')),
  notas      text,
  created_at timestamptz not null default now()
);
alter table public.campaigns enable row level security;
revoke all on public.campaigns from anon, authenticated;

alter table public.clips add column if not exists campaign_id uuid references public.campaigns(id) on delete set null;
alter table public.clips add column if not exists campaign_part int;
create index if not exists clips_campaign on public.clips (campaign_id) where campaign_id is not null;

-- 4) Reciclaje: clips viejos que valen la pena volver a salir con otro gancho.
create table if not exists public.recycle_queue (
  id         uuid primary key default gen_random_uuid(),
  clip_id    uuid not null references public.clips(id) on delete cascade,
  motivo     text,
  hook       text,
  estado     text not null default 'pendiente' check (estado in ('pendiente', 'programado', 'descartado')),
  created_at timestamptz not null default now(),
  unique (clip_id, estado)
);
alter table public.recycle_queue enable row level security;
revoke all on public.recycle_queue from anon, authenticated;

-- 5) Consulta de consumo del panel (una sola llamada, sin traer miles de filas al frontend).
create or replace function public.consumo_resumen()
returns jsonb
language sql
security definer
set search_path = public
as $$
  select jsonb_build_object(
    'clips', (select count(*) from public.clips),
    'bytes', (select coalesce(sum(size_bytes), 0) from public.clips),
    'sources', (select count(*) from public.sources),
    'posts', (select count(*) from public.posts),
    'jobs30', (select count(*) from public.jobs where created_at > now() - interval '30 days'),
    'jobs_error30', (select count(*) from public.jobs where created_at > now() - interval '30 days' and status = 'error'),
    'views', (select coalesce(sum(views), 0) from public.post_stats),
    'likes', (select coalesce(sum(likes), 0) from public.post_stats),
    'comments', (select coalesce(sum(comments), 0) from public.post_stats),
    'shares', (select coalesce(sum(shares), 0) from public.post_stats)
  );
$$;
revoke all on function public.consumo_resumen() from public, anon, authenticated;
grant execute on function public.consumo_resumen() to service_role;
