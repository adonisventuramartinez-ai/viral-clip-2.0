"""Calibración del score viral: compara lo que la IA PREDIJO con lo que pasó DE VERDAD.

  performance(stats, medians)      -> rendimiento de una publicación (log de su score / mediana de su red)
  build_dataset(clips, stats, now) -> filas {clip_id, x: [...], y} una por clip con datos maduros
  evaluate(rows)                   -> informe: correlación real, tabla por bandas y, si MEJORA, pesos nuevos
  predict(model, features)         -> score calibrado 0-100 (mezcla el score de la IA con lo aprendido)
  run(db)                          -> una vuelta: lee clips y números, calcula el informe y lo guarda

Principio: NO inventar. Con pocos clips, o si los pesos nuevos no le ganan al score actual en validación cruzada
por un margen claro, el informe dice "no hay suficiente señal" y el score NO se toca. Los pesos solo se aplican
si tú enciendes el interruptor `calibrar_score` en la web.

Lógica pura (sin red), con pruebas en test_calibracion.py. Solo usa la librería estándar.
"""
import math
import random
import time
from datetime import datetime, timezone

import config

FEATURES = ["score", "dur", "title_len", "narrated"]   # lo que sabemos del clip ANTES de publicarlo
MIN_AGE_H = 48            # una publicación necesita 2 días para que sus números valgan
MIN_VIEWS = 50            # por debajo de esto es ruido
MIN_CLIPS = 25            # menos clips que esto: no se calibra
MIN_GAIN = 0.05           # los pesos nuevos deben ganar al menos esto en correlación (validación cruzada)
MIN_RHO = 0.15            # y quedar al menos en esta correlación
PERMUTATIONS = 60         # prueba de permutación: se baraja el resultado real y se mide cuánto "predice" el azar
MAX_P = 0.02              # el modelo solo vale si el azar lo iguala en menos del 2 % de los barajados
RIDGE = 1.0               # castigo que evita pesos exagerados
STRENGTH = 0.5            # cuánto pesa lo aprendido al calibrar (0.5 = mitad IA, mitad datos)
BANDS = [(0, 59), (60, 69), (70, 79), (80, 89), (90, 100)]


# ----------------------------------------------------------------------------- utilidades
def _dt(v):
    if isinstance(v, datetime):
        d = v
    else:
        try:
            d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _eng(s):
    """Mismo puntaje que insights.score (vistas + 3 likes + 8 comentarios + 10 compartidos), sin importar insights (evita la red)."""
    return (int(s.get("views") or 0) + 3 * int(s.get("likes") or 0)
            + 8 * int(s.get("comments") or 0) + 10 * int(s.get("shares") or 0))


def _median(vals):
    v = sorted(vals)
    if not v:
        return 0.0
    m = len(v) // 2
    return float(v[m]) if len(v) % 2 else (v[m - 1] + v[m]) / 2.0


def _ranks(vals):
    """Rangos con empates promediados."""
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        r = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            out[order[k]] = r
        i = j + 1
    return out


def pearson(a, b):
    n = len(a)
    if n < 3 or n != len(b):
        return 0.0
    ma, mb = sum(a) / n, sum(b) / n
    da = [x - ma for x in a]
    db_ = [y - mb for y in b]
    va, vb = sum(x * x for x in da), sum(y * y for y in db_)
    if va <= 0 or vb <= 0:
        return 0.0
    return sum(x * y for x, y in zip(da, db_)) / math.sqrt(va * vb)


def spearman(a, b):
    """Correlación de rangos: -1 (al revés) .. 0 (nada) .. 1 (orden idéntico)."""
    if len(a) < 3 or len(a) != len(b):
        return 0.0
    return pearson(_ranks(a), _ranks(b))


