"""Shorts contados: tema -> guion con gancho -> voz -> escenas -> subtítulos (1080x1920).

Cinco formatos virales: misterio, historia (papel), ciencia, dinero y 3D.
Todo local: edge-tts para la voz, Pillow para las escenas (o el motor 3D propio en
three_d.py) y ffmpeg para el montaje.
El guion lo escribe la IA con la estructura GANCHO -> CONTEXTO -> DESARROLLO -> GIRO -> CIERRE.
"""
import asyncio
import json
import math
import os
import random
import re
import shutil
import subprocess
import unicodedata
import uuid
from pathlib import Path

import config
import db
import extras
import jobq
import logx

try:                     # tarjetas animadas (HyperFrames); si no está, se sigue sin ellas
    import hyperframes
except Exception:        # noqa: BLE001
    hyperframes = None

try:                     # motor 3D propio (numpy + OpenCV); opcional
    import three_d
except Exception:        # noqa: BLE001
    three_d = None

W, H, FPS = 1080, 1920, 30
PAUSE = 0.18                     # respiro entre escenas (segundos)
RATE, PITCH = "+8%", "-2Hz"
MAX_SCENES = 14                  # ~6 s de voz por escena: 14 escenas alcanzan los 90 s

VOICES = {"hombre": "es-DO-EmilioNeural", "mujer": "es-DO-RamonaNeural"}
DEFAULT_VOICE = "hombre"

_FONT_DIRS = ["/usr/share/fonts/opentype/montserrat", "/usr/share/fonts/truetype/montserrat",
              "/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"]
_FONT_FILES = {"black": ["Montserrat-Black.otf", "Montserrat-ExtraBold.otf", "Montserrat-Bold.otf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
               "bold": ["Montserrat-ExtraBold.otf", "Montserrat-Bold.otf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
               "semi": ["Montserrat-SemiBold.otf", "Montserrat-Medium.otf", "DejaVuSans.ttf", "arial.ttf"]}


class Cancelled(Exception):
    """La fuente se quitó desde la web mientras se generaba."""


# ----------------------------------------------------------------------------- formatos
FORMATS = {
    "misterio": {
        "label": "Misterio",
        "kicker": "CASO REAL",
        "hint": "historia real de misterio o crimen, tono oscuro y un giro final que deje helado",
        "bg": ((32, 42, 56), (4, 6, 10)),
        "text": (244, 247, 251),
        "key": (18, 22, 28),
        "accent": (255, 225, 77),
        "accent_bg": True,
        "kicker_color": (150, 168, 190),
        "hashtags": ["#misterio", "#casosreales", "#historiasreales"],
    },
    "historia": {
        "label": "Historia",
        "kicker": "HISTORIA REAL",
        "hint": "hecho histórico sorprendente contado como un cuento, con detalles y consecuencia",
        "bg": ((247, 236, 212), (231, 214, 179)),
        "text": (34, 48, 60),
        "key": (192, 96, 58),
        "accent": (192, 96, 58),
        "accent_bg": False,
        "kicker_color": (125, 106, 74),
        "hashtags": ["#historia", "#historiauniversal", "#datoscuriosos"],
    },
    "ciencia": {
        "label": "Ciencia",
        "kicker": "¿QUÉ PASARÍA SI…?",
        "hint": "pregunta científica o del cuerpo humano explicada paso a paso, con datos que sorprendan",
        "bg": ((13, 27, 51), (3, 6, 13)),
        "text": (234, 246, 255),
        "key": (57, 230, 255),
        "accent": (57, 230, 255),
        "accent_bg": False,
        "kicker_color": (127, 220, 255),
        "hashtags": ["#ciencia", "#datoscuriosos", "#aprendeentiktok"],
    },
    "dinero": {
        "label": "Dinero",
        "kicker": "DINERO REAL",
        "hint": "caso de alguien que se hizo rico o quebró, con cifras concretas y una lección",
        "bg": ((44, 37, 24), (5, 5, 5)),
        "text": (242, 246, 255),
        "key": (255, 209, 92),
        "accent": (255, 209, 92),
        "accent_bg": False,
        "kicker_color": (196, 170, 120),
        "hashtags": ["#dinero", "#negocios", "#finanzaspersonales"],
    },
    "3d": {
        "label": "3D",
        "kicker": "HISTORIA EN 3D",
        "hint": "historia viral en 3D con gancho impactante, misterio/tensión, giro final y CTA. Escenas 3D en movimiento que representan el tema",
        "bg": ((26, 18, 44), (3, 2, 7)),
        "text": (240, 243, 255),
        "key": (172, 126, 255),
        "accent": (172, 126, 255),
        "accent_bg": False,
        "kicker_color": (178, 160, 222),
        "hashtags": ["#3d", "#historia", "#misterio", "#viral"],
    },
}


# ----------------------------------------------------------------------------- texto
def _norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", s)


def _font(size, weight="black"):
    from PIL import ImageFont
    for name in _FONT_FILES.get(weight, _FONT_FILES["black"]):
        for d in _FONT_DIRS:
            p = Path(d) / name
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), size)
                except OSError:
                    pass
    return ImageFont.load_default()


