"""Reciclaje inteligente: clips viejos que funcionaron vuelven a salir con otro gancho.

No republica solo ni gasta IA: busca clips con buena respuesta (post_stats), los deja
en `recycle_queue` y tú decides. Al pulsar "Reciclar" se pide un re-render con otro
gancho guardado como clip NUEVO (el original no se toca).

Lógica pura (`eligible`, `choose_hook`) + dos acciones (`refresh`, `enqueue`). Si falta
la migración 0029 o no hay datos, devuelve listas vacías sin romper nada.
"""
from datetime import datetime, timedelta, timezone

import config

ENGAGE_W = {"views": 1, "likes": 3, "comments": 8, "shares": 10}


def engagement(stats):
    s = stats or {}
    return sum(int(s.get(k) or 0) * w for k, w in ENGAGE_W.items())


def _dt(value):
    if isinstance(value, datetime):
        d = value
    else:
        try:
            d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def eligible(rows, now=None, days=None, min_views=None, max_items=20):
    """rows = [{id,title,viral_score,created_at,stats:{views,...}}]. Devuelve los que valen la pena."""
    now = now or datetime.now(timezone.utc)
    days = int(config.RECYCLE_DAYS if days is None else days)
    min_views = int(config.RECYCLE_MIN_VIEWS if min_views is None else min_views)
    cutoff = now - timedelta(days=max(1, days))
    out = []
    for r in rows or []:
        created = _dt(r.get("created_at"))
        views = int((r.get("stats") or {}).get("views") or 0)
        if not created or created > cutoff or views < min_views:
            continue
        out.append({
            "clip_id": r.get("id"),
            "title": str(r.get("title") or "")[:120],
            "score": r.get("viral_score"),
            "views": views,
            "engagement": engagement(r.get("stats")),
            "motivo": f"{views} vistas en {max(0, (now - created).days)} días",
        })
    out.sort(key=lambda x: (x["engagement"], x["score"] or 0), reverse=True)
    return out[:max(1, int(max_items))]


def _norm(text):
    return " ".join(str(text or "").lower().split())


def choose_hook(clip):
    """Otro gancho distinto al título: de los que propuso el análisis viral o uno corto del título."""
    title = str((clip or {}).get("title") or "").strip()
    hooks = (((clip or {}).get("viral") or {}).get("hooks") or [])
    for h in hooks:
        h = " ".join(str(h or "").split())[:90]
        if len(h) >= 8 and _norm(h) != _norm(title):
            return h
    return title[:90]


def refresh(db, limit=20):
    """Rellena recycle_queue. Devuelve las sugerencias nuevas."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max(1, int(config.RECYCLE_DAYS)))
    try:
        rows = (db.sb.table("clips").select("id,title,viral_score,viral,created_at")
                .lt("created_at", cutoff.isoformat()).order("created_at", desc=True).limit(400).execute().data or [])
    except Exception:  # noqa: BLE001
        return []
    if not rows:
        return []
    ids = [r["id"] for r in rows if r.get("id")]
    stats = {}
    try:
        for s in db.sb.table("post_stats").select("clip_id,views,likes,comments,shares").in_("clip_id", ids).limit(4000).execute().data or []:
            agg = stats.setdefault(s["clip_id"], {"views": 0, "likes": 0, "comments": 0, "shares": 0})
            for k in agg:
                agg[k] += int(s.get(k) or 0)
    except Exception:  # noqa: BLE001
        return []
    for r in rows:
        r["stats"] = stats.get(r["id"]) or {}
    picks = eligible(rows, now=now, max_items=limit)
    if not picks:
        return []
    done = set()
    try:
        done = {r["clip_id"] for r in (db.sb.table("recycle_queue").select("clip_id")
                .in_("clip_id", [p["clip_id"] for p in picks]).neq("estado", "descartado").execute().data or [])}
    except Exception:  # noqa: BLE001
        pass
    out = []
    by_id = {r["id"]: r for r in rows}
    for p in picks:
        if p["clip_id"] in done:
            continue
        row = {"clip_id": p["clip_id"], "motivo": p["motivo"], "hook": choose_hook(by_id.get(p["clip_id"])), "estado": "pendiente"}
        try:
            db.sb.table("recycle_queue").insert(row).execute()
            out.append(row)
        except Exception:  # noqa: BLE001
            continue
    return out


def enqueue(db, clip_id):
    """Pide el re-render con otro gancho (clip nuevo). Devuelve el gancho o None."""
    try:
        clip = db.get_clip(clip_id)
    except Exception:  # noqa: BLE001
        return None
    if not clip:
        return None
    hook = choose_hook(clip)
    if len(hook) < 8:
        return None
    try:
        db.enqueue_hook_variant(clip, hook, None)
    except Exception as e:  # noqa: BLE001
        print(f"  Reciclaje: no pude encolar ({type(e).__name__}: {str(e)[:100]})", flush=True)
        return None
    try:
        db.sb.table("recycle_queue").update({"estado": "programado", "hook": hook}).eq("clip_id", clip_id).eq("estado", "pendiente").execute()
    except Exception:  # noqa: BLE001
        pass
    return hook
