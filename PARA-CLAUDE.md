# ClipForge 2.0 — guía para otra IA (Claude)

Este documento explica **qué es el proyecto, cómo está armado y cómo se trabaja en él**.
Léelo completo antes de tocar código. Está escrito para que otra IA pueda continuar sin
romper nada.

---

## 1. Qué es

ClipForge 2.0 es una app web + un worker de video que:

- **Corta clips virales** de videos largos y de **directos** (YouTube, Twitch, Kick).
- **Crea shorts desde cero con IA** (guion, voz, imágenes/video y tarjetas animadas).
- **Publica** en redes (Facebook, Instagram, YouTube) y tiene modo **autopiloto**.
- Todo en **9:16 (1080x1920)**, estilo *faceless* (sin mostrar la cara del creador),
  con **tarjeta de gancho al inicio** y **cierre animado**.

La web **no procesa video**. Solo encola trabajos y muestra resultados.
El que trabaja es un **worker en Python dentro de Docker**, en una VM de 4 GB de RAM.

---

## 2. Repos y carpetas (importante)

| Ruta | Qué es |
|---|---|
| `C:\Users\nino\Documents\viral clip 2.0` | **Repositorio real** (GitHub `adonisventuramartinez-ai/viral-clip-2.0`, rama `main`). Aquí se edita y se hace commit/push. Vercel despliega de aquí. |
| `C:\Users\nino\Documents\Viral-Clips-1` | **Espejo local / carpeta viva del worker**. Tiene el `docker-compose.yml` que corre el contenedor. Se mantiene alineado con el repo real, pero **no es el repo principal**. |
| Proyecto viejo (`Viral-Clips`, sin el `-1`) | **Fuera de alcance**. No tocar. |

Regla: los cambios de código se hacen en `viral clip 2.0`, se commitean y se pushean.
`Viral-Clips-1` se usa para **correr** el worker (Docker) y se sincroniza cuando haga falta.

---

## 3. Stack

- **Web:** Next.js 14 (App Router) + React 18 + TypeScript. Desplegada en **Vercel**.
- **Base de datos / Auth / Storage:** **Supabase** (Postgres + RLS + buckets).
  Proyecto: `fbqskwqbngjfcwqukfpr` (`supabase-cinnabar-mountain`, plan free, us-east-1).
- **Worker:** Python 3 + FFmpeg + Whisper + yt-dlp, en **Docker**.
  Imagen `clipforge-worker`, contenedor `clipforge-worker`, `restart: unless-stopped`.
- **Storage de clips:** dos drivers según `STORAGE_DRIVER`:
  - `supabase` → bucket `clips`.
  - `r2` → Cloudflare R2 (S3 compatible).
  - El bucket `uploads` (branding, miniaturas, previews) **siempre** va en Supabase.
- **LLM:** Groq con **varias cuentas en rotación** (si una se agota, sigue la otra).
- **Video IA (Cine IA):** **Agnes** (`agnes-video-2.5-flash`), multicuenta, 1 video a la vez por cuenta.
- **Tarjetas / acabado:** **HyperFrames** (Apache-2.0, Chrome headless + FFmpeg, solo CPU).

---

## 4. Arquitectura (el corazón del asunto)

```
Navegador ──► Next.js en Vercel ──► Supabase (Postgres + Storage)
                                        ▲
                                        │  (polling, no HTTP entre ellos)
                                        ▼
                              Worker Python en Docker
                              (FFmpeg, Whisper, yt-dlp, IA)
```

- La web **inserta filas** en `sources` y `jobs`.
- El worker **hace polling** de `jobs WHERE status='queued'`, toma uno, lo marca `running`,
  lo procesa y escribe el resultado en `clips` + Storage.
- La web **lee** `clips`, `jobs`, `worker_status`, etc.
- **No hay API HTTP entre web y worker**: todo pasa por Supabase.
- `worker_status` (fila `id=1`) es el **latido**: si `seen_at` es viejo, la web avisa que el
  worker está apagado.

### Tipos de job (`jobs.type`)

| Tipo | Qué hace |
|---|---|
| `record` | Graba un directo (ver sección 6). |
| `analyze` | Analiza un video largo: transcripción, momentos, cortes. |
| `clip` | Renderiza clips a partir de un análisis. |
| `format` | Convierte/reencuadra a 9:16, 1:1 o 16:9 con filtros. |
| `transform` | “Modo Transformar” sobre un video existente. |
| `text_to_video` | “Crear con IA”: short desde un texto (formatos virales y Cine IA). |
| `search` | Búsqueda de videos/clips en fuentes externas. |