def _spaced(draw, xy, text, font, fill, spacing=10, anchor_center=True):
    """Texto con letras separadas (para el kicker). Devuelve el ancho."""
    x, y = xy
    widths = [draw.textlength(c, font=font) for c in text]
    total = sum(widths) + spacing * max(0, len(text) - 1)
    if anchor_center:
        x -= total / 2
    for c, w in zip(text, widths):
        draw.text((x, y), c, font=font, fill=fill)
        x += w + spacing
    return total


def _wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for word in str(text).split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _es_lines(text, max_chars):
    """Corta por frases (no por palabras) para que las escenas tengan sentido."""
    parts = re.split(r"(?<=[.!?…])\s+", str(text).strip())
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if len(p) <= max_chars or not out:
            out.append(p)
        else:
            # frase muy larga: se parte por comas y luego por palabras
            for chunk in re.split(r"(?<=[,;:])\s+", p):
                if out and len(out[-1]) + len(chunk) + 1 <= max_chars:
                    out[-1] += " " + chunk
                else:
                    out.append(chunk)
    return out or [str(text)[:max_chars]]


# ----------------------------------------------------------------------------- guion
_PLAN_PROMPT = """Eres guionista de shorts virales en español (estilo documental, voz en off).
Escribe un guion de {seconds} segundos sobre este tema: {tema}

Formato: {fmt_label} - {hint}
{series_line}

Estructura obligatoria de las {n} escenas:
1. GANCHO: la primera frase tiene que detener el scroll (dato imposible, pregunta o contradicción).
2. CONTEXTO: quién, dónde y cuándo, en una frase.
3-{n2}. DESARROLLO: los hechos, uno por escena, con un detalle concreto (número, nombre, fecha). Cada escena debe terminar dejando curiosidad por la siguiente.
{n}. GIRO + CIERRE: revelación final y una frase que provoque comentar o compartir. {cta_line}

Reglas:
- Español neutro, frases cortas, cero relleno.
- "narra" es lo que dice la voz: entre 14 y 20 palabras por escena, máximo 2 frases.
- "texto" es el rótulo grande en pantalla: máximo 5 palabras, en MAYÚSCULAS, sin punto final.
- "key" es la parte de "texto" que se resalta: 1 a 3 palabras y debe estar dentro de "texto".
- Si no conoces los nombres, fechas o lugares reales del caso, NO los inventes: di "un hombre", "una ciudad", "hace años". Nunca inventes un dato que suene verificable.
- No pongas el nombre del canal ni frases de relleno tipo "suscríbete".

Devuelve SOLO este JSON, sin explicación:
{{"title": "titular de 6 a 10 palabras", "scenes": [{{"texto": "...", "key": "...", "narra": "..."}}], "hashtags": ["#tema", "#tema2", "#tema3"]}}"""

