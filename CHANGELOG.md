# Novedades de ClipForge 2.0

## Historias animadas

- Nueva página `/historias`: tema, voz, duración (15–60 s), llamada a la acción, demo o guion con IA y progreso.
- Worker: protagonista propio con 5 emociones, 6 fondos, 8 objetos, cámara y partículas, subtítulos por palabra y cierre.
- Retención y publicación: gancho en pantalla, planos cada 2 s, destellos, barra de progreso, sonido generado, y descripción y hashtags con el video.
- Guion JSON validado; assets reemplazables en `worker/assets/historias/`. Prueba: `worker/test_historia.py`.
- Arreglado: el tema no llegaba al worker y «Reintentar» encolaba los videos con IA como descarga.

## Diciembre 2026 — video con IA más fuerte
- Nuevo formato **Animación 3D** (estilo película 3D): personaje fijo en todas las escenas, misma semilla, color y cámara propios.
- Los shorts con IA ahora alcanzan la duración pedida (hasta 90 s; por defecto 65 s, sobre el mínimo de 1 min de TikTok).
- Etiqueta "Contenido creado con ayuda de IA" al publicar y marca de contenido sintético en YouTube (`AI_DISCLOSURE=0` la quita).
- Imágenes con IA gratis en tu PC con Stable Diffusion (`LOCAL_SD_URL`, guía en `worker/IMAGENES-LOCAL.md`).
- Descargas firmadas sin `x-amz-checksum-mode` (arreglo del `ERR_INVALID_RESPONSE` con Tigris/R2).

## Parte 4 — Calibración del score y A/B de ganchos
- Pantalla **Calibración y A/B** (`/calibracion`): compara el score de la IA con vistas y reacciones reales y solo propone un ajuste si mejora de verdad (con prueba contra la suerte).
- A/B de ganchos: el worker crea un retador con otro gancho, mide ambos y aprende qué ángulos ganan.
- Requiere correr `0027_calibracion_ab.sql`. Detalles en `docs/cambios/CAMBIOS-REFACTOR-4-CALIBRACION.md`.

## Diciembre 2026 — editor de clips a otro nivel

### Vista previa real
- Escenario 9:16 tipo teléfono con la interfaz de TikTok encima: zonas seguras, rail de acciones, usuario y pie.
- Dos modos: **Publicado** (cómo se verá al salir) y **Corte** (guía del encuadre con la línea real del worker).
- Subtítulos tipo karaoke: resaltan la palabra que se está hablando, sin quemar nada en el video.
- Repetir solo el corte (`L`), paso por cuadros (`,` y `.`), marcar inicio/fin con `I`/`O`.

### Paquete de publicación
- Pestaña **Paquete** con el texto listo para TikTok, Reels y Shorts, copiado en un toque.
- Ganchos y títulos sugeridos: se aplican como gancho en pantalla con un clic.
- Checklist "Antes de publicar" en vivo y desglose del puntaje por momento, título, arranque y duración.
- Aviso del navegador si cierras con cambios sin guardar; botón **Descartar** en dos pasos.

### Índice del editor
- Filtros por estado (listos, en revisión, aprobados, publicados, favoritos), búsqueda y orden por recencia, puntaje o duración.
- Tarjetas con puntaje, duración, formatos disponibles, estado de publicación y favorito.

### Subtítulos estilo OpusClip
- Nuevo estilo por defecto: una palabra a la vez en una **cajita lima** con texto oscuro, contorno fuerte y entrada con pop.
- Presets en Ajustes y en el editor: cajita lima, cajita amarilla, blanco + palabra lima, karaoke, neón, fuego y minimalista.
- La cajita se puede apagar y volver al resaltado por color; el texto largo se achica solo para no salirse del cuadro.
- El editor permite probar el estilo **solo para ese clip**: viaja con el reencolado y no cambia la marca general.
- La vista previa karaoke usa los mismos colores, tamaño, borde, mayúsculas y pop que el video final.
- Pruebas del worker ampliadas: ASS con `CapBox`, una palabra por evento, color por persona y ajuste de palabras largas.

### Títulos que dicen de quién es el clip
- El worker lee el **título y el canal** del video original y se los pasa a la IA: si el clip trata de Manuel, el título dice "Manuel…".
- Si el canal es claramente una persona ("Manuel Oficial" → "Manuel") y la IA no la nombró, el título la antepone solo.
- Los clips del directo también usan el nombre del canal/directo; las captions y el paquete por red reciben la misma pista.
- Regla nueva en los prompts: usar solo nombres del material, la transcripción o el elenco; nunca inventar uno.

## Diciembre 2026 — tanda de mejoras (panel, salud y calidad de vida)

### Panel y navegación
- **Centro de mando** (`/panel`): contadores de clips, cola, errores y worker; últimos clips; mantenimiento rápido.
- **Salud del sistema** (`/salud`): revisa variables presentes, tablas de Supabase y latido del worker sin mostrar secretos.
- **Actividad** (`/actividad`): trabajos, clips, avisos y fuentes mezclados por fecha, con filtros por tipo.
- **Atajos** (`/atajos`): lista real de atajos de teclado.
- **Buscador global** (Ctrl/⌘ + K): salta a cualquier página o acción.
- Atajos de navegación: `G` + `B/P/C/A/V/S/Q`.
- Barra superior con **estado del worker** en vivo y **tema claro/oscuro** (se recuerda).
- Pie con commit y entorno desplegado.
- La barra lateral ya no marca dos secciones a la vez (`/crear` vs `/crear-ia`).

