"""A/B de ganchos: el clip original (A, campeón) compite contra un retador (B) con OTRO gancho, y el sistema aprende qué ángulos ganan.

  angle_of(text)                 -> 'pregunta' | 'numero' | 'contradiccion' | 'promesa' | 'curiosidad'
  clean_ideas(raw, avoid)        -> variantes válidas (3-7 palabras, sin frases vacías, sin repetir)
  angle_stats(experiments)       -> {ángulo: {wins, losses}} con los experimentos cerrados
  pick(ideas, stats, rng)        -> la idea cuyo ángulo parece mejor (muestreo de Thompson: explora sin perder el rumbo)
  decide(a, b)                   -> ('A'|'B'|'empate', mejora)  solo declara ganador con datos y ventaja claros
  tick(db)                       -> una vuelta: crea retadores de los pedidos 'pendiente' y cierra los que ya tienen datos

Honestidad estadística: con una publicación por lado y pocas vistas, la suerte pesa mucho. Por eso `decide` exige
MIN_VIEWS en los dos lados y una ventaja de MIN_LIFT; si no, el resultado es "empate" y NO cuenta para aprender.
Lógica pura (sin red), con pruebas en test_gancho_ab.py.
"""
import random
import re
import time

import calibrate
import config
import hook as hooks

ANGLES = ("pregunta", "numero", "contradiccion", "promesa", "curiosidad")
MIN_VIEWS = 200          # vistas mínimas en CADA lado para poder declarar ganador
MIN_LIFT = 0.20          # el ganador debe superar al otro por 20 % o más
MIN_AGE_H = 48
MAX_WORDS, MIN_WORDS, MAX_CHARS = 7, 3, 40

_CONTRA = ("pero", "sin embargo", "nunca", "mentira", "falso", "no es lo que", "al contrario", "en realidad", "todos se equivocan")
_PROMESA = ("como", "cómo", "asi", "así", "secreto", "truco", "razon", "razón", "por que", "por qué", "lo que nadie", "lo que no te")

_last = 0.0


# ----------------------------------------------------------------------------- lógica pura
def angle_of(text):
    t = str(text or "").strip().lower()
    if "?" in t or t.startswith(("¿", "por qué", "por que", "qué", "que pasaria", "cuándo", "quién", "quien")):
        return "pregunta"
    if re.search(r"\d", t):
        return "numero"
    if any(k in t for k in _CONTRA):
        return "contradiccion"
    if any(k in t for k in _PROMESA):
        return "promesa"
    return "curiosidad"


def clean_ideas(raw, avoid=()):
    """Deja solo variantes usables. `raw` = lista de textos o de {text, angle}. `avoid` = ganchos que ya existen (no repetir)."""
    seen = {hooks.norm(a) for a in avoid if a}
    out = []
    for it in raw or []:
        text = str(it.get("text") if isinstance(it, dict) else it or "").strip().strip('"“”')
        n = len(text.split())
        key = hooks.norm(text)
        if not text or not MIN_WORDS <= n <= MAX_WORDS or len(text) > MAX_CHARS:
            continue
        if key in seen or key in hooks.GENERIC:
            continue
        seen.add(key)
        out.append({"text": text, "angle": angle_of(text)})
    return out


def angle_stats(experiments):
    """Solo cuentan los experimentos cerrados con ganador claro (A o B). Gana el RETADOR (B) o el campeón (A)."""
    st = {a: {"wins": 0, "losses": 0} for a in ANGLES}
    for e in experiments or []:
        ang = e.get("angulo_b")
        if ang not in st or e.get("estado") != "cerrado":
            continue
        if e.get("ganador") == "B":
            st[ang]["wins"] += 1
        elif e.get("ganador") == "A":
            st[ang]["losses"] += 1
    return st


def pick(ideas, stats, rng=None):
    """Elige una idea por muestreo de Thompson: cada ángulo tiene Beta(1+gana, 1+pierde). Sin datos todos valen igual."""
    rng = rng or random.Random()
    best, best_draw = None, -1.0
    for it in ideas:
        s = stats.get(it["angle"], {"wins": 0, "losses": 0})
        draw = rng.betavariate(1 + s["wins"], 1 + s["losses"])
        if draw > best_draw:
            best, best_draw = it, draw
    return best


def decide(a, b, min_views=MIN_VIEWS, min_lift=MIN_LIFT):
    """a y b = {views, likes, comments, shares} de cada lado (sumando sus publicaciones maduras). Devuelve (ganador, mejora)."""
    if not a or not b:
        return None, None                      # falta un lado: seguir esperando
    if int(a.get("views") or 0) < min_views or int(b.get("views") or 0) < min_views:
        return None, None                      # pocas vistas: seguir esperando
    ea, eb = max(1, calibrate._eng(a)), max(1, calibrate._eng(b))
    # Se compara el rendimiento POR VISTA para que un clip con más alcance no gane solo por eso.
    ra, rb = ea / max(1, int(a["views"])), eb / max(1, int(b["views"]))
    # y también el alcance total: si los dos puntos de vista coinciden, es un ganador firme.
    if eb >= ea * (1 + min_lift) and rb >= ra:
        return "B", round(eb / ea - 1, 3)
    if ea >= eb * (1 + min_lift) and ra >= rb:
        return "A", round(ea / eb - 1, 3)
    return "empate", round(abs(eb - ea) / max(ea, eb), 3)


