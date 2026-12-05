# ClipForge

Convierte podcasts y videos en clips verticales virales con subtítulos.

- **Web** (Next.js → Vercel): crear trabajos, ver progreso y clips, descargar.
- **Base de datos y archivos** (Supabase): tablas, cola de trabajos y Storage.
- **Worker** (carpeta `worker/`, corre en tu PC con Docker): descarga, transcribe (Groq Whisper), elige momentos (Llama en Groq, gratis) y corta con ffmpeg.

## Puesta en marcha

1. **Supabase → SQL Editor:** ejecuta en orden `0001_init.sql`, `0002_worker.sql`, `0003_live.sql` y **`0004_comunidad.sql`** (crea `layout`/`custom_crop` que faltaban, el ranking y las tablas de comunidad).
2. **Vercel → Settings → Environment Variables:** además de las de Supabase, agrega `APP_PASSWORD` (la contraseña que quieras). Luego *Redeploy*.
   Sin `APP_PASSWORD` la página responde 503 a propósito: las rutas /api usan la service role key y no deben quedar abiertas.
3. **Worker:** sigue `worker/README.md` (necesita `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` y `GROQ_API_KEY`).
4. Entra a tu página, pon la contraseña, ve a *Crear clips*, pega un link con un tramo corto y mira la *Biblioteca*.

## Estado por partes
- Parte 1 – interfaz y esquema: listo.
- Parte 2 – worker VOD: listo.
- Parte 3 – web conectada a datos reales + contraseña: listo.
- Parte 4 – modo En vivo (grabación + chat): listo.
- Parte 5 – "Pasar a narrado" y "Crear resumen": listo.
- Modo Transformar (Anti-Penalización): listo. Ver `docs/guias/TRANSFORMAR-CLIP.md`.
- Crear con IA (`/crear-ia`): listo. Ver `docs/guias/CREAR-CON-IA.md`.

Si vienes de una instalación antigua, ejecuta `supabase/legacy/0017_transform.sql` y
`supabase/legacy/0018_ia.sql` una vez cada uno (o solo `0018`, que también cubre lo anterior).

## Complementos (gratis y sin GPU)
- **Cine IA** (`worker/cine_ia.py` + `worker/agnes.py`): short cinematográfico con clips de video IA, voz, subtítulos y música.
- **Tarjetas animadas** (`worker/hyperframes.py`): gancho al inicio y cierre con HTML+GSAP renderizado a MP4 por HyperFrames (Apache-2.0, solo CPU). Entran en **todos los formatos**, cada uno con su paleta.
- **Motor 3D** (`worker/three_d.py`): escenas 3D propias con órbita, dolly-in y luces, sin APIs de pago.
- **Extras** (`worker/extras.py`): rembg para miniaturas, PySceneDetect para los cortes del directo, kokoro-onnx como voz de respaldo, demucs y moondream opcionales.

La lista completa de proyectos evaluados (estrellas, licencia, coste real y veredicto) está en
`worker/COMPLEMENTOS.md`.