def _solve(A, b):
    """Resuelve A x = b por eliminación gaussiana con pivoteo (matrices pequeñas)."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


# ----------------------------------------------------------------------------- datos
def medians(stats, now=None, min_age_h=MIN_AGE_H):
    """Mediana del puntaje por red (para comparar Facebook con YouTube sin que uno aplaste al otro)."""
    now = now or datetime.now(timezone.utc)
    by = {}
    for s in stats:
        d = _dt(s.get("published_at"))
        if not d or (now - d).total_seconds() < min_age_h * 3600:
            continue
        if int(s.get("views") or 0) < MIN_VIEWS:
            continue
        by.setdefault(s.get("network") or "?", []).append(_eng(s))
    return {k: _median(v) for k, v in by.items() if v}


def performance(s, meds):
    """log(puntaje / mediana de su red). 0 = normal, >0 = mejor que tu promedio, <0 = peor."""
    m = meds.get(s.get("network") or "?")
    if not m or m <= 0:
        return None
    return math.log(max(_eng(s), 1) / m)


def features(clip):
    dur = max(0.0, float(clip.get("end_sec") or 0) - float(clip.get("start_sec") or 0))
    return [float(clip.get("viral_score") if clip.get("viral_score") is not None else clip.get("score") or 0),
            dur, float(len(str(clip.get("title") or ""))), 1.0 if clip.get("narrated") else 0.0]


def build_dataset(clips, stats, now=None, min_age_h=MIN_AGE_H):
    """Una fila por clip: x = rasgos conocidos al crearlo, y = rendimiento medio de sus publicaciones maduras."""
    now = now or datetime.now(timezone.utc)
    meds = medians(stats, now, min_age_h)
    by_clip = {}
    for s in stats:
        cid = s.get("clip_id")
        d = _dt(s.get("published_at"))
        if not cid or not d or (now - d).total_seconds() < min_age_h * 3600:
            continue
        if int(s.get("views") or 0) < MIN_VIEWS or s.get("error"):
            continue
        y = performance(s, meds)
        if y is not None:
            by_clip.setdefault(str(cid), []).append(y)
    rows = []
    for c in clips:
        ys = by_clip.get(str(c.get("id")))
        if ys:
            rows.append({"clip_id": str(c["id"]), "x": features(c), "y": sum(ys) / len(ys)})
    return rows


# ----------------------------------------------------------------------------- modelo
def _standardize(X):
    n, k = len(X), len(X[0])
    mu = [sum(r[j] for r in X) / n for j in range(k)]
    sd = []
    for j in range(k):
        v = sum((r[j] - mu[j]) ** 2 for r in X) / n
        sd.append(math.sqrt(v) if v > 1e-9 else 1.0)
    return mu, sd


def fit(rows, ridge=RIDGE):
    """Regresión ridge sobre rasgos estandarizados. Devuelve {mu, sd, w, b} o None."""
    if len(rows) < 5:
        return None
    X = [r["x"] for r in rows]
    y = [r["y"] for r in rows]
    mu, sd = _standardize(X)
    Z = [[(r[j] - mu[j]) / sd[j] for j in range(len(mu))] for r in X]
    k = len(mu)
    ym = sum(y) / len(y)
    A = [[sum(z[i] * z[j] for z in Z) + (ridge if i == j else 0.0) for j in range(k)] for i in range(k)]
    b = [sum(z[i] * (yy - ym) for z, yy in zip(Z, y)) for i in range(k)]
    w = _solve(A, b)
    if w is None:
        return None
    return {"mu": mu, "sd": sd, "w": w, "b": ym}


def _raw_pred(model, x):
    z = [(x[j] - model["mu"][j]) / model["sd"][j] for j in range(len(x))]
    return model["b"] + sum(wi * zi for wi, zi in zip(model["w"], z))


def cross_validate(rows, folds=5, seed=7):
    """Correlación (Spearman) entre lo predicho por el modelo y lo real, SOLO con clips que el modelo no vio al ajustarse."""
    n = len(rows)
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    preds = [None] * n
    for f in range(min(folds, n)):
        test = set(idx[f::folds])
        train = [rows[i] for i in idx if i not in test]
        m = fit(train)
        if m is None:
            return 0.0
        for i in test:
            preds[i] = _raw_pred(m, rows[i]["x"])
    return spearman(preds, [r["y"] for r in rows])


def permutation_p(rows, observed, runs=PERMUTATIONS, seed=11):
    """Fracción de veces que, con los resultados BARAJADOS (sin relación real), el modelo iguala o supera la correlación observada.
    Es lo que evita aceptar un modelo que solo se ajustó a la suerte."""
    rng = random.Random(seed)
    ys = [r["y"] for r in rows]
    hits = 0
    for k in range(runs):
        sh = ys[:]
        rng.shuffle(sh)
        fake = [{"clip_id": r["clip_id"], "x": r["x"], "y": y} for r, y in zip(rows, sh)]
        if cross_validate(fake, seed=seed + k) >= observed:
            hits += 1
    return (hits + 1) / (runs + 1)


def evaluate(rows, seed=7):
    """Informe completo. `accepted` solo es True si hay datos suficientes Y los pesos nuevos le ganan al score actual en CV."""
    n = len(rows)
    ys = [r["y"] for r in rows]
    base = spearman([r["x"][0] for r in rows], ys) if n >= 3 else 0.0
    rep = {"clips": n, "need": MIN_CLIPS, "baseline_rho": round(base, 3), "cv_rho": None, "accepted": False,
           "model": None, "p_value": None, "bands": bands(rows), "feature_names": FEATURES, "reason": ""}
    if n < MIN_CLIPS:
        rep["reason"] = f"Hacen falta {MIN_CLIPS} clips publicados con 2+ días de números; hoy hay {n}."
        return rep
    cv = cross_validate(rows, seed=seed)
    rep["cv_rho"] = round(cv, 3)
    if cv < MIN_RHO:
        rep["reason"] = "Los rasgos del clip no predicen el rendimiento real (correlación baja). No se cambian pesos."
        return rep
    if cv < base + MIN_GAIN:
        rep["reason"] = ("El score actual ya predice igual de bien que el modelo nuevo; no hay mejora clara. "
                         "No se cambian pesos.")
        return rep
    p = permutation_p(rows, cv)
    rep["p_value"] = round(p, 3)
    if p > MAX_P:
        rep["reason"] = ("Lo que se ve podría ser pura suerte (el azar lo iguala con frecuencia). "
                         "Hacen falta más publicaciones para fiarse. No se cambian pesos.")
        return rep
    model = fit(rows)
    if model is None:
        rep["reason"] = "No se pudo ajustar el modelo con estos datos."
        return rep
    sc = [r["x"][0] for r in rows]
    model["score_mean"] = sum(sc) / n
    model["score_sd"] = max(5.0, math.sqrt(sum((s - model["score_mean"]) ** 2 for s in sc) / n))
    model["pred_mean"] = sum(_raw_pred(model, r["x"]) for r in rows) / n
    model["pred_sd"] = max(1e-6, math.sqrt(sum((_raw_pred(model, r["x"]) - model["pred_mean"]) ** 2 for r in rows) / n))
    rep["accepted"] = True
    rep["model"] = {k: ([round(v, 5) for v in val] if isinstance(val, list) else round(val, 5)) for k, val in model.items()}
    rep["reason"] = "Hay mejora real en validación cruzada: los pesos nuevos se pueden aplicar."
    return rep


def bands(rows):
    """Score predicho por banda vs. rendimiento real medio (ratio sobre tu mediana; 1.0 = normal)."""
    out = []
    for lo, hi in BANDS:
        ys = [r["y"] for r in rows if lo <= r["x"][0] <= hi]
        out.append({"band": f"{lo}-{hi}", "clips": len(ys),
                    "ratio": round(math.exp(sum(ys) / len(ys)), 2) if ys else None})
    return out


def predict(model, x, strength=STRENGTH):
    """Score calibrado 0-100: mezcla el score de la IA con lo que el modelo aprendió. Sin modelo -> el mismo score."""
    raw = x[0]
    if not model or "w" not in model:
        return int(max(0, min(100, round(raw))))
    z = (_raw_pred(model, x) - model["pred_mean"]) / model["pred_sd"]
    learned = model["score_mean"] + model["score_sd"] * z
    mix = (1 - strength) * raw + strength * learned
    return int(max(0, min(100, round(mix))))


def adjust_moments(moments, model, strength=STRENGTH):
    """Aplica la calibración a los momentos que elige la IA (cada uno con start, end, title, score). Guarda el score original."""
    if not model:
        return moments
    for m in moments:
        x = features({"viral_score": m.get("score"), "start_sec": m.get("start"), "end_sec": m.get("end"),
                      "title": m.get("title"), "narrated": False})
        m["score_ai"] = m.get("score")
        m["score"] = predict(model, x, strength)
    return moments


# ----------------------------------------------------------------------------- una vuelta
def run(db, now=None):
    """Lee clips y números, calcula el informe y lo guarda. Devuelve el informe (o None si falta la migración 0027)."""
    clips = db.clips_for_calibration(config.STATS_DAYS * 3)
    stats = db.stats_for_calibration(config.STATS_DAYS * 3)
    rep = evaluate(build_dataset(clips, stats, now))
    rep["generated_at"] = (now or datetime.now(timezone.utc)).isoformat()
    db.save_calibration(rep)
    return rep


_last = 0.0


def tick(db=None):
    """Recalcula el informe cada 6 horas como mucho (se llama desde el hilo de publicación)."""
    global _last
    if not config.STATS or time.time() - _last < 6 * 3600:
        return None
    _last = time.time()
    if db is None:
        import db as db
    rep = run(db)
    if rep:
        print(f"  Calibración: {rep['clips']} clips con datos · correlación actual {rep['baseline_rho']} · {rep['reason']}", flush=True)
    return rep
