# Hoja de estilo — Reels Studio (HyperFrames + FFmpeg + Whisper + Edge TTS)

Basado en el flujo de 4 pasos de estudio de reels virales. Edita estos valores
(o deja que un agente los actualice analizando 2–3 videos en `studio/referencias/`).

## Ritmo y animación
- preset: punchy          # cinematic | punchy | minimal
- contrast: alternate     # dark | light | alternate (alterna escenas oscuras y claras)
- intro_dur: 2.2
- outro_dur: 2.2
- stamp: VIRAL            # etiqueta tipo sello en la esquina (ej. GRATIS, NUEVO, PASO A PASO)

## Subtítulos cinéticos
- highlight_color: "#FFD84D"   # palabra clave resaltada en amarillo
- outline: 7
- max_words: 3

## Transiciones y sonido
- whoosh: true            # efecto whoosh entre escenas
- boom_intro: true        # golpe sutil en el cuadro 0
- progress_bar: true      # barra de progreso animada arriba/abajo

## Notas de estilo (de tus referencias)
- Frases cortas (gancho en menos de 2 segundos).
- Cambios visuales cada 2–3 s con entrada tipo spring (`back.out(1.45)`).
- Tarjetas redondeadas con borde brillante y mucho aire alrededor.
- Alternar fondo oscuro neón con fondo claro limpio para mantener la retención.
