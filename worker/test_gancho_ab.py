"""Parte 4: A/B de ganchos (hook_ab.py). Ejecuta: python test_gancho_ab.py"""
import random
from datetime import datetime, timedelta, timezone

import hook_ab as ab

ok = 0


def check(name, cond):
    global ok
    assert cond, name
    ok += 1


NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)

# --- ángulos
check("pregunta", ab.angle_of("¿Quién le mintió?") == "pregunta")
check("numero", ab.angle_of("Perdió 3 millones en un día") == "numero")
check("contradiccion", ab.angle_of("Todos se equivocan con esto") == "contradiccion")
check("promesa", ab.angle_of("El secreto que nadie cuenta") == "promesa")
check("curiosidad por defecto", ab.angle_of("Le dijo la verdad en su cara") == "curiosidad")

# --- limpieza de ideas
raw = [{"text": "Le dijo la verdad en su cara", "angle": "x"},
       "MIRA ESTO",                                  # genérico
       "Sí",                                         # muy corto
       "Esta es una frase demasiado larga para salir arriba del clip",
       "¿Quién le mintió a todos?",
       "¿quién le mintió a todos?",                  # repetido
       "El plan que lo cambió todo"]
out = ab.clean_ideas(raw, avoid=["El plan que lo cambió todo"])
textos = [o["text"] for o in out]
check("quita genéricos, cortos y largos", textos == ["Le dijo la verdad en su cara", "¿Quién le mintió a todos?"])
check("quita repetidos y ya usados", len(out) == 2)
check("pone el ángulo real, no el que dice la IA", out[0]["angle"] == "curiosidad" and out[1]["angle"] == "pregunta")
check("entrada basura no revienta", ab.clean_ideas(None) == [] and ab.clean_ideas([None, 5, {}]) == [])

# --- estadísticas de ángulos
exps = [{"estado": "cerrado", "angulo_b": "pregunta", "ganador": "B"},
        {"estado": "cerrado", "angulo_b": "pregunta", "ganador": "B"},
        {"estado": "cerrado", "angulo_b": "numero", "ganador": "A"},
        {"estado": "cerrado", "angulo_b": "numero", "ganador": "empate"},     # no cuenta
        {"estado": "abierto", "angulo_b": "promesa", "ganador": "B"},         # abierto: no cuenta
        {"estado": "cerrado", "angulo_b": "inventado", "ganador": "B"}]
st = ab.angle_stats(exps)
check("cuenta victorias y derrotas", st["pregunta"] == {"wins": 2, "losses": 0} and st["numero"] == {"wins": 0, "losses": 1})
check("empates y abiertos no cuentan", st["promesa"] == {"wins": 0, "losses": 0})

# --- Thompson: con evidencia fuerte elige casi siempre el ángulo ganador, pero sigue explorando
ideas = [{"text": "a", "angle": "pregunta"}, {"text": "b", "angle": "numero"}]
fuerte = {"pregunta": {"wins": 20, "losses": 2}, "numero": {"wins": 2, "losses": 20}}
rng = random.Random(5)
n_p = sum(ab.pick(ideas, {**ab.angle_stats([]), **fuerte}, rng)["angle"] == "pregunta" for _ in range(500))
check("con evidencia elige el que gana", n_p > 450)
rng = random.Random(5)
n_p0 = sum(ab.pick(ideas, ab.angle_stats([]), rng)["angle"] == "pregunta" for _ in range(1000))
check("sin datos reparte parejo (explora)", 400 < n_p0 < 600)
debil = {"pregunta": {"wins": 1, "losses": 0}, "numero": {"wins": 0, "losses": 0}}
rng = random.Random(5)
n_d = sum(ab.pick(ideas, {**ab.angle_stats([]), **debil}, rng)["angle"] == "numero" for _ in range(1000))
check("con 1 sola victoria aún explora el otro", n_d > 200)

# --- decisión del ganador
a = {"views": 1000, "likes": 50, "comments": 5, "shares": 2}
b = {"views": 1000, "likes": 90, "comments": 20, "shares": 10}
w, lift = ab.decide(a, b)
check("B gana con ventaja clara", w == "B" and lift >= ab.MIN_LIFT)
check("A gana si es mejor", ab.decide(b, a)[0] == "A")
check("casi igual -> empate", ab.decide(a, {"views": 1010, "likes": 52, "comments": 5, "shares": 2})[0] == "empate")
check("pocas vistas -> sigue esperando", ab.decide({"views": 50, "likes": 9}, {"views": 5000, "likes": 900}) == (None, None))
check("falta un lado -> sigue esperando", ab.decide(a, None) == (None, None))
# más alcance pero peor por vista no gana
c = {"views": 100000, "likes": 100, "comments": 0, "shares": 0}   # muchas vistas, nadie reacciona
d = {"views": 1000, "likes": 400, "comments": 50, "shares": 50}
check("más alcance pero peor por vista -> empate, no ganador", ab.decide(c, d)[0] == "empate" and ab.decide(d, c)[0] == "empate")

