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
