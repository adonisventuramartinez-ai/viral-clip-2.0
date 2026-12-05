"""Traducción al inglés del paquete de publicación y de los subtítulos.

Usa las mismas llaves de IA del worker (Groq/Claude), sin APIs nuevas. Si no hay
cupo o la respuesta no se puede leer, devuelve None / lista vacía y el clip sigue
igual: la traducción es un extra, nunca un requisito.
"""
import json
import re


def _json_obj(txt):
    m = re.search(r"\{.*\}", txt or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _json_list(txt):
    m = re.search(r"\[.*\]", txt or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, list) else None


def _clean(text, limit=400):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _ask(prompt, check):
    try:
        import llm
        return llm.ask(prompt, check=check)
    except Exception as e:  # noqa: BLE001
        print(f"  Traducción: la IA no respondió ({type(e).__name__}: {str(e)[:80]})", flush=True)
        return None


PROMPT_PACK = """Traduce al inglés natural (para redes) estos textos de un clip.
Mantén el sentido, el gancho y los nombres propios. No expliques nada.
Devuelve SOLO JSON con la misma forma:
{{"title":"...","description":"...","hooks":["...","..."],"first_comment":"..."}}
Los hashtags se quedan como están.

Título: {title}
Descripción: {description}
Ganchos: {hooks}
Primer comentario: {first_comment}"""

PROMPT_SUBS = """Traduce al inglés cada línea numerada. Es para subtítulos: frases cortas, naturales y directas.
Devuelve SOLO un objeto JSON {{"1":"...","2":"..."}} con TODAS las líneas, sin explicar nada.

{lines}"""


def translate_pack(pack, title="", description="", hooks=None, first_comment=""):
    """Devuelve {'title','description','hooks','first_comment'} en inglés, o None."""
    pack = pack or {}
    hooks = list(hooks or pack.get("hooks") or [])[:6]
    base_title = _clean(title, 160)
    base_desc = _clean(description or (pack.get("reels") or {}).get("caption") or "", 900)
    if not (base_title or base_desc or hooks):
        return None
    d = _ask(PROMPT_PACK.format(
        title=base_title, description=base_desc,
        hooks=" | ".join(hooks), first_comment=_clean(first_comment, 400),
    ), _json_obj)
    if not d:
        return None
    out_hooks = [_clean(h, 90) for h in (d.get("hooks") or []) if _clean(h, 90)]
    return {
        "title": _clean(d.get("title") or base_title, 160),
        "description": _clean(d.get("description") or base_desc, 900),
        "hooks": out_hooks[:6],
        "first_comment": _clean(d.get("first_comment") or first_comment, 400),
        "lang": "en",
    }


def chunks(captions, group=4):
    """Agrupa palabras en frases cortas conservando el tiempo de la primera y la última."""
    words = [w for w in (captions or []) if isinstance(w, dict) and str(w.get("w") or "").strip()]
    out = []
    for i in range(0, len(words), max(1, int(group))):
        block = words[i:i + max(1, int(group))]
        out.append({
            "w": " ".join(str(w.get("w")).strip() for w in block),
            "start": float(block[0].get("start") or 0),
            "end": float(block[-1].get("end") or block[0].get("start") or 0),
        })
    return out


def translate_captions(captions, batch=25, group=4):
    """Traduce los subtítulos por bloques. Devuelve [{'w','start','end'}] en inglés o []."""
    blocks = chunks(captions, group)
    if not blocks:
        return []
    out = []
    for i in range(0, len(blocks), max(5, int(batch))):
        part = blocks[i:i + max(5, int(batch))]
        lines = "\n".join(f"{j + 1}. {b['w']}" for j, b in enumerate(part))
        d = _ask(PROMPT_SUBS.format(lines=lines), _json_obj)
        if not d:
            return []
        for j, b in enumerate(part):
            text = _clean(d.get(str(j + 1)) or d.get(j + 1) or "", 200)
            if text:
                out.append({**b, "w": text})
    return out if len(out) >= max(1, len(blocks) // 2) else []
