-- ClipForge · Parte 4 (calibración del score con datos reales + A/B de ganchos). Se puede correr varias veces.

-- 1) Modelo de calibración: una sola fila (id = 1). `aplicar` lo enciendes tú desde /calibracion.
create table if not exists public.calibracion (
  id             int primary key check (id = 1),
  informe        jsonb,                          -- último informe (clips usados, correlaciones, bandas, motivo)
  modelo         jsonb,                          -- pesos; solo existe si hubo mejora real en validación cruzada
  aplicar        boolean not null default false, -- true: el worker usa el modelo al elegir momentos
  actualizado_en timestamptz not null default now()
);
insert into public.calibracion (id) values (1) on conflict (id) do nothing;
alter table public.calibracion enable row level security;

-- 2) Experimentos de ganchos: el clip original es el campeón (A) y el worker crea un retador (B) con OTRO gancho.
--    La web inserta la fila en 'pendiente'; el worker genera los ganchos, elige un ángulo y crea el clip B.
create table if not exists public.hook_experimentos (
  id          uuid primary key default gen_random_uuid(),
  clip_a      uuid not null references public.clips(id) on delete cascade,
  clip_b      uuid references public.clips(id) on delete set null,
  hook_b      text,
  angulo_b    text,
  ideas       jsonb,                             -- las variantes que se generaron (por si quieres elegir otra)
  estado      text not null default 'pendiente' check (estado in ('pendiente','abierto','cerrado','error')),
  ganador     text check (ganador in ('A','B','empate')),
  mejora      numeric,                           -- ventaja del ganador sobre el otro (0.25 = 25 %)
  error       text,
  creado_en   timestamptz not null default now(),
  cerrado_en  timestamptz
);
create unique index if not exists hook_experimentos_un_activo on public.hook_experimentos (clip_a) where estado in ('pendiente','abierto');
create index if not exists hook_experimentos_estado on public.hook_experimentos (estado, creado_en desc);
alter table public.hook_experimentos enable row level security;