DEFAULT_CTA = "Sigue para la próxima parte."
def _parse_plan(text):
    m = re.search(r"\{.*\}", str(text), re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    scenes = d.get("scenes")
    if not isinstance(scenes, list) or len(scenes) < 2:
        return None
    clean = []
    for sc in scenes[:MAX_SCENES]:
        if not isinstance(sc, dict):
            continue
        narra = " ".join(str(sc.get("narra") or "").split())
        texto = " ".join(str(sc.get("texto") or "").split()).upper()
        if len(narra) < 12 or not texto:
            continue
        texto = texto[:70]
        key = " ".join(str(sc.get("key") or "").split()).upper()[:40]
        if key and _norm(key) not in _norm(texto):
            key = ""
        clean.append({"texto": texto, "key": key, "narra": narra[:400]})
    if len(clean) < 2:
        return None
    tags = [str(t) for t in (d.get("hashtags") or []) if str(t).startswith("#")][:6]
    return {"title": str(d.get("title") or "").strip()[:100], "scenes": clean, "hashtags": tags}


_STOP = {
    "que", "con", "por", "para", "los", "las", "del", "una", "uno", "unos", "unas", "este", "esta",
    "esto", "estos", "estas", "como", "pero", "sus", "mas", "muy", "sin", "sobre", "entre", "cuando",
    "donde", "porque", "todo", "toda", "todos", "todas", "hay", "era", "fue", "son", "ser", "esta",
    "estan", "tiene", "tienen", "hace", "hacen", "puede", "pueden", "solo", "aun", "tambien", "cada",
    "desde", "hasta", "ahora", "entonces", "despues", "antes", "mismo", "misma", "otra", "otro",
    "nada", "algo", "alguien", "nadie", "cosa", "cosas", "vez", "veces", "aqui", "alli", "asi",
}


def _key_words(text, n=4):
    """Palabras con peso del texto (sin muletillas), en el orden en que aparecen."""
    words = [w for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", str(text))]
    out = []
    for w in words:
        lw = w.lower()
        if len(lw) > 2 and lw not in _STOP:
            out.append(w)
    return out[:n]


def plan_from_script(script):
    """Guion escrito a mano: se corta por frases y se arman las escenas."""
    chunks = _es_lines(script, 170)
    if len(chunks) > MAX_SCENES:
        # agrupa para no pasar del máximo
        size = math.ceil(len(chunks) / MAX_SCENES)
        chunks = [" ".join(chunks[i:i + size]) for i in range(0, len(chunks), size)]
    scenes = []
    for c in chunks:
        words = _key_words(c, 3)
        if len(words) < 2:
            words = [w for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", c) if len(w) > 2][:3]
        texto = " ".join(words).upper() or "HISTORIA REAL"
        key = words[0].upper() if words else ""
        scenes.append({"texto": texto, "key": key, "narra": c})
    first = " ".join(script.split())[:100]
    return {"title": first, "scenes": scenes[:MAX_SCENES], "hashtags": []}


def make_plan(tema, script, fmt, seconds, series=None):
    """Devuelve {title, scenes, hashtags}. Usa el guion escrito o le pide uno a la IA."""
    script = (script or "").strip()
    series = series or {}
    episode = max(1, int(series.get("episode") or 1))
    total_episodes = max(1, int(series.get("total_episodes") or series.get("episodes") or 1))
    serie_name = " ".join(str(series.get("name") or "").split())[:80]
    cta = " ".join(str(series.get("cta") or DEFAULT_CTA).split())[:140]
    series_line = ""
    if serie_name or total_episodes > 1 or episode > 1:
        series_line = f"Serie: {serie_name or tema}. Episodio {episode} de {total_episodes}. Mantén continuidad y deja gancho para el siguiente episodio."
    cta_line = f"Incluye un CTA corto al final: \"{cta}\""
    if script:
        print("  Guion: usando el que escribiste a mano", flush=True)
        plan = plan_from_script(script)
    else:
        import llm
        n = max(5, min(MAX_SCENES, round(seconds / 6)))   # cada escena dura ~6 s de voz; así el video llega a la duración pedida
        prompt = _PLAN_PROMPT.format(seconds=seconds, tema=tema, fmt_label=FORMATS[fmt]["label"],
                                     hint=FORMATS[fmt]["hint"], n=n, n2=n - 1,
                                     series_line=series_line, cta_line=cta_line)
        print("  Guion: pidiéndole la historia a la IA...", flush=True)
        try:
            plan = llm.ask(prompt, check=_parse_plan)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError("La IA no pudo escribir el guion ahora. Pega un guion a mano y vuelve a intentar.") from e
        print(f"  Guion: {len(plan['scenes'])} escenas - {plan['title'][:60]}", flush=True)

    # Metadata de serie/CTA
    plan["episode"] = episode
    plan["total_episodes"] = total_episodes
    plan["series_name"] = serie_name
    plan["cta"] = cta
    if episode > 1 or total_episodes > 1:
        plan["title"] = (f"{serie_name or plan.get('title') or tema} - Parte {episode}/{total_episodes}").strip()[:100]
    # Asegura CTA al final en videos de serie/monetización
    scenes = plan.get("scenes") or []
    if scenes and cta:
        last_narra = str(scenes[-1].get("narra") or "").lower()
        cta_low = cta.lower()
        if cta_low[:18] not in last_narra:
            if episode < total_episodes:
                extra = f" {cta} Parte {episode + 1} muy pronto."
            else:
                extra = f" {cta}"
            scenes[-1]["narra"] = (str(scenes[-1].get("narra") or "").strip() + extra).strip()[:420]
            if not scenes[-1].get("texto"):
                scenes[-1]["texto"] = "PARTE SIGUIENTE" if episode < total_episodes else "SIGUEME"
            if not scenes[-1].get("key"):
                scenes[-1]["key"] = "SIGUIENTE" if episode < total_episodes else "SIGUEME"
        plan["scenes"] = scenes
    return plan


# ----------------------------------------------------------------------------- imágenes
def _vgrad(size, top, bottom):
    from PIL import Image
    w, h = size
    bar = Image.new("RGB", (1, h))
    px = bar.load()
    for y in range(h):
        k = y / max(1, h - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3))
    return bar.resize((w, h), Image.BILINEAR)


def _vignette(size, strength=200):
    from PIL import Image, ImageFilter
    sw, sh = 120, 213
    im = Image.new("L", (sw, sh))
    px = im.load()
    cx, cy = (sw - 1) / 2, (sh - 1) / 2
    maxd = math.hypot(cx, cy)
    for y in range(sh):
        for x in range(sw):
            d = math.hypot(x - cx, y - cy) / maxd
            px[x, y] = max(0, min(255, int(strength * max(0.0, d - 0.35) ** 1.6)))
    return im.resize(size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(60))


def _grain(size, amount=16):
    from PIL import Image
    rnd = random.Random(7)
    small = Image.new("L", (135, 240))
    small.putdata([rnd.randint(0, 255) for _ in range(135 * 240)])
    return small.resize(size, Image.NEAREST).point(lambda v: abs(v - 128) * amount // 128)


def _draw_misterio(im, d):
    from PIL import Image, ImageDraw, ImageFilter
    # corcho / tablero con fotos y cuerdas
    board = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(board)
    photos = [(120, 330, -8), (700, 300, 7), (390, 600, 3)]
    for x, y, ang in photos:
        ph = Image.new("RGBA", (190, 150), (0, 0, 0, 0))
        pd = ImageDraw.Draw(ph)
        pd.rectangle([0, 0, 189, 149], fill=(120, 132, 142, 120))
        pd.rectangle([10, 10, 179, 139], fill=(58, 68, 76, 120))
        pd.rectangle([72, 46, 118, 110], fill=(96, 108, 118, 120))   # silueta
        pd.ellipse([80, 24, 110, 56], fill=(96, 108, 118, 120))
        ph = ph.rotate(ang, expand=True, resample=Image.BICUBIC)
        board.alpha_composite(ph, (x, y))
    string = (208, 52, 58, 210)
    bd.line([(215, 405), (795, 375)], fill=string, width=4)
    bd.line([(215, 405), (485, 675)], fill=string, width=4)
    bd.line([(795, 375), (485, 675)], fill=string, width=4)
    im.alpha_composite(board.filter(ImageFilter.GaussianBlur(0.6)))

    # lámpara cálida
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([W - 420, H - 640, W + 220, H + 120], fill=(255, 185, 106, 52))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))

    # silueta
    sil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sil)
    sd.ellipse([790, 980, 910, 1100], fill=(6, 9, 13, 235))
    sd.rounded_rectangle([748, 1085, 952, 1400], 90, fill=(6, 9, 13, 235))
    im.alpha_composite(sil)


