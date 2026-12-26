"""Lector de hoja de estilo (`reglas/estilo.md`) para Reels Studio / HyperFrames.

Permite ajustar animaciones, contraste oscuro/claro, sello superior y tiempos
sin tocar código. Si el archivo no existe o falta un campo, usa valores seguros.
"""
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_STYLE_PATH = BASE_DIR / "reglas" / "estilo.md"
STUDIO_DIR = BASE_DIR / "studio"

DEFAULTS = {
    "preset": "punchy",
    "contrast": "alternate",  # dark | light | alternate
    "intro_dur": 2.4,
    "outro_dur": 2.2,
    "stamp": "",
    "highlight_color": "#FFD84D",
    "whoosh": True,
    "boom_intro": True,
    "progress_bar": True,
}


def ensure_studio_dirs(base=STUDIO_DIR):
    """Crea videos/, referencias/ y exportar/ si aún no existen."""
    base = Path(base)
    for sub in ("videos", "referencias", "exportar"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base


def _parse_bool(val, default):
    s = str(val).strip().lower()
    if s in ("true", "1", "si", "sí", "yes", "on"):
        return True
    if s in ("false", "0", "no", "off"):
        return False
    return default


def _parse_float(val, default, lo=1.0, hi=6.0):
    try:
        return max(lo, min(hi, float(val)))
    except (TypeError, ValueError):
        return default


def load_style(path=None):
    """Lee `reglas/estilo.md` y devuelve un dict limpio de reglas de animación."""
    out = dict(DEFAULTS)
    p = Path(path or DEFAULT_STYLE_PATH)
    if not p.exists():
        return out
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return out

    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("- "):
            line = line[2:].strip()
        m = re.match(r"^([a-z_]+)\s*:\s*(.+)$", line, re.I)
        if not m:
            continue
        key = m.group(1).lower()
        val = m.group(2).strip().strip('"').strip("'")
        if key == "preset" and val.lower() in ("cinematic", "punchy", "minimal"):
            out["preset"] = val.lower()
        elif key == "contrast" and val.lower() in ("dark", "light", "alternate"):
            out["contrast"] = val.lower()
        elif key in ("intro_dur", "outro_dur"):
            out[key] = _parse_float(val, out[key])
        elif key == "stamp":
            out["stamp"] = val[:24]
        elif key == "highlight_color" and re.match(r"^#[0-9a-f]{3,8}$", val, re.I):
            out["highlight_color"] = val.upper()
        elif key in ("whoosh", "boom_intro", "progress_bar"):
            out[key] = _parse_bool(val, out[key])
    return out


def resolve_style(payload=None, fallback_preset="cinematic"):
    """Combina reglas de `estilo.md` con overrides opcionales del job en la web."""
    p = payload or {}
    st = load_style()
    preset = str(p.get("hf_preset") or st.get("preset") or fallback_preset).strip().lower()
    if preset not in ("cinematic", "punchy", "minimal"):
        preset = fallback_preset if fallback_preset in ("cinematic", "punchy", "minimal") else "cinematic"
    contrast = str(p.get("hf_contrast") or st.get("contrast") or "dark").strip().lower()
    if contrast not in ("dark", "light", "alternate"):
        contrast = "dark"
    stamp = str(p.get("hf_stamp") if p.get("hf_stamp") is not None else st.get("stamp") or "").strip()[:24]
    st["preset"] = preset
    st["contrast"] = contrast
    st["stamp"] = stamp
    return st