def _sum(stats, clip_id, now, min_age_h=MIN_AGE_H):
    tot = {"views": 0, "likes": 0, "comments": 0, "shares": 0}
    n = 0
    for s in stats:
        if str(s.get("clip_id")) != str(clip_id) or s.get("error"):
            continue
        d = calibrate._dt(s.get("published_at"))
        if not d or (now - d).total_seconds() < min_age_h * 3600:
            continue
        n += 1
        for k in tot:
            tot[k] += int(s.get(k) or 0)
    return tot if n else None


PROMPT = """Eres editor de clips virales. Dame {n} ganchos DISTINTOS para este clip: el texto corto que sale arriba al empezar.
Reglas: de 3 a 7 palabras (máx. 40 caracteres), deja una duda abierta o promete algo concreto, sin spoilear el final, sin frases vacías
como MIRA ESTO o INCREÍBLE. Cada uno con un ángulo distinto: pregunta, numero, contradiccion, promesa o curiosidad.
Título del clip: {title}
Transcripción:
{text}
Responde SOLO con JSON: {{"hooks":[{{"text":"...","angle":"pregunta|numero|contradiccion|promesa|curiosidad"}}]}}"""


def generate(title, text, n=5, avoid=(), ask=None):
    """Pide ideas a la IA y las limpia. Si la IA falla, devuelve [] (el experimento queda en error, no se inventa nada)."""
    if ask is None:
        import llm
        ask = llm.ask
    import json

    def check(txt):
        m = re.search(r"\{.*\}", txt or "", re.S)
        data = json.loads(m.group(0)) if m else None
        if not isinstance(data, dict) or not isinstance(data.get("hooks"), list):
            raise ValueError("sin hooks")
        return data

    data = ask(PROMPT.format(n=n, title=str(title or "")[:120], text=str(text or "")[:2500]), check=check)
    if isinstance(data, str):
        data = check(data)
    return clean_ideas(data.get("hooks"), avoid)


# ----------------------------------------------------------------------------- una vuelta
def start_pending(db, rng=None, ask=None):
    """Convierte los pedidos 'pendiente' en un retador: genera ganchos, elige ángulo y encola el re-render como clip nuevo."""
    done = 0
    stats = angle_stats(db.hook_experiments("cerrado", 500))
    for e in db.hook_experiments("pendiente", 5):
        clip = db.get_clip(e["clip_a"])
        if not clip:
            db.update_experiment(e["id"], estado="error", error="El clip ya no existe")
            continue
        if not clip.get("captions") or clip.get("end_sec") is None:
            db.update_experiment(e["id"], estado="error", error="El clip no tiene transcripción guardada")
            continue
        try:
            ideas = generate(clip.get("title"), db.clip_words_text(clip), ask=ask)
            if not ideas:
                db.update_experiment(e["id"], estado="error", error="La IA no dio ganchos utilizables")
                continue
            chosen = pick(ideas, stats, rng)
            db.update_experiment(e["id"], estado="abierto", hook_b=chosen["text"], angulo_b=chosen["angle"], ideas=ideas)
            db.enqueue_hook_variant(clip, chosen["text"], e["id"])
            done += 1
        except Exception as ex:  # noqa: BLE001  (un pedido roto no debe frenar al resto)
            db.update_experiment(e["id"], estado="error", error=f"{type(ex).__name__}: {str(ex)[:160]}")
    return done


def settle(db, now=None):
    """Cierra los experimentos abiertos cuyos dos clips ya tienen números suficientes."""
    from datetime import datetime, timezone
    now = now or datetime.now(timezone.utc)
    closed = 0
    open_ = [e for e in db.hook_experiments("abierto", 200) if e.get("clip_b")]
    if not open_:
        return 0
    stats = db.stats_for_calibration(90)
    for e in open_:
        winner, lift = decide(_sum(stats, e["clip_a"], now), _sum(stats, e["clip_b"], now))
        if winner:
            db.update_experiment(e["id"], estado="cerrado", ganador=winner, mejora=lift,
                                 cerrado_en=now.isoformat())
            closed += 1
    return closed


def tick(db=None):
    """Llamar desde el hilo de publicación; cada 10 min como mucho."""
    global _last
    if not config.STATS or time.time() - _last < 600:
        return 0
    _last = time.time()
    if db is None:
        import db as db
    return start_pending(db) + settle(db)