def _draw_historia(im, d):
    from PIL import Image, ImageDraw, ImageFilter
    # sol
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([400, 250, 680, 530], fill=(255, 216, 138, 255))
    im.alpha_composite(sun.filter(ImageFilter.GaussianBlur(1)))
    # capas de papel
    for i, (col, top) in enumerate([((217, 182, 129), 1280), ((193, 154, 99), 1380), ((169, 127, 73), 1470)]):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).pieslice([-260 + i * 60, top, W + 260 - i * 60, top + 900], 180, 360, fill=col + (255,))
        im.alpha_composite(layer)
    # monedas
    for x, y, r in [(830, 1240, 34), (890, 1300, 26)]:
        coin = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(coin)
        cd.ellipse([x - r, y - r, x + r, y + r], fill=(224, 168, 62, 255), outline=(169, 122, 36, 255), width=4)
        im.alpha_composite(coin)


def _draw_ciencia(im, d):
    from PIL import Image, ImageDraw, ImageFilter
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    cx, cy = W // 2, 1080
    for r in (330, 270, 210):
        ld.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(57, 230, 255, 46), width=2)
    # cuerpo translúcido
    ld.rounded_rectangle([cx - 95, cy - 250, cx + 95, cy + 250], 95, fill=(111, 216, 255, 60),
                         outline=(159, 233, 255, 150), width=4)
    ld.ellipse([cx - 34, cy - 30, cx + 34, cy + 40], fill=(255, 122, 61, 200))
    rnd = random.Random(3)
    for _ in range(16):
        x, y = rnd.randint(80, W - 80), rnd.randint(300, 1500)
        r = rnd.choice([2, 3, 4])
        ld.ellipse([x - r, y - r, x + r, y + r], fill=(159, 233, 255, 150))
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.5)))