# --- suma por clip: solo posts maduros y sin error
stats = [{"clip_id": "x", "published_at": (NOW - timedelta(days=3)).isoformat(), "views": 100, "likes": 1, "comments": 0, "shares": 0},
         {"clip_id": "x", "published_at": (NOW - timedelta(days=4)).isoformat(), "views": 200, "likes": 2, "comments": 0, "shares": 0},
         {"clip_id": "x", "published_at": (NOW - timedelta(hours=3)).isoformat(), "views": 999, "likes": 0, "comments": 0, "shares": 0},   # muy nuevo
         {"clip_id": "x", "published_at": (NOW - timedelta(days=3)).isoformat(), "views": 999, "error": "no", "likes": 0, "comments": 0, "shares": 0},
         {"clip_id": "y", "published_at": (NOW - timedelta(days=3)).isoformat(), "views": 7, "likes": 0, "comments": 0, "shares": 0}]
s = ab._sum(stats, "x", NOW)
check("suma solo maduros y sin error", s["views"] == 300 and s["likes"] == 3)
check("clip sin posts maduros -> None", ab._sum(stats, "zzz", NOW) is None)


# --- generate con una IA falsa
def ask_ok(prompt, check=None):
    assert "Transcripción" in prompt
    return check('{"hooks":[{"text":"¿Quién le mintió a todos?"},{"text":"MIRA ESTO"},{"text":"Perdió 3 millones en un día"}]}')


ideas = ab.generate("Título", "texto del clip", ask=ask_ok)
check("generate limpia lo que da la IA", [i["angle"] for i in ideas] == ["pregunta", "numero"])


def ask_bad(prompt, check=None):
    return check("esto no es json")


try:
    ab.generate("t", "x", ask=ask_bad)
    check("generate con respuesta rota falla en voz alta", False)
except ValueError:
    check("generate con respuesta rota falla en voz alta", True)


# --- una vuelta completa con base falsa
class FakeDB:
    def __init__(self):
        self.clips = {"c1": {"id": "c1", "source_id": "s1", "start_sec": 10, "end_sec": 40, "title": "T",
                             "captions": [{"w": "hola"}, {"w": "mundo"}]},
                      "c2": {"id": "c2", "source_id": "s1", "start_sec": 0, "end_sec": 5, "title": "Sin texto", "captions": []}}
        self.exps = {"e1": {"id": "e1", "clip_a": "c1", "estado": "pendiente"},
                     "e2": {"id": "e2", "clip_a": "c2", "estado": "pendiente"},
                     "e3": {"id": "e3", "clip_a": "gone", "estado": "pendiente"},
                     "e4": {"id": "e4", "clip_a": "c1", "clip_b": "c9", "estado": "abierto"}}
        self.jobs = []
        self.stats = []

    def hook_experiments(self, estado="abierto", limit=200):
        return [dict(e) for e in self.exps.values() if e["estado"] == estado]

    def get_clip(self, cid):
        return self.clips.get(cid)

    def clip_words_text(self, clip):
        return " ".join(w["w"] for w in clip["captions"])

    def update_experiment(self, eid, **f):
        self.exps[eid].update(f)

    def enqueue_hook_variant(self, clip, hook, eid):
        self.jobs.append((clip["id"], hook, eid))

    def stats_for_calibration(self, days):
        return self.stats


db = FakeDB()
n = ab.start_pending(db, rng=random.Random(1), ask=ask_ok)
check("crea 1 retador", n == 1 and len(db.jobs) == 1 and db.jobs[0][0] == "c1" and db.jobs[0][2] == "e1")
check("experimento queda abierto con gancho y ángulo", db.exps["e1"]["estado"] == "abierto" and db.exps["e1"]["hook_b"] and db.exps["e1"]["angulo_b"] in ab.ANGLES)
check("clip sin texto -> error claro", db.exps["e2"]["estado"] == "error" and "transcripción" in db.exps["e2"]["error"])
check("clip borrado -> error claro", db.exps["e3"]["estado"] == "error")

db.stats = [{"clip_id": "c1", "published_at": (NOW - timedelta(days=3)).isoformat(), "views": 1000, "likes": 50, "comments": 5, "shares": 2},
            {"clip_id": "c9", "published_at": (NOW - timedelta(days=3)).isoformat(), "views": 1000, "likes": 90, "comments": 20, "shares": 10}]
check("settle cierra con datos suficientes", ab.settle(db, NOW) == 1 and db.exps["e4"]["estado"] == "cerrado" and db.exps["e4"]["ganador"] == "B")
check("settle no cierra sin datos", ab.settle(db, NOW) == 0)

print(f"gancho_ab: {ok} comprobaciones OK")
