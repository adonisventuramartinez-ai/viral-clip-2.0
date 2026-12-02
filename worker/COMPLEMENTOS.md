# Complementos open source del worker

Regla de la casa: **gratis, sin tarjeta y sin GPU**. Solo licencias permisivas
(MIT / Apache-2.0 / BSD / ISC). Nada de APIs de pago ni de subir el video a un
servicio externo.

## Instalado y funcionando

| Proyecto | Estrellas | Licencia | Para qué | Cómo entra |
|---|---|---|---|---|
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 94.7k | Apache-2.0 | Tarjetas y títulos animados (HTML+GSAP → MP4 con Chrome headless y FFmpeg). Solo CPU. | `worker/hyperframes.py`, en la imagen del worker desde el `Dockerfile` |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | — | Unlicense | Descargar la fuente (YouTube, Kick, etc.) | ya venía en la imagen |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | — | MIT | Transcribir palabra por palabra para los subtítulos | `requirements.txt` |
| [rany2/edge-tts](https://github.com/rany2/edge-tts) | — | GPL-3.0 (uso local) | Voz en off con marcas de tiempo por palabra | `requirements.txt` |
| [opencv](https://github.com/opencv/opencv) + YuNet | — | Apache-2.0 | Encuadre 9:16 siguiendo la cara | `opencv-python-headless` |
| [Indigo128/chat-downloader](https://github.com/Indigo128/chat-downloader) | — | MIT | Leer el chat de los directos | `requirements.txt` |
| FFmpeg | — | LGPL/GPL | Montaje, subtítulos ASS, loudnorm, filtros | en la imagen |

### Cómo se usan las tarjetas

- `CINE_CARDS=1` (por defecto): Cine IA abre con una tarjeta de gancho de 2,6 s y
  cierra con una de 2,4 s. Los subtítulos se corren solos para seguir cuadrando.
- `STORY_CARDS=1` (apagado): lo mismo para misterio / historia / ciencia / dinero.
- `HYPERFRAMES=0`: apaga todo y el video sale como antes.
- Si Node, Chrome o el render fallan, el worker **sigue sin tarjetas** en vez de
  romper el trabajo.
- Rendimiento medido en la VM (4 vCPU): ~35 s por tarjeta. Un video de 45 s
  suma ~70 s, no minutos.

Truco importante: el fondo (degradado, rayos, viñeta y grano) se hornea con PIL y
el HTML solo anima transformaciones y opacidad. Con blur y ruido SVG en vivo
Chrome tarda 2 s por cuadro; así baja a ~0,3 s.

## Evaluados y listos para conectar

| Proyecto | Estrellas | Licencia | Para qué | Coste real |
|---|---|---|---|---|
| [danielgatis/rembg](https://github.com/danielgatis/rembg) | 25.9k | MIT | Quitar el fondo (recortes para miniaturas y overlays) | `pip install rembg`, modelos ONNX ~170 MB, CPU |
| [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | 5.7k | BSD-3 | Detectar cortes de escena en el material fuente (mejores momentos) | `pip install scenedetect`, CPU rápida |
| [librosa/librosa](https://github.com/librosa/librosa) | 9.3k | ISC | Detectar el pulso de la música para cortar a tiempo | `pip install librosa`, CPU |
| [thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | 2.9k | MIT | Voz neuronal offline (respaldo si edge-tts falla o limita) | `pip install kokoro-onnx`, ~350 MB, CPU |
| [facebookresearch/demucs](https://github.com/facebookresearch/demucs) | 10.4k | MIT | Separar voz y música para bajar la música sin tapar la voz | CPU lenta (~1× tiempo real) |
| [vikhyat/moondream](https://github.com/vikhyat/moondream) | 10.2k | Apache-2.0 | Revisar cuadros y avisar si salen negros o sin texto | 1.8B, CPU lenta pero usable en 3-4 cuadros |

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

1. `rembg` para miniaturas con el sujeto recortado (impacto visual inmediato, poco riesgo).
2. `PySceneDetect` para elegir mejores cortes en los directos.
3. `moondream` para un control de calidad automático ("¿esta escena está negra?").
