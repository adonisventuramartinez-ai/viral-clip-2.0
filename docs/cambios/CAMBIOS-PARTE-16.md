# Parte 16: música, gancho hablado, inglés, derechos y reciclaje

Incluye estas mejoras sin APIs de pago. Requiere correr `supabase/migrations/0029_parte16.sql` (se puede repetir) y reconstruir o actualizar el worker.

## Qué agrega

- **Música por estado de ánimo con ducking** (`worker/music.py`): elige `epico`, `alegre`, `tenso`, `calma` o `misterio` por lo que se dice y el tipo de contenido. Usa tu biblioteca local `worker/music/<mood>/` o sintetiza un colchón suave con ffmpeg. La música baja sola cuando alguien habla (`sidechaincompress`) y nunca tapa la voz.
- **Voz del gancho** (`worker/hookvoice.py`): una voz local (edge-tts / gTTS / espeak) dice el gancho en los primeros segundos, encima del audio real. Apagado por defecto.
- **Paquete en inglés** (`worker/translate.py`): traduce título, descripción, ganchos y primer comentario con las mismas llaves de IA. Opcional y con respaldo: si la IA falla, el clip sale igual.
- **Derechos de autor** (`worker/copyright.py`): lista propia de canales, URLs o frases que no quieres publicar. El clip que coincide queda marcado con el motivo.
- **Reciclaje inteligente** (`worker/recycle.py` + `/reciclaje`): busca clips de más de `RECYCLE_DAYS` días con `RECYCLE_MIN_VIEWS` vistas y pide un re-render con otro gancho, guardado como clip NUEVO.
- **Campañas y series** (`/campanas`): agrupa clips por programa, temporada o tema; pausa, activa o termina una campaña.
- **Consumo** (`/consumo`): clips, almacenamiento, fuentes, publicaciones, trabajos de 30 días, errores y métricas de `post_stats` en una sola vista.
- **PWA**: manifiesto, icono y service worker mínimo; la app abre aunque se caiga la red. Nunca cachea `/api`.

## Interruptores (`worker/.env`)

| Variable | Por defecto | Qué hace |
| --- | --- | --- |
| `CLIP_MUSIC` | `auto` | `auto` solo en reality/juego/directo; `1` siempre; `0` nunca |
| `MUSIC_VOLUME` | `0.14` | Volumen base de la música (0.03–0.50) |
| `HOOK_TTS` | `0` | `1` = voz dice el gancho al inicio |
| `HOOK_TTS_VOLUME` | `0.95` | Volumen de esa voz |
| `TRANSLATE_EN` | `0` | `1` = traducir el paquete al inglés |
| `TRANSLATE_CAPTIONS` | `0` | `1` = traducir también los subtítulos (gasta más IA) |
| `COPYRIGHT_CHECK` | `1` | `0` = no revisar la lista de derechos |
| `RECYCLE_DAYS` | `7` | Antigüedad mínima para reciclar |
| `RECYCLE_MIN_VIEWS` | `200` | Vistas mínimas para reciclar |

También se puede forzar por trabajo con `opts["music"]` y `opts["hook_tts"]`.

## Pruebas

`worker/test_parte16.py` (29 comprobaciones puras). Las 39 suites del worker pasan; `tsc --noEmit`, `next build`, los 60 tests de Vitest y los tests de `test_parte14`/`test_captions` también.

## Límites honestos

- La música sintetizada es un colchón sencillo, no una canción: para acabado profesional, llena `worker/music/<mood>/` con tus pistas.
- El detector de derechos es una lista propia, no un fingerprint acústico: no reconoce una canción por su audio.
- Los clips de directo no se pueden reciclar/re-renderizar (el directo ya no existe); solo los de video.
- La traducción de subtítulos se guarda como dato; el render sigue saliendo en el idioma original salvo que uses el paquete en inglés para publicar.