Cada job tiene `status` (`queued`/`running`/`done`/`error`), `attempts`, `locked_at`.
Si el worker muere a mitad, `requeue_stale()` devuelve a la cola los que llevan mucho en
`running` (salvo `record`, que no se reencola para no duplicar segmentos).

---

## 5. Flujo típico: video largo → clips

1. Usuario sube un archivo o pega un enlace → se crea `sources` + job `analyze`.
2. Worker descarga (yt-dlp) o usa el archivo, extrae audio y **transcribe** (Whisper local).
3. Detecta **momentos candidatos** (energía de audio, palabras clave, señales, escenas con
   PySceneDetect) y descarta los malos (`rejected_moments`).
4. Job `clip`: corta, reencuadra a 9:16 (framing con seguimiento de cara/objeto), normaliza
   audio, agrega subtítulos y gancho.
5. Sube el mp4 a Storage y crea la fila en `clips`.
6. La web lo muestra en Biblioteca / Resumen y permite publicarlo.

---

## 6. Directos (`worker/live.py`) — NO ROMPER

Es la parte más delicada. Un directo se graba **en vivo**, sin descargar todo después.

- Fuente principal: **YouTube**. También Twitch y Kick. **No romper ninguno de los tres.**
- `ffmpeg` graba en **segmentos** rotativos (sobreviven a un reinicio).
- Se transcribe por ventanas, se lee el **chat en vivo** y se detectan momentos calientes.
- Los clips se van generando **mientras el directo sigue**.
- El usuario puede mandar **comandos por el chat** (p. ej. sacar un clip ya).
- `sources.stop_requested` detiene el directo de forma limpia.
- `sources.progress` guarda el estado para la web.
- `locked_at` del job se renueva (`touch_job`) para que un directo largo no se considere muerto.
- Toda escritura auxiliar usa `_safe_write`: **un corte de Supabase no debe tumbar la grabación**.

Reglas de oro:
- Un solo contenedor `clipforge-worker` sano. **No reiniciar ni recrear sin necesidad.**
- Nunca reencolar un `record` a mano.
- Los avisos de `worker_status` no deben tumbar nada; el latido ahora reintenta con cliente nuevo.

---

## 7. Crear con IA (`/crear-ia`) — formatos virales

Formatos actuales: **misterio, historia, ciencia, dinero, 3d** (+ **Cine IA** aparte).

Pipeline (`worker/storyvideo.py`, `worker/cine_ia.py`):

1. **Guion** con LLM: gancho fuerte en los primeros segundos, desarrollo, cierre.
2. **Voz** (TTS): voces del sistema o **kokoro-onnx** como respaldo.
3. **Imágenes / video**: fondos generados o clips de Agnes (Cine IA).
4. **Tarjetas HyperFrames**: gancho (~2.6 s) y cierre (~2.4 s).
5. **Render** 1080x1920 con subtítulos, música y mezcla de audio.
6. **QA** opcional de fotogramas (moondream) y reporte.

### Tarjetas / HyperFrames (`worker/hyperframes.py`)

- Es una **capa de acabado**, no reemplaza a Agnes.
- Cada formato tiene **paleta y “look” propios** (`THEMES` / `LOOKS`):
  `cine`, `misterio`, `historia`, `ciencia`, `dinero`, `3d`.
  `historia` usa un look `paper` más sobrio.
- Fondos horneados con PIL; la animación es solo **transformadas GSAP** en Chrome headless.
- Variables:
  - `STORY_CARDS=1` (por defecto) → tarjetas en todos los formatos contados, incluido `3d`.
  - `CINE_CARDS=1` → tarjetas en Cine IA.
  - `HYPERFRAMES=0` → apaga todo.
- **Si falla una tarjeta, el trabajo NO se cae**: se entrega el video sin tarjeta y se avisa.

### 3D (`worker/three_d.py`)

Motor propio de escenas 3D animadas, sin GPU ni navegador. Movimiento real de cámara/objetos.

---

## 8. Complementos open source (`worker/extras.py`)

Todos son **opcionales** y tienen *fallback* silencioso:

