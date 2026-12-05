"""Detector de derechos de autor antes de publicar.

No es un fingerprint acústico (eso pide chromaprint y una base de huellas): es un
filtro de seguridad con una lista propia (`copyright_watchlist`) de URLs, canales
y frases que NO quieres publicar. Si el clip coincide, queda en revisión y no se
auto-publica. Lógica pura + lectura de la lista desde Supabase.

Tabla esperada (migración 0029):
  copyright_watchlist(id, patron text, tipo text, nota text, creado_en)
  tipo: 'texto' (substring, sin acentos ni mayúsculas) | 'url' (substring de la URL)
"""
import time
import unicodedata
from datetime import datetime, timezone

_CACHE = {"at": 0.0, "rows": []}
_TTL = 300


def norm(text):
    t = unicodedata.normalize("NFD", str(text or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(t.split())


def scan(texts, patterns):
    """Devuelve los patrones que aparecen. `patterns` = [{patron, tipo, nota}]."""
    corpus = [norm(t) for t in (texts or []) if str(t or "").strip()]
    hits = []
    for p in patterns or []:
        pat = norm(p.get("patron"))
        if len(pat) < 3:
            continue
        for text in corpus:
            if pat in text:
                hits.append({"patron": str(p.get("patron")), "tipo": p.get("tipo") or "texto",
                             "nota": p.get("nota") or ""})
                break
    return hits


def check(source_url="", texts=(), patterns=None):
    """Resultado listo para guardar en clips.copyright."""
    hits = scan([source_url, *list(texts or [])], patterns or [])
    return {
        "riesgo": bool(hits),
        "motivos": hits,
        "revisado_en": datetime.now(timezone.utc).isoformat(),
    }


def load_patterns(db, force=False):
    """Lee la lista (con caché de 5 min). Si falta la tabla, devuelve [] sin romper."""
    now = time.time()
    if not force and now - _CACHE["at"] < _TTL:
        return _CACHE["rows"]
    try:
        res = db.sb.table("copyright_watchlist").select("patron,tipo,nota").limit(500).execute()
        _CACHE["rows"] = res.data or []
    except Exception:  # noqa: BLE001  (sin migración 0029 todavía)
        _CACHE["rows"] = []
    _CACHE["at"] = now
    return _CACHE["rows"]
