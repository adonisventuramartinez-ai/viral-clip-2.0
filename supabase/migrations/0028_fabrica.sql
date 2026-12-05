-- ClipForge · Parte 5 (modo fábrica: reglas de aprobación automática + bandeja rápida). Se puede correr varias veces.

-- Reglas del modo fábrica: una sola fila (id = 1). `enabled` empieza APAGADO: nada se aprueba solo hasta que lo enciendas en /bandeja.
create table if not exists public.fabrica (
  id             int primary key check (id = 1),
  enabled        boolean not null default false,
  reglas         jsonb not null default '{}'::jsonb,   -- umbrales y palabras prohibidas (ver worker/fabrica.py, DEFAULT_RULES)
  actualizado_en timestamptz not null default now()
);
insert into public.fabrica (id) values (1) on conflict (id) do nothing;
alter table public.fabrica enable row level security;

-- Qué decidió el motor en cada clip (para mostrar el motivo en la bandeja y no evaluar dos veces lo mismo).
alter table public.clips add column if not exists fabrica jsonb;