| Complemento | Para qué | Variable |
|---|---|---|
| PySceneDetect | detectar cortes de escena en directos/videos | activo |
| rembg | recorte de persona para miniaturas (`thumb_plate`) | activo (modelo `u2netp` horneado) |
| kokoro-onnx | TTS de respaldo | activo (modelos en `/opt/kokoro`) |
| demucs | separar voz/música y limpiar voz | `LIVE_DEMUCS=0` (apagado por RAM) |
| moondream | QA visual de fotogramas | `QA_MOONDREAM=0` (apagado por RAM) |

La VM tiene **4 GB**: demucs y moondream se activan solo en una máquina con más RAM
(build pesado con `AI_PESADO=1` + `requirements-extra.txt`).

`extras.status()` imprime qué está disponible al arrancar
(ej.: `Complementos: cortes, miniatura, voz · faltan: audio, QA`).

---

## 9. Publicación

- **Página de Facebook:** se publica con **MONEY TOOLS `2188373035422926`**.
  **NUNCA** usar “Publicador Múltiple” `1567761398074359`.
- Caption del directo: una frase corta con sentido + `#lacasadealofoque3 #casaalofoque`
  + hashtags del tema. Si aparece Monchy/Cadena, poner el nombre.
  **Sin** `#fyp`, `#viral` ni `#shorts`.
- Publicadores: `publisher.py`, `publisher_ig.py`, `publisher_yt.py`; métricas en
  `metricas_posts` / `post_stats`.
- **Autopiloto:** `autopiloto_publicaciones` + `scheduler.py` + `/api/cron` (protegido con
  `CRON_SECRET`).

---

## 10. Base de datos (tablas principales)

- **Trabajo:** `sources`, `jobs`, `clips`, `rejected_moments`, `transcript_segments`.
- **Directos:** `live_commands`, `chat_messages`, `watch_channels`.
- **IA / búsqueda:** `clip_searches`, `clip_search_results`, `discovered_videos`, `discover_feeds`.
- **Publicación:** `posts`, `posts_programados`, `post_stats`, `metricas_posts`,
  `autopiloto_publicaciones`, `cuentas_fb`, `social_accounts`, `connections`.
- **Sistema:** `settings`, `app_switches`, `worker_status`, `notificaciones`, `rate_limit`,
  `accounts`, `usuarios_autorizados`, `cron_latido`, `best_hours`.

Migraciones SQL en `supabase/` (`legacy/PEGAR-AHORA.sql` es el paquete que se pega en el
**SQL Editor del dashboard**; no se corren por CLI).

---

## 11. Variables de entorno (solo nombres, nunca valores)

**Web (Vercel):**
`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` (llave **publishable**),
`SUPABASE_SECRET_KEY` (o `SUPABASE_SERVICE_ROLE_KEY`), `SUPABASE_URL`,
`APP_PASSWORD`, `SESSION_SECRET`, `ADMIN_PASSWORD`, `ENCRYPTION_KEY`, `CRON_SECRET`,
`STORAGE_DRIVER`, `R2_*`, `NEXT_PUBLIC_APP_URL`, `GITHUB_*`, `FB_*`.

**Worker (`worker/.env`):**
`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `STORAGE_DRIVER`, `R2_*`,
`GROQ_API_KEY*` (varias cuentas), `AGNES_*` (llaves), `STORY_CARDS`, `CINE_CARDS`,
`HYPERFRAMES`, `LIVE_DEMUCS`, `QA_MOONDREAM`, `TZ`, etc.

Notas:
- `NEXT_PUBLIC_*` se **fijan al compilar**: si cambian, hay que **redeployar**.
- La llave **publishable** (`sb_publishable_…`) es la correcta para `NEXT_PUBLIC_SUPABASE_ANON_KEY`.
  La llave anon legacy de otro proyecto causaba `401`.
- **Nunca imprimir** llaves, tokens ni contraseñas en logs, consola o respuestas.

---

## 12. Deploy y operación

**Web:** push a `main` → Vercel construye y publica `https://viral-clip-2-0.vercel.app`.
Login del panel: `POST /api/login` con `{ password }` (APP_PASSWORD) o `{ username, password }`
(cuenta de `accounts`). Cookie `cf_auth` / `cf_session` por 30 días.

**Worker (VM Docker Toolbox/Vagrant):**

```powershell
cd C:\DockerVM\vagrant
vagrant ssh -c "cd /vagrant && docker-compose up -d --no-build"
```

