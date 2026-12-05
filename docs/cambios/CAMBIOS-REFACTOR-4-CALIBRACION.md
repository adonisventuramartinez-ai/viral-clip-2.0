# Refactor · Parte 4 — Calibración del score y A/B de ganchos

## Qué hace
**Calibración (`worker/calibrate.py`, pantalla `/calibracion`)**
Compara el `viral_score` que dio la IA con el rendimiento real de cada clip publicado (vistas + 3·likes + 8·comentarios + 10·compartidos,
normalizado contra la mediana de SU red, solo con 2+ días de antigüedad y 50+ vistas). Ajusta una regresión ridge sobre rasgos
conocidos al crear el clip (score, duración, largo del título, narrado) y **solo acepta el modelo si**:
1. hay 25+ clips con datos,
2. en validación cruzada predice mejor que el score actual (+0.05 de correlación y ≥ 0.15),
3. pasa una prueba de permutación (el azar lo iguala en menos del 2 % de los barajados).

Si no, el informe lo dice y el score no se toca. Aunque haya modelo, **no se usa hasta que tú lo enciendas** en `/calibracion`.
Encendido, el score final es mitad IA y mitad lo aprendido; el original queda en `score_ai`.

Medido con datos simulados: con ruido puro acepta un modelo falso ~1 % de las veces; con una señal real que el score no ve, la detecta ~92 % de las veces con solo 40 clips.

**A/B de ganchos (`worker/hook_ab.py`)**
Pides un experimento sobre un clip. El worker genera 5 ganchos con IA, descarta genéricos/repetidos, elige uno por muestreo de Thompson
según qué ángulos (pregunta, número, contradicción, promesa, curiosidad) han ganado antes, y crea una **copia** del clip con ese gancho.
Tú publicas las dos versiones. Con 2 días de números y 200+ vistas en cada lado, se declara ganador solo si la ventaja es de 20 %+ **y**
rinde mejor por vista; si no, es empate y no cuenta para aprender.

## Qué tienes que hacer
1. Si aún no aplicaste la Parte 3: ejecuta `0026_seguridad.sql` (ver CAMBIOS de la Parte 3 y SECURITY.md).
2. Ejecuta `supabase/migrations/0027_calibracion_ab.sql` en Supabase.
3. Despliega la web y reconstruye el worker.
4. Espera a tener publicaciones con números (el informe se recalcula solo cada 6 h).

## Archivos
- Worker: `calibrate.py`, `hook_ab.py`, cambios en `db.py`, `analyze.py` (gancho `_calibrate`), `rerender.py` (rama `variant`), `insights.py` (tick).
- Web: `app/calibracion/page.tsx`, `app/api/calibracion/route.ts`, `lib/calibracion.ts`, entrada en `lib/nav.ts`.
- Pruebas: `worker/test_calibracion.py` (29), `worker/test_gancho_ab.py` (30), `tests/unit/calibracion.test.ts` (13).

## Límites conocidos
- Con una publicación por lado, la suerte pesa: por eso hay mínimos de vistas y de ventaja.
- El A/B crea el clip B y mide, pero **no publica** por ti: programa ambos desde la cola/calendario.
- El modelo usa solo rasgos que se guardan en `clips`; no ve el contenido del clip.
