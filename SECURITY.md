# Seguridad

## Reglas del proyecto
- Nunca imprimir llaves, tokens, contraseñas ni secretos en consola, logs o respuestas HTTP.
- Los secretos viven en Vercel (web) y en `worker/.env` (worker). Ambos están fuera de Git.
- `.env*` está ignorado salvo `.env.example` y `vercel-env.example.txt` (sin valores reales).
- Las rutas `/api/*` usan la llave secreta de Supabase: **no** deben quedar públicas.
  El `middleware.ts` protege todo salvo login, cron (con `CRON_SECRET`) y el login de Facebook (con `ADMIN_PASSWORD`).

## Si se filtra una llave
1. Rotarla en el proveedor (Supabase, Groq, Agnes, Cloudflare R2, Facebook).
2. Actualizarla en Vercel y en `worker/.env`.
3. Redeploy de la web y reiniciar el worker.
4. Revisar `worker/logs/worker.log` y los deployments por accesos raros.

## Diagnóstico sin secretos
- `/api/doctor` y `/api/health` solo dicen si una variable existe, nunca su valor.
- Reportes de error: usar `PARA-CLAUDE.md` y `CHANGELOG.md`, sin adjuntar `.env`.

## Dependencias
- `npm audit` y revisar actualizaciones de Next.js periódicamente.
- El worker corre en una VM aislada; no expone puertos al público.

## Sesiones y acceso (Parte 3)
- Cuenta (usuario + contraseña): cookie `cf_session`, firmada con HMAC y con vencimiento (30 días).
- Solo clave de acceso: cookie `cf_key`, firmada con otra clave y con vencimiento. La vieja `cf_auth` (hash fijo de la contraseña, sin vencimiento) **ya no se acepta** salvo `ALLOW_LEGACY_AUTH_COOKIE=1`. Tras actualizar, quien entraba solo con clave debe iniciar sesión una vez más.
- Para cerrar todas las sesiones a la vez: cambia `SESSION_SECRET` (o `APP_PASSWORD`) y redeploy. No hay cierre por cuenta individual (limitación conocida).
- Rate limit: dos capas. En memoria (5 fallos / 15 min por IP) y compartida en Postgres (`rl_hit`, migración 0021) con tope de intentos totales por IP en login (30) y registro (10) cada 15 min. Si la base no responde, la capa compartida deja pasar y queda la de memoria.

## Worker → web (piloto automático)
- Cada petición lleva `X-Autopiloto-Ts` (segundos) y `X-Autopiloto` = HMAC-SHA256(`ts.cuerpo`). Solo vale ±5 min.
- Mientras `AUTOPILOT_ALLOW_LEGACY` no sea `0`, la web aún acepta la firma antigua sin marca de tiempo. Actualiza web y worker y luego pon `AUTOPILOT_ALLOW_LEGACY=0`.
- Recomendado: usar un `AUTOPILOT_SECRET` propio y no reutilizar `R2_SECRET_ACCESS_KEY`.

## Base de datos
- Todas las tablas tienen RLS (la migración `0026_seguridad.sql` cubre la última, `rate_limit`). Las políticas son por dueño (`auth.uid()`); la web y el worker usan la service role, que las salta, así que **nunca** expongas esa llave al navegador.
- El navegador solo usa la anon key para subir archivos con URL firmada.

## Cabeceras HTTP
`next.config.mjs` añade nosniff, X-Frame-Options, HSTS, Referrer-Policy, Permissions-Policy y una CSP mínima (`frame-ancestors`, `object-src 'none'`, `base-uri`, `form-action`). No hay `script-src` estricto porque Next usa scripts en línea; endurecerlo requiere nonces.
