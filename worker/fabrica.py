"""Modo fábrica: reglas que aprueban solas los clips buenos y dejan en la bandeja los dudosos, con el motivo.

  PRESETS                     -> límites de duración por red. Valores conservadores; se pueden ajustar con `presets` en las reglas.
  normalize_rules(raw)        -> reglas válidas (rellena lo que falte, recorta valores absurdos)
  rules_hash(rules)           -> huella corta: si cambias las reglas, los clips que siguen en revisión se vuelven a evaluar
  networks_that_fit(clip, r)  -> redes donde el clip cabe según su preset
  evaluate(clip, rules)       -> {"decision": "approve"|"review"|"reject", "reasons": [...], "networks_ok": [...]}
  tick(db)                    -> una vuelta: evalúa clips en revisión y aplica la decisión

Principios:
  * Apagado por defecto. Aunque esté encendido, SOLO aprueba: rechaza únicamente si activas `auto_reject`.
  * Nunca toca un clip que ya aprobaste o rechazaste tú, y nunca programa ni publica: eso sigue siendo del piloto automático.
  * Cualquier duda (sin puntaje, riesgos marcados, palabra prohibida) deja el clip en la bandeja con el motivo escrito.
Lógica pura (sin red) en evaluate/normalize_rules, con pruebas en test_fabrica.py.
"""
import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone

NETWORKS = ("facebook", "instagram", "youtube")

# Límites por red. Son valores prudentes, no promesas de la plataforma: las redes cambian sus topes, por eso se pueden sobrescribir.
PRESETS = {
    "facebook": {"min_sec": 3, "max_sec": 90},
    "instagram": {"min_sec": 3, "max_sec": 90},
    "youtube": {"min_sec": 3, "max_sec": 60},
}

DEFAULT_RULES = {
    "min_score": 80,          # puntaje viral mínimo para aprobar solo
    "reject_below": 35,       # por debajo de esto se rechaza, pero solo si auto_reject está encendido
    "auto_reject": False,
    "max_risks": 0,           # riesgos marcados por la IA que se toleran
    "min_sec": 15,
    "max_sec": 90,
    "banned_words": [],       # si el título o el gancho contiene alguna, el clip queda en la bandeja
    "min_networks": 1,        # en cuántas redes debe caber el clip
    "networks": list(NETWORKS),
    "max_per_run": 10,        # tope de aprobaciones por vuelta
}

CHECK_EVERY = 300
STATUSES = ("review", "pending", "ready")
_last = 0.0


