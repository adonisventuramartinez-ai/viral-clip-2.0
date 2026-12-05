# Refactor · Parte 5 — Bandeja de aprobación y modo fábrica

## Qué hace
**Bandeja rápida (`/bandeja`)**
Muestra los clips que esperan decisión (estado `review`/`pending`), ordenados de más a menos prometedor (sin riesgos y con más puntaje primero; sin puntaje al final).
Cada clip se ve con su video, puntaje, duración, gancho, redes donde cabe y **por qué está en la bandeja**. Teclas: `A` aprueba, `R` rechaza, `J`/`K` o flechas cambian de clip.
Aprobar solo cambia `viral_status`: no programa ni publica (eso sigue siendo de la cola o del piloto automático). Si otro proceso ya decidió ese clip, no se pisa.

**Modo fábrica (`worker/fabrica.py`, panel en `/bandeja`)**
Reglas que aprueban solas los clips buenos y dejan el resto en la bandeja con el motivo escrito:
- puntaje mínimo (80 por defecto), riesgos tolerados (0), duración mínima y máxima (15–90 s), palabras prohibidas en título o gancho, y en cuántas redes debe caber.
- **Presets por plataforma** (límites de duración, conservadores y ajustables en las reglas): Facebook 3–90 s, Instagram 3–90 s, YouTube Shorts 3–60 s. Son valores prudentes, no garantías de la red: las plataformas cambian sus topes.
- **Apagado por defecto.** Encendido, solo aprueba. Rechaza únicamente si activas «rechazar solos los de puntaje bajo».
- Nunca toca un clip que ya aprobaste o rechazaste tú, ni uno sin puntaje o con riesgos (esos van a la bandeja).
- Tope de aprobaciones por vuelta (10) y una vuelta cada 5 min. Si cambias las reglas, los clips que sigan en revisión se vuelven a evaluar.

**Plantillas de marca**: ya existían (Ajustes > Marca y `brand.py`) y no se tocaron. El modo fábrica no cambia la marca de un clip ya renderizado.

## Qué tienes que hacer
1. Ejecuta `supabase/migrations/0028_fabrica.sql` en Supabase.
2. Despliega la web y reconstruye el worker.
3. Entra a `/bandeja`, revisa las reglas y, si quieres, enciende el modo fábrica.

## Archivos
- Migración: `0028_fabrica.sql` (tabla `fabrica`, columna `clips.fabrica`).
- Worker: `fabrica.py`, enganche en `insights.py` (`tick`, antes del filtro `STATS`, así no depende de ese ajuste).
- Web: `app/bandeja/page.tsx`, `app/api/bandeja/route.ts`, `lib/bandeja.ts`, entrada en `lib/nav.ts`.
- Pruebas: `worker/test_fabrica.py` (49), `tests/unit/bandeja.test.ts` (16).

## Límites conocidos
- Las reglas deciden con el puntaje de la IA (o el calibrado si lo encendiste en `/calibracion`); no ven el contenido del video.
- No hay presets de formato/encuadre por red (el 1:1 y el 16:9 siguen siendo el trabajo `format` de la Parte anterior), ni plantilla de marca distinta por red.
- El motor está probado con una base simulada, no contra un Supabase real.