### Componentes reutilizables
- Toasts propios (`lib/toast` + `Toaster`), sin dependencias nuevas.
- Botón de copiar, botón de confirmación en dos pasos, favoritos por navegador.
- Skeletons de carga, estado vacío con llamada a la acción, botón "volver arriba".
- `ScoreBadge`, `StatCard`, `RelativeTime`, `ExportButton`.

### API nueva
- `GET /api/stats` — contadores del panel.
- `GET /api/doctor` — diagnóstico de entorno, tablas y worker.
- `GET /api/activity` — feed unificado.
- `GET /api/version` — commit/entorno desplegado.
- `GET /api/clips/export` — biblioteca en CSV.
- `GET /api/clips/facets` — conteos por estado y duración.
- `GET /api/clips/search` — búsqueda rápida de clips.
- `POST /api/clips/bulk` — publicar, ocultar, programar o borrar en lote.
- `POST /api/jobs/requeue` — reencola trabajos colgados (nunca `record`).
- `POST /api/jobs/clear` — borra trabajos en error.
- `/api/health` ahora incluye versión, commit, entorno y Node.

### Worker
- `maintenance.py`: limpieza conservadora de `work/` y `logs/` (informe por defecto, `--apply` para borrar).
- Pruebas de la limpieza en `test_maintenance.py`.

### Calidad
- `lib/api.ts` con errores uniformes y tiempo límite.
- `lib/validate.ts` para sanear entradas de las rutas API.
- `lib/sort.ts`, `lib/clipFilters.ts` con búsqueda sin acentos y filtros compartidos.
- Tema claro, utilidades `kbd`/`sk`, respeto a `prefers-reduced-motion`.

## Antes
- HyperFrames por formato (gancho + cierre), complementos open source con fallback,
  cliente Supabase HTTP/1.1 con reintento de latido, login de producción con `APP_PASSWORD`.

## Diciembre 2026 - laboratorio y acciones en lote

### Laboratorio viral (/laboratorio)
- Constructor de captions con frase, tema, Monchy/Cadena y hashtags extra; limpia #fyp/#viral/#shorts.
- 8 ideas de gancho por formato (misterio, historia, ciencia, dinero, 3D, cine).
- Score estimado antes de publicar (duracion + gancho, claridad, emocion, cierre) con consejos.
- Plan de 7 dias por formatos, con hora y descarga en CSV.
- Checklist de publicacion que se guarda en el navegador.
- Atajo G + L y entrada en el buscador global.

### Biblioteca
- Acciones en lote conectadas a /api/clips/bulk: publicar, ocultar, quitar programacion, programar y eliminar.
- Las sugerencias de hashtags ya no usan #fyp/#viral/#shorts.

### Interfaz
- Aviso flotante cuando se cae la conexion y confirmacion al volver.
- Las casillas y sliders ya no heredan el estilo de los campos de texto.
## Diciembre 2026 - comparar y miniaturas

### Comparar clips (/comparar)
- Hasta 4 clips lado a lado con portada, score, duracion, estado, formatos, hashtags y motivo.
- Resalta el mejor score y muestra la duracion media del grupo.
- Copiar la comparacion como texto y saltar al video o a la descarga.

### Miniaturas 9:16 (/miniaturas)
- Generador de miniaturas 1080x1920 dibujado en el navegador (Canvas), sin IA de pago.
- Paletas por formato (misterio, historia, ciencia, dinero, 3D, cine) y look papel para historia.
- Titulo con ajuste automatico, subtitulo, emoji, etiqueta, usuario y hashtags.
- Descarga en PNG y caption sugerido con los hashtags de la casa.
- Atajos G + M y G + K; enlaces desde biblioteca y centro de mando.
## Diciembre 2026 - calendario y favoritos

### Calendario (/calendario)
- Vista semanal de los clips programados, con navegacion anterior/siguiente y boton Hoy.
- Cada dia muestra hora, titulo, duracion y score; colores por estado.
- Resumen de la semana, proximo clip y enlace a Programar.
- Atajo G + D.

### Biblioteca
- Filtro "Solo favoritos" conectado a los favoritos del navegador.
- El boton Comparar manda los clips seleccionados a /comparar.

### Comparar
- Exportacion de la comparacion a CSV.
## Diciembre 2026 - ayuda completa y enlaces

- /ayuda reescrita: flujo recomendado en 7 pasos, 10 preguntas frecuentes y reglas de la casa.
- Comparar: boton para copiar un enlace con los clips ya elegidos.
## Diciembre 2026 - trabajos del worker y limpieza

### Nuevo: /trabajos
- Consola de trabajos: en cola, corriendo, con error y hechos, con auto-refresco cada 10 s.
- Muestra tipo, fuente, intentos, hora y el error exacto de cada trabajo.
- Reintentar uno o todos los errores (resetea intentos); borrar solo los que fallaron.
- Los directos (record) nunca se reintentan, para no grabar dos veces.
- Acceso desde Centro de mando y atajo G + T.

### Arreglos
- /api/jobs/requeue usaba una columna inexistente ("error"); ahora usa "last_error". El boton Reencolar colgados del panel vuelve a funcionar.
- Reencolar colgados ahora espera 3 horas (antes 30 min): un video largo en pleno proceso ya no se confunde con un trabajo muerto.
- /api/activity leia columnas inexistentes en jobs y se perdian los eventos de trabajos; corregido.
- La barra lateral ahora sale de lib/nav.ts, la misma lista del buscador: ninguna pagina nueva queda sin acceso.
- Eliminado components/Nav.tsx (codigo muerto del duplicado viejo dentro de worker/).
- tsconfig raiz ya no revisa worker/ (su app legacy tiene su propio tsconfig).

### Extra
- Boton de favorito en cada tarjeta de clip, conectado al filtro "Solo favoritos".
- Buscador global (Ctrl+K) incluye comunidad y almacenamiento.