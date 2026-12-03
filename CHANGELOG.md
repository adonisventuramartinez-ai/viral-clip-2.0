# Novedades de ClipForge 2.0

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
