# Complementos open source del worker

Regla de la casa: **gratis, sin tarjeta y sin GPU**. Solo licencias permisivas
(MIT / Apache-2.0 / BSD / ISC). Nada de APIs de pago ni de subir el video a un
servicio externo.

## Instalado y funcionando

| Proyecto | Estrellas | Licencia | Para qué | Cómo entra |
|---|---|---|---|---|
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 94.7k | Apache-2.0 | Tarjetas y títulos animados (HTML+GSAP → MP4 con Chrome headless y FFmpeg). Solo CPU. | `worker/hyperframes.py`, horneado en la imagen |
| [danielgatis/rembg](https://github.com/danielgatis/rembg) | 25.9k | MIT | Recorta el sujeto: la miniatura sale con fondo desenfocado y la persona nítida | `worker/extras.py` + `thumb.py`; modelo `u2netp` en la imagen |
| [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | 5.7k | BSD-3 | Cortes de escena de verdad en los directos (mejores momentos) | `worker/extras.py` + `live.py` |
| [thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | 2.9k | MIT | Voz neuronal offline de respaldo si edge-tts falla o limita | `worker/extras.py` + `storyvideo.py`; modelo en la imagen |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | — | Unlicense | Descargar la fuente (YouTube, Kick, etc.) | ya venía en la imagen |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | — | MIT | Transcribir palabra por palabra para los subtítulos | `requirements.txt` |
| [rany2/edge-tts](https://github.com/rany2/edge-tts) | — | GPL-3.0 (uso local) | Voz en off con marcas de tiempo por palabra | `requirements.txt` |
| [opencv](https://github.com/opencv/opencv) + YuNet | — | Apache-2.0 | Encuadre 9:16 siguiendo la cara | `opencv-python-headless` |
| [Indigo128/chat-downloader](https://github.com/Indigo128/chat-downloader) | — | MIT | Leer el chat de los directos | `requirements.txt` |
| FFmpeg | — | LGPL/GPL | Montaje, subtítulos ASS, loudnorm, filtros | en la imagen |

### Cómo se usan las tarjetas (todos los formatos)

- **Cine IA** y **misterio / historia / ciencia / dinero / 3D** abren con una
  tarjeta de gancho de 2,6 s y cierran con una de 2,4 s. Los subtítulos se corren
  solos para seguir cuadrando con la voz.
- Cada formato entra con **su paleta** (la misma de sus escenas): misterio azul
  noche y amarillo, historia papel y óxido, ciencia azul y cian, dinero negro y
  oro, 3D violeta, Cine IA cálido.
- `STORY_CARDS=0` apaga las tarjetas de los formatos contados; `CINE_CARDS=0` las
  de Cine IA; `HYPERFRAMES=0` apaga todo.
- Si Node, Chrome o el render fallan, el worker **sigue sin tarjetas** en vez de
  romper el trabajo.
- Rendimiento medido en la VM (4 vCPU): ~35 s por tarjeta. Un video de 45 s
  suma ~70 s, no minutos.

Truco importante: el fondo (degradado, rayos, viñeta y grano) se hornea con PIL y
el HTML solo anima transformaciones y opacidad. Con blur y ruido SVG en vivo
Chrome tarda 2 s por cuadro; así baja a ~0,3 s.

### Cómo se usan los otros

- **rembg**: `THUMB_CUTOUT=1` (por defecto) en cada miniatura. Si falta el modelo
  o falla, devuelve la miniatura normal.
- **PySceneDetect**: se suma a la pista de "acción" del modo En vivo. Sin él, el
  worker usa el cambio de píxeles de siempre.
- **kokoro-onnx**: solo entra si edge-tts falla dos veces. La voz sale del modelo
  local, sin internet. `KOKORO_DOWNLOAD=1` permite bajarlo en el primer uso si no
  está horneado.
- **demucs** (`LIVE_DEMUCS=1`): separa voz y música en los clips de directo, sube
  la voz y baja el fondo. Apagado por defecto.
- **moondream** (`QA_MOONDREAM=1`): revisa 3 cuadros del video final y avisa en el
  log si algo salió negro o vacío. Nunca cambia el video.

## Pesados (piden más RAM)

| Proyecto | Estrellas | Licencia | Para qué | Coste real |
|---|---|---|---|---|
| [facebookresearch/demucs](https://github.com/facebookresearch/demucs) | 10.4k | MIT | Separar voz y música para bajar la música sin tapar la voz | torch CPU (~1 GB de imagen) y ~2 GB de RAM |
| [vikhyat/moondream](https://github.com/vikhyat/moondream) | 10.2k | Apache-2.0 | Revisar cuadros y avisar si salen negros o sin texto | 1.8B; ~4 GB de RAM en CPU |

La VM del worker tiene **4 GB de RAM**, así que estos dos vienen apagados. Con 8 GB
o más: `docker build --build-arg AI_PESADO=1 ...` y luego `LIVE_DEMUCS=1` /
`QA_MOONDREAM=1` en el `.env`. El detalle está en `requirements-extra.txt`.

## Evaluados y listos para conectar

| Proyecto | Estrellas | Licencia | Para qué | Coste real |
|---|---|---|---|---|
| [librosa/librosa](https://github.com/librosa/librosa) | 9.3k | ISC | Detectar el pulso de la música para cortar a tiempo | `pip install librosa`, CPU |

## Descartados (y por qué)

| Proyecto | Motivo |
|---|---|
| [xinntao/Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | Subir 720p→1080p de verdad pide GPU (Vulkan); en CPU es más lento que el video |
| [hzwer/Practical-RIFE](https://github.com/hzwer/Practical-RIFE) | Interpolar 30→60 fps pide GPU |
| ComfyUI / modelos de video locales | Piden GPU con VRAM; Agnes ya cubre el video IA gratis |
| Subidores no oficiales de TikTok | Rompen los términos de la plataforma; se publica con MONEY TOOLS |

## Referencia (no se instala, se copian ideas)

| Proyecto | Estrellas | Licencia | Qué mirar |
|---|---|---|---|
| [mutonby/openshorts](https://github.com/mutonby/openshorts) | 10.2k | MIT | Detección de momentos, seguimiento de cara y el truco de apilar dos personas cuando hablan en pantalla dividida |

## Siguiente paso sugerido

1. `librosa` para cortar al pulso de la música en Cine IA.
2. Probar `LIVE_DEMUCS=1` en un directo con música de fondo.
3. Activar `QA_MOONDREAM=1` en un equipo con 8 GB para el control de calidad.