def _draw_dinero(im, d):
    from PIL import Image, ImageDraw, ImageFilter
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bd.polygon([(W * 0.40, 0), (W * 0.60, 0), (W * 0.92, 1180), (W * 0.08, 1180)], fill=(255, 217, 119, 40))
    im.alpha_composite(beam.filter(ImageFilter.GaussianBlur(26)))
    # escritorio
    desk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(desk)
    dd.rectangle([-40, 1420, W + 40, H], fill=(18, 15, 11, 255))
    dd.rectangle([-40, 1420, W + 40, 1452], fill=(38, 31, 22, 255))
    for x, w_, yy in [(150, 190, 1470), (720, 210, 1500)]:
        for k in range(4):
            dd.rounded_rectangle([x, yy - k * 16, x + w_, yy - k * 16 + 13], 4, fill=(63, 107, 74, 255),
                                 outline=(77, 125, 88, 255))
    # monedas
    for x, y, r in [(390, 1520, 44), (500, 1580, 30)]:
        dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 224, 138, 255), outline=(169, 122, 36, 255), width=5)
    im.alpha_composite(desk)


_DECOR = {"misterio": _draw_misterio, "historia": _draw_historia,
          "ciencia": _draw_ciencia, "dinero": _draw_dinero}


def _title_block(fmt, texto, key):
    """Devuelve (fuente_texto, líneas_texto, fuente_key, líneas_key) que caben en el área."""
    from PIL import Image, ImageDraw
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    maxw, maxh = 880, 700
    # el key va aparte, así que reservamos su espacio
    for size in (104, 96, 88, 80, 72, 66, 60, 54):
        ft = _font(size, "black")
        lines = _wrap(scratch, texto, ft, maxw)
        lh = int(size * 1.12)
        fk = _font(int(size * 0.92), "black")
        klines = _wrap(scratch, key, fk, maxw) if key else []
        kh = int(size * 0.92 * 1.12) * len(klines)
        if (len(lines) * lh + kh) <= maxh and all(scratch.textlength(l, font=ft) <= maxw for l in lines):
            return ft, lines, lh, fk, klines, int(size * 0.92 * 1.12)
    return _font(54, "black"), _wrap(scratch, texto, _font(54, "black"), maxw), 62, \
        _font(50, "black"), _wrap(scratch, key, _font(50, "black"), maxw), 58


