"""Parte 4: calibración del score (calibrate.py). Ejecuta: python test_calibracion.py"""
import random
from datetime import datetime, timedelta, timezone

import calibrate

ok = 0


def check(name, cond):
    global ok
    assert cond, name
    ok += 1


NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)


def make(n, signal, seed=1):
    """n clips con 2 posts maduros. signal=True: el rendimiento real depende de la duración (algo que el score NO ve)."""
    rng = random.Random(seed)
    clips, stats = [], []
    for i in range(n):
        dur = rng.uniform(15, 60)
        sc = rng.randint(55, 95)           # el score de la IA: ruido respecto al resultado real
        clips.append({"id": f"c{i}", "viral_score": sc, "start_sec": 0, "end_sec": dur, "title": "t" * rng.randint(20, 60), "narrated": False})
        base = 1000 * (3.0 if (signal and dur < 30) else 1.0) if signal else 1000 * rng.uniform(0.3, 3.0)
        for net in ("facebook", "youtube"):
            v = int(base * rng.uniform(0.8, 1.25))
            stats.append({"network": net, "clip_id": f"c{i}", "published_at": (NOW - timedelta(days=5)).isoformat(),
                          "views": v, "likes": v // 20, "comments": v // 100, "shares": v // 200})
    return clips, stats


# --- utilidades estadísticas
check("spearman identico", calibrate.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0)
check("spearman inverso", calibrate.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == -1.0)
check("spearman con empates no revienta", abs(calibrate.spearman([1, 1, 2, 3], [1, 2, 2, 3])) <= 1.0)
check("spearman con pocos datos = 0", calibrate.spearman([1, 2], [1, 2]) == 0.0)
check("solve", all(abs(a - b) < 1e-9 for a, b in zip(calibrate._solve([[2, 0], [0, 4]], [2, 8]), [1, 2])))
check("solve singular -> None", calibrate._solve([[1, 1], [1, 1]], [1, 2]) is None)

# --- dataset: solo cuenta lo maduro, con vistas y sin error
clips, stats = make(30, True)
rows = calibrate.build_dataset(clips, stats, NOW)
check("dataset 1 fila por clip", len(rows) == 30)
joven = [{**s, "published_at": (NOW - timedelta(hours=5)).isoformat()} for s in stats]
check("posts de menos de 48 h no cuentan", calibrate.build_dataset(clips, joven, NOW) == [])
pocas = [{**s, "views": 10} for s in stats]
check("posts con pocas vistas no cuentan", calibrate.build_dataset(clips, pocas, NOW) == [])
con_error = [{**s, "error": "x"} for s in stats]
check("posts con error no cuentan", calibrate.build_dataset(clips, con_error, NOW) == [])
sin_clip = [{**s, "clip_id": None} for s in stats]
check("posts sin clip no cuentan", calibrate.build_dataset(clips, sin_clip, NOW) == [])

# --- facebook y youtube con escalas muy distintas se comparan contra SU mediana
fy = []
for i in range(6):
    fy.append({"network": "facebook", "clip_id": f"a{i}", "published_at": (NOW - timedelta(days=4)).isoformat(), "views": 100000 + i, "likes": 0, "comments": 0, "shares": 0})
    fy.append({"network": "youtube", "clip_id": f"b{i}", "published_at": (NOW - timedelta(days=4)).isoformat(), "views": 100 + i, "likes": 0, "comments": 0, "shares": 0})
meds = calibrate.medians(fy, NOW)
pf = calibrate.performance(fy[0], meds)
py = calibrate.performance(fy[1], meds)
check("normaliza por red", abs(pf) < 0.1 and abs(py) < 0.1)

# --- pocos clips: NO calibra
rep = calibrate.evaluate(rows[:10])
check("pocos clips no se aceptan", rep["accepted"] is False and rep["model"] is None and "Hacen falta" in rep["reason"])

# --- RUIDO: el rendimiento no depende de nada -> NO debe inventar pesos
clips_n, stats_n = make(120, False, seed=3)
rep_n = calibrate.evaluate(calibrate.build_dataset(clips_n, stats_n, NOW))
check("ruido: no acepta modelo", rep_n["accepted"] is False and rep_n["model"] is None)
check("ruido: da el motivo", bool(rep_n["reason"]))
# una semilla sola puede salir bien por suerte: se repite con 60 conjuntos distintos de ruido y se mide la tasa de falsos positivos
falsos = 0
for sd in range(60):
    cn, sn = make(40, False, seed=1000 + sd)
    falsos += calibrate.evaluate(calibrate.build_dataset(cn, sn, NOW), seed=sd)["accepted"]
check(f"ruido: falsos positivos {falsos}/60 (máx. 3)", falsos <= 3)

# --- SEÑAL real que el score no ve (duración): sí debe detectarla y mejorar
rep_s = calibrate.evaluate(rows)
check("señal: acepta", rep_s["accepted"] is True)
check("señal: mejora al score actual", rep_s["cv_rho"] >= rep_s["baseline_rho"] + calibrate.MIN_GAIN)
check("señal: la duración pesa más que el score", abs(rep_s["model"]["w"][1]) > abs(rep_s["model"]["w"][0]))
check("señal: duración corta rinde mejor (peso negativo)", rep_s["model"]["w"][1] < 0)

# --- bandas
bands = rep_s["bands"]
check("5 bandas", len(bands) == 5 and sum(b["clips"] for b in bands) == 30)

# --- aplicar el modelo
model = rep_s["model"]
corto = [80, 20, 40, 0]
largo = [80, 58, 40, 0]
check("predict: clip corto > clip largo", calibrate.predict(model, corto) > calibrate.predict(model, largo))
check("predict en 0-100", all(0 <= calibrate.predict(model, [s, d, 40, 0]) <= 100 for s in (0, 50, 100) for d in (5, 30, 120)))
check("predict sin modelo = score", calibrate.predict(None, [77, 30, 40, 0]) == 77)
check("strength 0 = score IA", calibrate.predict(model, corto, strength=0) == 80)
ms = [{"start": 0, "end": 20, "title": "a" * 40, "score": 80}, {"start": 0, "end": 58, "title": "a" * 40, "score": 80}]
calibrate.adjust_moments(ms, model)
check("adjust guarda score_ai", ms[0]["score_ai"] == 80 and ms[1]["score_ai"] == 80)
check("adjust cambia el orden", ms[0]["score"] > ms[1]["score"])
check("adjust sin modelo no toca", calibrate.adjust_moments([{"start": 0, "end": 9, "title": "x", "score": 61}], None)[0]["score"] == 61)

# --- run() con una base falsa
class FakeDB:
    def __init__(self):
        self.saved = None

    def clips_for_calibration(self, days):
        return clips

    def stats_for_calibration(self, days):
        return stats

    def save_calibration(self, rep):
        self.saved = rep


fake = FakeDB()
r = calibrate.run(fake, NOW)
check("run guarda el informe", fake.saved is r and r["clips"] == 30 and "generated_at" in r)

print(f"calibracion: {ok} comprobaciones OK")
