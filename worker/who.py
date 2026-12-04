"""De quién trata el clip: pistas del video original (título y canal) para que la IA ponga el nombre en el título.

Los títulos genéricos ("Clip", "Esto pasó") no dicen quién es. Si el video de YouTube es de Manuel,
el título debe decir "Manuel…". Aquí se limpia el canal y se arma la línea que va en los prompts.
"""
import re
import unicodedata

# Palabras de canal/empresa que no son parte del nombre de una persona.
_ORG = {
    "oficial", "official", "tv", "canal", "channel", "media", "group", "grupo", "entertainment",
    "entretenimiento", "music", "musica", "música", "records", "record", "productions", "producciones",
    "studio", "estudio", "network", "red", "news", "noticias", "live", "hd", "4k", "podcast", "show",
    "reality", "clips", "videos", "video", "reacciones", "reaction", "reactions", "latino", "oficial1",
}
# Si el canal trae una de estas, es una empresa/marca: no se usa como nombre de persona.
_BRAND = _ORG - {"oficial", "official", "hd", "4k"}
# Un canal de una sola palabra muy genérica tampoco sirve como nombre.
_GENERIC = {"musica", "videos", "clips", "podcast", "reacciones", "entretenimiento", "noticias",
            "el", "la", "los", "las", "de", "del", "the", "of"}


def plain(text):
    """Minúsculas y sin acentos (para comparar sin depender de tildes)."""
    t = unicodedata.normalize("NFD", str(text or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def clean_creator(name):
    """'Manuel Oficial' -> 'Manuel'. Deja igual los canales de empresa ('Alofoke Media Group')."""
    t = re.sub(r"[|•·/\\]+", " ", str(name or ""))
    t = re.sub(r"\s+", " ", t).strip(" -–—.,")
    changed = True
    while changed:
        changed = False
        parts = t.split()
        if len(parts) > 1 and plain(parts[-1]).lower() in _ORG:
            t = " ".join(parts[:-1]).strip(" -–—.,")
            changed = True
    return t


def person(source=None):
    """Nombre probable de la persona del video, o '' si el canal no parece un nombre propio."""
    source = source if isinstance(source, dict) else {}
    raw = source.get("creator") or ""
    if any(w in _BRAND for w in plain(raw).lower().split()):
        return ""
    name = clean_creator(raw)
    words = name.split()
    if not (1 <= len(words) <= 3):
        return ""
    if not all(re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'’.-]+", w) for w in words):
        return ""
    low = plain(name).lower().split()
    if any(w in _ORG for w in low):
        return ""
    if len(words) == 1 and low[0] in _GENERIC:
        return ""
    return " ".join(w[:1].upper() + w[1:] for w in words)


def prompt(source=None, extra_names=()):
    """Línea para los prompts: de quién es el material y la regla de poner el nombre en el título."""
    source = source if isinstance(source, dict) else {}
    title = " ".join(str(source.get("title") or "").split())[:140]
    creator = " ".join(str(source.get("creator") or "").split())[:80]
    who = person(source)

    names = []
    for n in [who, *(extra_names or [])]:
        n = " ".join(str(n or "").split())
        if n and n.lower() not in {x.lower() for x in names}:
            names.append(n)

    bits = []
    if title:
        bits.append(f'el video original se llama "{title}"')
    if creator and creator.lower() != who.lower():
        bits.append(f'es del canal "{creator}"')
    material = ("El material: " + " y ".join(bits) + ". ") if bits else ""
    known = ("Nombres que puedes usar: " + ", ".join(names) + ". ") if names else ""
    return (material + known +
            "Si el clip trata de una persona concreta, PON SU NOMBRE en el título "
            "(ej. \"Manuel le pasó esto\"); usa solo nombres que aparezcan en el material, "
            "en la transcripción o en esa lista, nunca inventes uno. ")


def ensure(title, source=None):
    """Si la IA no nombró a la persona y el canal es claramente un nombre, lo antepone al título."""
    t = " ".join(str(title or "").split())
    who = person(source)
    if not t or not who:
        return t
    words = set(re.findall(r"[a-z0-9']+", plain(t).lower()))
    if any(w in words for w in re.findall(r"[a-z0-9']+", plain(who).lower())):
        return t
    for name in (who, who.split()[0]):
        cand = f"{name}: {t}"
        if len(cand) <= 80:
            return cand
    return t