def _scene_image(scene, fmt, index, total, out):
    from PIL import Image, ImageDraw
    st = FORMATS[fmt]
    im = _vgrad((W, H), st["bg"][0], st["bg"][1]).convert("RGBA")
    _DECOR[fmt](im, None)
    im.alpha_composite(Image.merge("RGBA", (
        Image.new("L", (W, H), 255), Image.new("L", (W, H), 255), Image.new("L", (W, H), 255),
        _grain((W, H), 12 if fmt != "historia" else 8),
    )))
    im.alpha_composite(Image.merge("RGBA", (
        Image.new("L", (W, H), 0), Image.new("L", (W, H), 0), Image.new("L", (W, H), 0),
        _vignette((W, H), 150 if fmt != "historia" else 60),
    )))

    d = ImageDraw.Draw(im)
    # kicker
    kf = _font(40, "semi")
    _spaced(d, (W // 2, 150), st["kicker"], kf, st["kicker_color"] + (255,), spacing=9)

    texto, key = scene["texto"], scene.get("key") or ""
    ft, lines, lh, fk, klines, kh = _title_block(fmt, texto, key)
    top = 260

    if fmt == "historia":
        # cinta azul girada con el texto dentro
        block_h = len(lines) * lh + kh
        layer = Image.new("RGBA", (W + 140, block_h + 150), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rectangle([40, 40, W + 100, block_h + 70], fill=(39, 65, 86, 255))
        for sx in (40, W + 60):
            ld.polygon([(sx, block_h + 70), (sx + 40, block_h + 70), (sx + 40, block_h + 110)],
                       fill=(20, 34, 47, 255))
        y = 62
        for line in lines:
            wpx = ld.textlength(line, font=ft)
            ld.text(((W + 140 - wpx) / 2, y), line, font=ft, fill=(246, 236, 210, 255))
            y += lh
        for line in klines:
            wpx = ld.textlength(line, font=fk)
            ld.text(((W + 140 - wpx) / 2, y), line, font=fk, fill=(255, 209, 92, 255))
            y += kh // max(1, len(klines))
        layer = layer.rotate(-2, expand=True, resample=Image.BICUBIC)
        if layer.width > W:
            left = (layer.width - W) // 2
            layer = layer.crop((left, 0, left + W, layer.height))
        im.alpha_composite(layer, (0, top - 20))
    else:
        y = top
        for line in lines:
            wpx = d.textlength(line, font=ft)
            d.text(((W - wpx) / 2, y), line, font=ft, fill=st["text"] + (255,))
            y += lh
        for line in klines:
            wpx = d.textlength(line, font=fk)
            x = (W - wpx) / 2
            if st["accent_bg"]:
                d.rounded_rectangle([x - 18, y - 6, x + wpx + 18, y + kh - 8], 10,
                                    fill=st["accent"] + (255,))
            d.text((x, y), line, font=fk, fill=(st["key"] if st["accent_bg"] else st["accent"]) + (255,))
            y += kh

    # barra de progreso discreta
    d.rectangle([0, H - 8, int(W * (index + 1) / max(1, total)), H], fill=st["accent"] + (210,))
    im.convert("RGB").save(out, quality=92)
    return out


# ----------------------------------------------------------------------------- voz
async def _tts(text, voice, mp3):
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH, boundary="WordBoundary")
    words = []
    with open(mp3, "wb") as f:
        async for ev in comm.stream():
            if ev["type"] == "audio":
                f.write(ev["data"])
            elif ev["type"] == "WordBoundary":
                words.append({"w": ev["text"], "start": ev["offset"] / 1e7,
                              "end": (ev["offset"] + ev["duration"]) / 1e7})
    return words


# ----------------------------------------------------------------------------- video
def _dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def _ass_time(t):
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _ass_text(chunk):
    return " ".join(str(w["w"]).replace("{", "(").replace("}", ")").upper() for w in chunk)


def _build_ass(words, path, total):
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n"
            "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Short,Montserrat,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,1,0,1,8,3,2,70,70,300,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines, chunk = [], []

    def flush():
        if not chunk:
            return
        a = chunk[0]["start"]
        b = min(total, chunk[-1]["end"] + 0.25)
        if b - a < 0.30:
            b = a + 0.30
        lines.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},Short,,0,0,0,,{_ass_text(chunk)}")
        chunk.clear()

    for w in words:
        if chunk and (len(chunk) >= 3 or (w["start"] - chunk[0]["start"]) > 1.6
                      or chunk[-1]["w"].endswith((".", "?", "!", ",", "…"))):
            flush()
        chunk.append(w)
    flush()
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def _kenburns(img, seg, seconds, zoom_in=True):
    frames = max(2, round(seconds * FPS))
    z = f"1+0.10*on/{frames}" if zoom_in else f"max(1.001,1.10-0.10*on/{frames})"
    vf = (f"scale=1296:2304:flags=lanczos,"
          f"zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={FPS},setsar=1")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS),
           "-i", str(img), "-vf", vf, "-frames:v", str(frames), "-an",
           "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
           "-pix_fmt", "yuv420p", str(seg)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg no pudo animar una escena: " + (r.stderr or "")[-300:])


def _tts_retry(text, voice, mp3):
    last = None
    for attempt in range(1, 3):
        try:
            words = asyncio.run(_tts(text, voice, mp3))
            if mp3.exists() and mp3.stat().st_size > 1000 and words:
                return words
            last = RuntimeError("la voz llegó vacía")
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  Voz: intento {attempt} falló ({type(e).__name__}: {str(e)[:90]})", flush=True)
    # Respaldo offline: kokoro-onnx (si está instalado). No depende de internet.
    try:
        import extras
        wav = mp3.with_suffix(".wav")
        words = extras.tts(text, voice, wav)
        if words and wav.exists():
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
                                "-c:a", "libmp3lame", "-b:a", "128k", str(mp3)],
                               capture_output=True, timeout=180)
            wav.unlink(missing_ok=True)
            if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 1000:
                print("  Voz: edge-tts falló, usé kokoro-onnx (respaldo offline)", flush=True)
                return words
    except Exception as e:  # noqa: BLE001
        last = e
    raise RuntimeError(f"No pude generar la voz (edge-tts ni kokoro): {str(last)[:160]}")


