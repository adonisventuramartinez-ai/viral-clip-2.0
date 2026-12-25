# Integración de herramientas (2.0)

Objetivo: usar estas herramientas como base para que Viral Clip 2.0 genere videos más virales (hooks, ritmo, subtítulos, explicativos, 3D, publicación).

## Mapa (qué aporta cada una)

| Herramienta | Qué aporta | Cómo se usa en 2.0 |
|---|---|---|
| HyperFrames (heygen-com/hyperframes) | Render HTML/GSAP -> MP4 para tarjetas/animaciones | **Ya instalado en Docker**. Base para tarjetas y futuro render de escenas animadas. |
| OpenMontage | Pipeline de montaje | Referencia para pipeline de montaje/plantillas (roadmap). |
| video-use | Automatización de edición de video por browser | Referencia para automatizar editores web (roadmap). |
| lemo-opuscar | Clipping/recorte inteligente | Referencia para mejorar selección de momentos. |
| video-shotcraft | Planificación de shots/guion a video | Referencia para formato explicativo por pasos/escenas. |
| brag | Ranking/benchmark de highlights | Referencia para mejorar score viral/selección de clips. |
| AutoClip | Auto-clipping | Referencia para pipeline de highlights. |
| OpenMotion | Motion graphics | Referencia para escenas explicativas animadas. |
| rea-video | Reasoning + video editing | Referencia para decisiones de edición por IA. |
| ffmpeg-skill | Recetas FFmpeg | Referencia para presets FFmpeg (subtítulos, zoompan, loudnorm, shorts). |

## Integrado ahora (código real en 2.0)
- worker/explicativo.py: **nuevo formato Explicativo animado** (hook + pasos numerados + CTA + subtítulos + voz). Funciona con el stack actual (FFmpeg/Pillow/edge-tts).
- worker/ai_video.py: dispatch de explicativo.
- pp/api/jobs/route.ts: acepta kind explicativo (tema/demo/steps/voice).
- worker/historia_animada.py + /historias: historias animadas (ya integrado).
- worker/storyvideo.py: kit de publicación automático (títulos/CTA/hashtags).
- HyperFrames: ya en Dockerfile.

## Siguiente integración recomendada (alto impacto)
1. Conectar HyperFrames para render real de escenas explicativas (más "brutal"/3D visual).
2. Usar lógica tipo AutoClip/brag para mejorar selección de momentos virales.
3. Plantillas OpenMotion/Shotcraft: "dato curioso", "4 pasos", "antes/después".
4. Exportar "kit de publicación" completo (título/descr/hashtags/thumbnail) en todos los formatos.
5. QA automático antes de subir (negro, silencio, subtítulos quemados).

## Nota
Los repos se clonaron localmente en 	ools-external/ (ignorado por git) como referencia. No se suben al repo para no inflarlo.