def _num(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x:  # NaN
        return default
    return max(lo, min(hi, x))


def normalize_rules(raw):
    """Reglas siempre válidas: lo desconocido se ignora, lo absurdo se recorta, lo que falta usa el valor por defecto."""
    r = raw if isinstance(raw, dict) else {}
    d = DEFAULT_RULES
    min_sec = _num(r.get("min_sec"), 1, 600, d["min_sec"])
    max_sec = _num(r.get("max_sec"), 1, 600, d["max_sec"])
    if max_sec < min_sec:
        min_sec, max_sec = d["min_sec"], d["max_sec"]
    words = r.get("banned_words", d["banned_words"])
    words = [w.strip().lower() for w in words if isinstance(w, str) and w.strip()][:50] if isinstance(words, list) else []
    nets = r.get("networks", d["networks"])
    nets = [n for n in nets if n in NETWORKS] if isinstance(nets, list) else list(NETWORKS)
    nets = list(dict.fromkeys(nets)) or list(NETWORKS)
    # Los presets se pueden ajustar red por red, con los mismos límites de cordura.
    presets = {}
    ov = r.get("presets") if isinstance(r.get("presets"), dict) else {}
    for n in NETWORKS:
        base, o = PRESETS[n], (ov.get(n) if isinstance(ov.get(n), dict) else {})
        p = {"min_sec": _num(o.get("min_sec"), 1, 600, base["min_sec"]),
             "max_sec": _num(o.get("max_sec"), 1, 900, base["max_sec"])}
        if p["max_sec"] < p["min_sec"]:
            p = dict(base)
        presets[n] = p
    return {
        "min_score": _num(r.get("min_score"), 0, 100, d["min_score"]),
        "reject_below": _num(r.get("reject_below"), 0, 100, d["reject_below"]),
        "auto_reject": r.get("auto_reject") is True,
        "max_risks": int(_num(r.get("max_risks"), 0, 20, d["max_risks"])),
        "min_sec": min_sec, "max_sec": max_sec,
        "banned_words": words,
        "min_networks": int(_num(r.get("min_networks"), 1, len(nets), d["min_networks"])),
        "networks": nets,
        "max_per_run": int(_num(r.get("max_per_run"), 1, 50, d["max_per_run"])),
        "presets": presets,
    }


def rules_hash(rules):
    return hashlib.sha1(json.dumps(rules, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:10]


def _seconds(clip):
    try:
        s = float(clip.get("end_sec")) - float(clip.get("start_sec"))
    except (TypeError, ValueError):
        return None
    return s if s > 0 else None


def _score(clip):
    v = clip.get("viral") if isinstance(clip.get("viral"), dict) else {}
    for raw in (v.get("score"), clip.get("viral_score")):
        try:
            if raw is not None:
                return float(raw)
        except (TypeError, ValueError):
            pass
    return None


def networks_that_fit(clip, rules):
    """Redes elegidas en las reglas cuyo preset admite la duración del clip."""
    secs = _seconds(clip)
    ok = []
    for n in rules["networks"]:
        p = rules["presets"][n]
        if secs is None or not (p["min_sec"] <= secs <= p["max_sec"]):
            continue
        ok.append(n)
    return ok


def evaluate(clip, rules):
    """Decide con reglas simples y explica por qué. `rules` debe venir de normalize_rules."""
    reasons = []
    score = _score(clip)
    v = clip.get("viral") if isinstance(clip.get("viral"), dict) else {}
    risks = v.get("risks") if isinstance(v.get("risks"), list) else []
    secs = _seconds(clip)
    nets = networks_that_fit(clip, rules)

    if score is None:
        return {"decision": "review", "reasons": ["sin puntaje"], "networks_ok": nets}
    if rules["auto_reject"] and score < rules["reject_below"]:
        return {"decision": "reject", "reasons": [f"puntaje {score:.0f} por debajo de {rules['reject_below']:.0f}"], "networks_ok": nets}

    if score < rules["min_score"]:
        reasons.append(f"puntaje {score:.0f} (mínimo {rules['min_score']:.0f})")
    if len(risks) > rules["max_risks"]:
        reasons.append(f"{len(risks)} riesgo(s) marcado(s) por la IA")
    if secs is None:
        reasons.append("duración desconocida")
    elif not (rules["min_sec"] <= secs <= rules["max_sec"]):
        reasons.append(f"dura {secs:.0f} s (permitido {rules['min_sec']:.0f}-{rules['max_sec']:.0f})")
    if len(nets) < rules["min_networks"]:
        reasons.append(f"cabe en {len(nets)} red(es), hacen falta {rules['min_networks']}")
    texto = " ".join(str(x or "") for x in (clip.get("title"), v.get("thumb_text"), v.get("hook"))).lower()
    for w in rules["banned_words"]:
        if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", texto):
            reasons.append(f"contiene la palabra prohibida «{w}»")
            break
    return {"decision": "review" if reasons else "approve", "reasons": reasons, "networks_ok": nets}


# ----------------------------------------------------------------------------- una vuelta del worker
def load_rules(db):
    """(encendido, reglas). Sin la migración 0028 o sin red: apagado."""
    try:
        rows = db.sb.table("fabrica").select("enabled,reglas").eq("id", 1).limit(1).execute().data or []
    except Exception:  # noqa: BLE001
        return False, normalize_rules({})
    if not rows:
        return False, normalize_rules({})
    return bool(rows[0].get("enabled")), normalize_rules(rows[0].get("reglas"))


def run_once(db, now=None):
    """Evalúa clips pendientes de decisión. Devuelve {'approved': n, 'rejected': n, 'left': n}."""
    on, rules = load_rules(db)
    out = {"approved": 0, "rejected": 0, "left": 0}
    if not on:
        return out
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=3)).isoformat()
    h = rules_hash(rules)
    rows = (db.sb.table("clips").select("id,title,viral,viral_score,viral_status,start_sec,end_sec,hashtags,fabrica,storage_path")
            .in_("viral_status", list(STATUSES)).gte("created_at", since).not_.is_("storage_path", "null")
            .order("created_at", desc=True).limit(80).execute().data or [])
    for r in rows:
        prev = r.get("fabrica") if isinstance(r.get("fabrica"), dict) else {}
        if prev.get("hash") == h:
            continue                      # ya evaluado con estas mismas reglas
        res = evaluate(r, rules)
        rec = {"decision": res["decision"], "reasons": res["reasons"], "networks_ok": res["networks_ok"], "hash": h, "at": now.isoformat()}
        upd = {"fabrica": rec}
        if res["decision"] == "approve":
            if out["approved"] >= rules["max_per_run"]:
                out["left"] += 1
                continue                  # sin guardar: se evalúa en la próxima vuelta
            upd["viral_status"] = "approved"
        elif res["decision"] == "reject":
            upd["viral_status"] = "rejected"
        else:
            out["left"] += 1
        # Condicional: si tú lo cambiaste a mano mientras tanto, no se pisa.
        q = db.sb.table("clips").update(upd).eq("id", r["id"]).in_("viral_status", list(STATUSES)).execute()
        if res["decision"] == "approve" and (q.data or []):
            out["approved"] += 1
        elif res["decision"] == "reject" and (q.data or []):
            out["rejected"] += 1
    return out


def tick(db=None):
    global _last
    if time.time() - _last < CHECK_EVERY:
        return None
    _last = time.time()
    if db is None:
        import db as db
    res = run_once(db)
    if res["approved"] or res["rejected"]:
        print(f"  Fábrica: aprobé {res['approved']}, rechacé {res['rejected']}, dejé {res['left']} en la bandeja", flush=True)
    return res