# ----------------------------------------------------------------------------- proceso
def build(plan, fmt, voice, work, st=None, alive=None, hf_opts=None):
    """Guion -> voz + escenas + subtítulos + MP4 final. Devuelve (ruta, palabras, duración)."""
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    scenes = plan["scenes"]
    words_all, segs, audio = [], [], []
    cursor = 0.0
    ang_acc = 0.0          # la cámara 3D continúa de una escena a la siguiente
    spin_acc = 0.0
    kind_3d = None
    if fmt == "3d" and three_d is not None:
        blob = " ".join([plan.get("title", "")] + [f"{s['texto']} {s['narra']}" for s in scenes])
        kind_3d = three_d.pick_object(blob)
        print(f"  Escena 3D: {kind_3d}", flush=True)
    for i, sc in enumerate(scenes):
        alive()
        mp3 = work / f"voz_{i}.mp3"
        words = _tts_retry(sc["narra"], voice, mp3)
        d = _dur(mp3) or max(1.5, len(sc["narra"].split()) / 2.6)
        for w in words:
            words_all.append({"w": w["w"], "start": cursor + w["start"], "end": cursor + w["end"]})
        if fmt == "3d" and three_d is not None:
            kind = kind_3d or three_d.pick_object(sc.get("texto", ""), sc.get("narra", ""))
            seg = work / f"seg_{i}.mp4"
            three_d.render_segment(seg, d, kind=kind, fmt="3d", index=i, total=len(scenes),
                                   start_ang=ang_acc, spin_phase=spin_acc)
            ang_acc += three_d.ORBIT_SPEED * d
            spin_acc += d
        else:
            img = _scene_image(sc, fmt, i, len(scenes), work / f"escena_{i}.jpg")
            seg = work / f"seg_{i}.mp4"
            _kenburns(img, seg, d, zoom_in=(i % 2 == 0))
        segs.append(seg)
        audio.append(mp3)
        cursor += d
        print(f"    escena {i + 1}/{len(scenes)}: {d:.1f}s · {sc['texto'][:34]}", flush=True)

    # Tarjeta de gancho y de cierre con la paleta del formato (STORY_CARDS=0 o cards=false las apagan).
    hf_opts = hf_opts or {}
    cards = (hyperframes.enabled_for("STORY_CARDS", hf_opts.get("cards"), default=True)
             if hyperframes is not None and hasattr(hyperframes, "enabled_for")
             else (os.environ.get("STORY_CARDS") or "1").strip().lower() in ("1", "true", "si", "sí", "yes"))
    if cards and hyperframes is not None:
        st.begin("tarjetas")
        preset = hf_opts.get("hf_preset") if isinstance(hf_opts.get("hf_preset"), str) else None
        hyperframes.wrap(segs, audio, words_all, title=plan.get("title") or "",
                         kicker=FORMATS[fmt]["kicker"], fmt=fmt,
                         foot_left=FORMATS[fmt]["label"],
                         foot_right=getattr(config, "WATERMARK_TEXT", "") or "Mira hasta el final",
                         preset=preset, work=work)

    st.begin("montaje")
    listing = work / "video.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
    alist = work / "audio.txt"
    alist.write_text("".join(f"file '{a.name}'\n" for a in audio), encoding="utf-8")
    silent = work / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", listing.name, "-c", "copy", str(silent)], cwd=work, check=True, timeout=900)
    audio_m4a = work / "voz.m4a"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", alist.name, "-c:a", "aac", "-b:a", "192k", str(audio_m4a)],
                   cwd=work, check=True, timeout=600)
    total = min(_dur(silent), _dur(audio_m4a))
    subs = work / "subs.ass"
    n = _build_ass(words_all, subs, total)
    print(f"  Montaje: {total:.1f}s · {n} bloques de subtítulos", flush=True)

    st.begin("render final")
    final = work / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent.name, "-i", audio_m4a.name,
                    "-vf", "ass=subs.ass", "-af", "loudnorm=I=-14:LRA=11:TP=-1.5",
                    "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "19",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", final.name],
                   cwd=work, check=True, timeout=1800)
    extras.qa_report(final)
    return final, words_all, total