- `/vagrant` = `Viral-Clips-1\worker` (código, `.env`, `work/`, `logs/`).
- Usar **`docker-compose` v1** (no `docker compose`).
- Solo se montan `./work` y `./logs`: el código va **horneado en la imagen**.
  Para cambiar código del worker hay que **rebuild** o `docker cp` + reiniciar contenedor.
- `work/` guarda videos en proceso; `logs/worker.log` se rota solo.

**Diagnóstico web:** `GET /api/health` (con cookie) dice qué tablas fallan, si el bucket existe,
cuánto hace que se vio el worker y en qué proyecto de Supabase está conectado. No muestra llaves.

---

## 13. Reglas del proyecto (respetarlas siempre)

1. Solo el repo `viral-clip-2-0`; `Viral-Clips-1` es espejo. Proyecto viejo, fuera.
2. **No romper** YouTube / Twitch / Kick en los directos.
3. Publicar con **MONEY TOOLS** `2188373035422926`. Nunca “Publicador Múltiple”.
4. Caption del directo: frase con sentido + `#lacasadealofoque3 #casaalofoque` + tema.
   Sin `#fyp` / `#viral` / `#shorts`.
5. **Nunca** imprimir secretos, tokens, contraseñas ni llaves.
6. **Un solo** `clipforge-worker` sano. Evitar reiniciar/recrear sin motivo.
7. Agnes: **1 video a la vez por cuenta**, con reintentos y espera. No castigar por
   `video_queue_full`.
8. 3D con movimiento real y sin APIs de pago.
9. Todos los formatos virales llevan tarjetas/HyperFrames y su paleta.
10. Complementos pesados apagados por defecto (4 GB de RAM).
11. No commitear `public/` ni el `.mp4` de referencia que están sin trackear.

---

## 14. Estado actual (diciembre 2026)

- HyperFrames integrado con temas por formato; probado con 42 checks y un short real.
- `worker/extras.py` con PySceneDetect, rembg, kokoro, demucs y moondream (con fallbacks).
- Supabase: migraciones aplicadas; tablas nuevas verificadas.
- Login de producción **funcionando** con la nueva `APP_PASSWORD`.
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` actualizada con la publishable y redeploy hecho.
- Worker **healthy**, latido escribiendo bien; se cambió el cliente a HTTP/1.1 con reintento
  para eliminar los avisos de `ConnectionTerminated`.
- Panel nuevo: **Centro de mando** (`/panel`), **Salud** (`/salud`), **Actividad**
  (`/actividad`), **Atajos** (`/atajos`), buscador global (Ctrl+K), chip del worker y
  tema claro/oscuro. Ver `CHANGELOG.md`.
- API nueva de mantenimiento: `/api/stats`, `/api/doctor`, `/api/activity`, `/api/version`,
  `/api/worker`, `/api/clips/export`, `/api/clips/facets`, `/api/clips/search`,
  `/api/clips/bulk`, `/api/jobs/requeue`, `/api/jobs/clear`.
- `worker/maintenance.py`: limpieza conservadora de `work/` y `logs/` (informe por defecto;
  `--apply` para borrar). Probada con `test_maintenance.py` (12 checks).
- Ojo con `.vercelignore`: el patrón va como `/worker/` (con barra inicial) para no excluir
  `app/api/worker/` del deploy de Vercel.
- Pendiente: probar un short corto de cada formato (misterio, ciencia, dinero, 3D) con
  tarjetas activas y validar la estética a ojo (no hay proveedor de visión disponible).

---

## 15. Cómo trabajar (comandos útiles)

```powershell
# Web
cd "C:\Users\nino\Documents\viral clip 2.0"
npx tsc --noEmit          # tipos
npm run build             # build local (opcional)

# Worker: pruebas (dentro del contenedor, PYTHONPATH=/app)
cd C:\DockerVM\vagrant
vagrant ssh -c "docker exec -e PYTHONPATH=/app -w /app clipforge-worker python /app/test_hyperframes.py"

# Ver estado del worker
vagrant ssh -c "docker ps --format '{{.Names}} {{.Status}}'; docker logs --tail 20 clipforge-worker"

# Supabase (sin exponer llaves) con curl.exe, no Invoke-WebRequest
```

Al terminar: `git add` solo de lo que cambió, commit descriptivo y `git push origin main`.

---

## 16. Resumen en una frase

**ClipForge 2.0 = Next.js en Vercel + Supabase como cola/base + un worker Python en Docker
que corta directos, crea shorts con IA y los publica, con tarjetas HyperFrames por formato
y todo funcionando en 9:16 sin mostrar caras.**
