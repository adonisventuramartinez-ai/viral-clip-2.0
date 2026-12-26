# Reels Studio local (flujo de 4 pasos)

Esta carpeta replica la estructura para crear reels animados con las 4 herramientas
que ya trae el worker de ClipForge 2.0 (**HyperFrames + FFmpeg + Whisper + Edge TTS**,
más **kokoro-onnx** como respaldo offline si falla Edge TTS):

1. `videos/` — audios, grabaciones o videos base que quieras convertir en reel.
2. `referencias/` — suelta aquí 2–3 reels virales para extraer ritmo, transiciones y estilo.
3. `exportar/` — salida local opcional de tus reels renderizados (`reel_01.mp4`, etc.).
4. `../reglas/estilo.md` — hoja de estilo que lee el worker automáticamente (`preset`,
   `contrast`, `stamp`, `highlight_color`, `intro_dur`, `outro_dur`).

> En producción (Docker / Vercel), el worker también aplica estas reglas automáticamente
> desde `/crear-ia` y `/historias`, con fallback a FFmpeg/PIL si HyperFrames no está disponible.