def process(job):
    sid = job["source_id"]
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    fmt = str(p.get("format") or "misterio").lower()
    if fmt not in FORMATS:
        fmt = "misterio"
    voice = VOICES.get(str(p.get("voice") or DEFAULT_VOICE).lower(), VOICES[DEFAULT_VOICE])
    seconds = max(25, min(90, int(p.get("seconds") or 65)))
    tema = " ".join(str(p.get("tema") or p.get("prompt") or src.get("title") or "").split())[:300]
    script = str(p.get("guion") or p.get("script") or "").strip()[:4000]
    series = {
        "name": " ".join(str(p.get("series") or p.get("serie") or "").split())[:80],
        "episode": max(1, int(p.get("episode") or p.get("parte") or 1)),
        "total_episodes": max(1, int(p.get("total_episodes") or p.get("episodes") or p.get("capitulos") or 1)),
        "cta": " ".join(str(p.get("cta") or DEFAULT_CTA).split())[:140],
    }
    if not tema and not script:
        raise RuntimeError("Falta el tema: escribe de qué va el short.")

    work = Path(config.WORK_DIR) / f"story_{sid[:8]}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    st = logx.Stages()

    def alive():
        if not db.source_exists(sid):
            raise Cancelled()

    try:
        if int(job.get("attempts") or 1) > 1:
            n = db.reset_source_outputs(sid)
            print(f"  Reintento: limpié {n} clip(s) a medias del intento anterior", flush=True)

        st.begin("guion")
        db.set_source(sid, status="analyzing", error=None)
        plan = make_plan(tema, script, fmt, seconds, series=series)
        scenes = plan["scenes"]
        title = plan.get("title") or tema or "Short"
        print(f"  Short {FORMATS[fmt]['label']}: {len(scenes)} escenas · voz {voice}", flush=True)

        st.begin("voz y escenas")
        db.set_source(sid, status="clipping")
        final, words_all, total = build(plan, fmt, voice, work, st=st, alive=alive,
                                        hf_opts={"cards": p.get("cards"), "hf_preset": p.get("hf_preset")})
        alive()

        st.begin("subida")
        cid = str(uuid.uuid4())
        path = f"{sid}/{cid}.mp4"
        db.upload_clip(path, final)
        narra = " ".join(sc["narra"] for sc in scenes)
        narra = " ".join(sc["narra"] for sc in scenes)
        cta = (plan.get("cta") or DEFAULT_CTA).strip()
        ep = int(plan.get("episode") or 1)
        total_ep = int(plan.get("total_episodes") or 1)
        series_name = (plan.get("series_name") or "").strip()
        tags = list(plan.get("hashtags") or FORMATS[fmt]["hashtags"])
        if total_ep > 1 or ep > 1:
            tags = (tags + ["#serie", f"#parte{ep}", "#historia3d"])[:10]
        # Kit de publicación (simple, automático)
        hook = (scenes[0].get("texto") if scenes else title) or title
        titles = [
            title[:100],
            (f"{hook.title()} | Parte {ep}/{total_ep}" if total_ep > 1 else f"{hook.title()}")[:100],
            (f"¿{title.rstrip('?')}?"[:100])
        ]
        # dedupe titles
        seen=set(); titles=[t for t in titles if not (t.lower() in seen or seen.add(t.lower()))]
        desc = f"{title}\n\n{narra[:900]}\n\nCTA: {cta}\n"
        if series_name or total_ep > 1:
            desc += f"Serie: {series_name or title} (Parte {ep}/{total_ep})\n"
        desc += "\nTítulos sugeridos:\n- " + "\n- ".join(titles[:3])
        desc += "\n\n" + " ".join(tags[:10])
        m = {
            "title": title[:100],
            "score": 82,
            "reason": f"IA · Short contado ({FORMATS[fmt]['label']}) con gancho, voz y subtítulos.",
            "abs_start": 0.0,
            "abs_end": _dur(final) or total,
            "description": desc,
        }
        clip_id = db.save_clip(sid, src.get("user_id"), m, path, final.stat().st_size, words_all)
        notify = getattr(db, "notify", None)
        if notify:
            notify(src.get("user_id"), "Short listo", m["title"], url=f"/editor/{clip_id}", tipo="ok", clip_id=clip_id)
        db.set_source(sid, status="done", title=m["title"])
        db.finish_job(job["id"], ok=True)
        print(f"Short listo: {m['title']} ({m['abs_end']:.0f} s) · {st.summary()}", flush=True)
    except Cancelled:
        print(f"  fuente {sid} quitada desde la web, cancelo.", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        jobq.fail(job, e, source_id=sid)
    finally:
        shutil.rmtree(work, ignore_errors=True)
