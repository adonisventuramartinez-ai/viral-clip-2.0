"""Historias animadas: guion JSON -> voz -> escenas por capas -> MP4 9:16 (1080x1920).

Cada escena se compone de tres capas (fondo, protagonista, objeto) que se mueven por
separado. Si existe un PNG/JPG en assets/historias/ se usa; si no, se dibuja por código.
Voz: edge-tts (respaldo kokoro). Guion: llm.ask (Groq en rotación). Montaje: ffmpeg.
"""
import json
import math
import random
import re
import shutil
import subprocess
import unicodedata
import uuid
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import config
import db
import estilo_studio
import extras
import jobq
import logx
from storyvideo import Cancelled, _ass_time, _dur, _tts_retry

try:
    import hyperframes
except Exception:  # noqa: BLE001
    hyperframes = None

W, H, FPS = 1080, 1920, 30
BG_W, BG_H = 1242, 2208                       # margen del 15% para mover la cámara
PAUSE = 0.08                                  # casi sin silencios: el silencio invita a pasar
SHOT = 2.0                                    # duración de cada plano (s)
ASSETS = Path(__file__).resolve().parent / "assets" / "historias"
VOICES = {"hombre": "es-DO-EmilioNeural", "mujer": "es-DO-RamonaNeural"}
DEFAULT_VOICE = "hombre"
DEFAULT_CTA = "Sígueme para más historias"

BACKGROUNDS = ["calle_noche", "habitacion", "cielo", "bosque", "ciudad", "infierno"]
EMOTIONS = ["neutral", "feliz", "triste", "asustado", "enojado"]
OBJECTS = ["contrato", "reloj", "fuego", "puerta", "dinero", "telefono", "corona", "nada"]

DEMO_PLAN = {
    "title": "El trato de vivir para siempre",
    "hook": "Nunca firmes este trato",
    "description": "Le ofrecieron la vida eterna, pero la condición lo cambió todo.",
    "hashtags": ["#historias", "#historiasanimadas", "#misterio", "#cuentos"],
    "scenes": [
        {"narracion": "Le ofrecieron vivir para siempre, a cambio de un trato.", "fondo": "calle_noche", "emocion": "neutral", "objeto": "contrato"},
        {"narracion": "Firmó feliz, creyendo que había ganado.", "fondo": "ciudad", "emocion": "feliz", "objeto": "corona"},
        {"narracion": "Pero vio envejecer a todos los que amaba.", "fondo": "habitacion", "emocion": "triste", "objeto": "reloj"},
        {"narracion": "Y entendió que la eternidad también es una cárcel.", "fondo": "infierno", "emocion": "asustado", "objeto": "fuego"},
    ],
}


# ----------------------------------------------------------------------------- guion
def _clean(value, limit):
    text = " ".join(str(value or "").split())
    return "".join(c for c in text if ord(c) < 0x2190).replace("{", "(").replace("}", ")").replace("\\", "/")[:limit].strip()


def _pick(value, allowed, default):
    v = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().strip().lower().replace(" ", "_")
    return v if v in allowed else default


def validate_plan(data, max_scenes=12, min_scenes=3):
    """Devuelve el guion con el formato fijo y solo assets permitidos, o None si no sirve."""
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        return None
    scenes = []
    for sc in data["scenes"]:
        if not isinstance(sc, dict):
            continue
        narr = _clean(sc.get("narracion"), 220)
        if not narr:
            continue
        scenes.append({
            "narracion": narr,
            "fondo": _pick(sc.get("fondo"), BACKGROUNDS, "calle_noche"),
            "personaje": "protagonista",
            "emocion": _pick(sc.get("emocion"), EMOTIONS, "neutral"),
            "objeto": _pick(sc.get("objeto"), OBJECTS, "nada"),
        })
    if len(scenes) < min_scenes:
        return None
    tags = []
    raw = data.get("hashtags")
    for tag in raw if isinstance(raw, list) else []:
        word = re.sub(r"\W", "", str(tag))[:30].lower()
        if word and "#" + word not in tags:
            tags.append("#" + word)
    title = _clean(data.get("title"), 100) or "Historia animada"
    return {"title": title, "hook": _clean(data.get("hook"), 45) or title[:45],
            "description": _clean(data.get("description"), 300), "hashtags": tags[:6], "scenes": scenes[:max_scenes]}


def _parse_json(text):
    m = re.search(r"\{.*\}", str(text), re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


_HINTS = {
    "fondo": {"infierno": "infierno diablo fuego condena", "bosque": "bosque arbol selva monte", "cielo": "cielo nube dios angel",
              "habitacion": "casa cama cuarto habitacion dormir", "ciudad": "ciudad oficina trabajo edificio"},
    "emocion": {"feliz": "feliz alegr sonri gano perfecto", "triste": "triste llor perdi solo olvid",
                "asustado": "miedo asust terror grit horror", "enojado": "enoj furia rabia odi venganza"},
    "objeto": {"contrato": "trato contrato firm pacto", "reloj": "reloj tiempo anos hora siempre", "fuego": "fuego quem llama",
               "puerta": "puerta entr sali", "dinero": "dinero millon rico plata", "telefono": "telefono llamada mensaje", "corona": "rey reina corona poder"},
}


def plan_from_text(script, title=""):
    """Guion pegado a mano: JSON con el formato fijo, o texto plano partido por frases."""
    if script.lstrip().startswith("{"):
        plan = validate_plan(_parse_json(script), max_scenes=14, min_scenes=1)
        if not plan:
            raise RuntimeError("El guion en JSON no es válido: necesita 'scenes' con 'narracion'.")
        return plan
    scenes = []
    for sentence in re.split(r"(?<=[.!?…])\s+", " ".join(script.split())):
        if not sentence:
            continue
        low = unicodedata.normalize("NFKD", sentence).encode("ascii", "ignore").decode().lower()
        sc = {"narracion": sentence}
        for field, table in _HINTS.items():
            sc[field] = next((k for k, keys in table.items() if re.search(r"\b(" + "|".join(keys.split()) + ")", low)), None)
        if scenes and len(scenes[-1]["narracion"].split()) < 6:       # junta frases muy cortas
            scenes[-1]["narracion"] += " " + sentence
        else:
            scenes.append(sc)
    plan = validate_plan({"title": title, "scenes": scenes}, max_scenes=14, min_scenes=1)
    if not plan:
        raise RuntimeError("El guion está vacío.")
    return plan


def plan_from_ai(tema, seconds=30):
    import llm
    n = max(4, min(12, round(seconds / 4.5)))
    words = round(seconds * 2.4)
    prompt = f"""Eres guionista experto en retención para videos cortos en español neutro (público dominicano).
Devuelve SOLO JSON válido con esta forma:
{{"title":"...","hook":"...","description":"...","hashtags":["#..."],"scenes":[{{"narracion":"...","fondo":"calle_noche","personaje":"protagonista","emocion":"neutral","objeto":"contrato"}}]}}

Retención:
- Exactamente {n} escenas, unas {words} palabras de narración en total ({seconds} segundos).
- Escena 1: máximo 12 palabras, empieza en plena acción con algo imposible o una pérdida. Sin saludos ni "hoy te cuento".
- Deja una pregunta abierta al inicio y no la respondas hasta el final.
- Cada escena agrega un problema nuevo; une con "pero" o "hasta que".
- Frases cortas y concretas. A mitad, una vuelta inesperada.
- La última escena resuelve con un giro que conecte con la primera frase.
- No pidas seguir ni "me gusta": la llamada a la acción se agrega aparte.

Publicación (debe ser fiel a la historia, sin prometer lo que no pasa):
- hook: texto en pantalla de máximo 6 palabras, distinto de la primera frase.
- title: máximo 60 caracteres, con la palabra clave del tema.
- description: 1 o 2 frases con palabras que la gente buscaría, sin revelar el final.
- hashtags: de 4 a 6, específicos del tema.

Assets:
- fondo, solo uno de: {", ".join(BACKGROUNDS)}
- emocion, solo una de: {", ".join(EMOTIONS)}
- objeto, solo uno de: {", ".join(OBJECTS)}
- personaje siempre "protagonista".
- Tema: {tema}
"""
    return llm.ask(prompt, check=lambda t: validate_plan(_parse_json(t), max_scenes=n + 1))


# ----------------------------------------------------------------------------- dibujo
def _asset(folder, name, size):
    for ext in ("png", "jpg"):
        path = ASSETS / folder / f"{name}.{ext}"
        if path.is_file():
            im = Image.open(path).convert("RGBA")
            if folder == "fondos":
                k = max(size[0] / im.width, size[1] / im.height)
                im = im.resize((math.ceil(im.width * k), math.ceil(im.height * k)), Image.LANCZOS)
                x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
                return im.crop((x, y, x + size[0], y + size[1]))
            im.thumbnail(size, Image.LANCZOS)
            return im
    return None


def _gradient(size, top, mid, bottom):
    col = Image.new("RGB", (1, 3))
    for i, c in enumerate((top, mid, bottom)):
        col.putpixel((0, i), c)
    return col.resize(size, Image.BILINEAR).convert("RGBA")


def _glow(img, x, y, radius, color, alpha=150):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([x - radius, y - radius, x + radius, y + radius], fill=color + (alpha,))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius * 0.55)))


def _skyline(d, rnd, base, lo, hi, color, lit):
    x = -20
    while x < BG_W:
        w, h = rnd.randint(110, 210), rnd.randint(lo, hi)
        d.rectangle([x, base - h, x + w, base], fill=color)
        for wy in range(base - h + 30, base - 40, 58):
            for wx in range(x + 22, x + w - 34, 46):
                if rnd.random() < 0.33:
                    d.rectangle([wx, wy, wx + 20, wy + 28], fill=lit)
        x += w + rnd.randint(4, 24)


def _draw_background(name):
    rnd = random.Random(BACKGROUNDS.index(name) + 7)
    size, floor = (BG_W, BG_H), 1600
    sky = {
        "calle_noche": ((8, 12, 38), (30, 40, 92), (62, 58, 108)),
        "habitacion": ((72, 46, 70), (104, 66, 78), (60, 38, 50)),
        "cielo": ((52, 122, 214), (134, 190, 246), (255, 216, 184)),
        "bosque": ((14, 44, 52), (44, 106, 82), (150, 180, 112)),
        "ciudad": ((44, 36, 92), (168, 78, 120), (255, 160, 96)),
        "infierno": ((30, 2, 6), (132, 22, 12), (255, 108, 26)),
    }[name]
    img = _gradient(size, *sky)
    d = ImageDraw.Draw(img, "RGBA")
    if name in ("calle_noche", "ciudad"):
        _glow(img, 930, 420, 150, (255, 236, 190) if name == "calle_noche" else (255, 190, 120))
        d.ellipse([860, 350, 1000, 490], fill=(255, 243, 214, 255))
        _skyline(d, rnd, floor, 420, 760, (40, 36, 84, 255), (255, 206, 120, 150))
        _skyline(d, rnd, floor, 220, 480, (20, 20, 50, 255), (255, 214, 130, 220))
        d.rectangle([0, floor, BG_W, BG_H], fill=(24, 24, 46, 255))
        for row, y in enumerate(range(floor + 24, BG_H, 62)):
            for x in range(-(row % 2) * 60, BG_W, 124):
                d.rounded_rectangle([x + 6, y, x + 116, y + 48], 16, fill=(46, 46, 80, 255))
        if name == "calle_noche":
            d.rectangle([150, 760, 172, floor + 40], fill=(12, 12, 22, 255))
            d.polygon([(110, 760), (212, 760), (196, 690), (126, 690)], fill=(14, 14, 24, 255))
            _glow(img, 161, 745, 190, (255, 196, 96), 170)
            ImageDraw.Draw(img).ellipse([134, 720, 188, 764], fill=(255, 232, 160, 255))
    elif name == "habitacion":
        d.rectangle([330, 430, 910, 1140], fill=(52, 30, 34, 255))
        img.alpha_composite(_gradient((540, 670), (26, 30, 80), (96, 78, 140), (240, 150, 120)), (350, 450))
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([730, 530, 820, 620], fill=(255, 240, 205, 255))
        d.rectangle([610, 450, 630, 1120], fill=(52, 30, 34, 255))
        d.rectangle([350, 775, 890, 795], fill=(52, 30, 34, 255))
        for x in (250, 910):
            d.polygon([(x, 400), (x + 110, 400), (x + 95, 1190), (x + 10, 1190)], fill=(150, 56, 70, 255))
        d.rectangle([0, floor - 90, BG_W, BG_H], fill=(92, 56, 40, 255))
        for x in range(0, BG_W, 150):
            d.line([x, floor - 90, x - 90, BG_H], fill=(60, 34, 26, 255), width=7)
        d.rounded_rectangle([40, 1230, 300, 1560], 24, fill=(70, 42, 34, 255))
        _glow(img, 170, 1120, 200, (255, 180, 90), 140)
        ImageDraw.Draw(img).polygon([(95, 1180), (245, 1180), (215, 1060), (125, 1060)], fill=(255, 208, 130, 255))
    elif name == "cielo":
        _glow(img, 900, 360, 230, (255, 246, 200), 210)
        for _ in range(15):
            x, y, s = rnd.randint(0, BG_W), rnd.randint(200, 1500), rnd.randint(60, 120)
            for dx, dy, r in ((-s, 20, s * 0.75), (0, -20, s), (s, 15, s * 0.8), (0, 30, s)):
                d.ellipse([x + dx - r, y + dy - r * 0.7, x + dx + r, y + dy + r * 0.7], fill=(255, 255, 255, 190))
        for x in range(-100, BG_W + 100, 130):
            r = rnd.randint(110, 180)
            d.ellipse([x - r, floor + 40 - r, x + r, floor + 40 + r], fill=(246, 248, 255, 255))
        d.rectangle([0, floor + 60, BG_W, BG_H], fill=(232, 238, 252, 255))
    elif name == "bosque":
        _glow(img, 700, 620, 300, (220, 255, 190), 110)
        for depth, color, n, base in ((0, (48, 92, 78, 255), 12, floor - 80), (1, (24, 60, 50, 255), 8, floor)):
            for i in range(n):
                x = int(i * BG_W / (n - 1)) + rnd.randint(-50, 50)
                if depth and 330 < x < 910:
                    continue
                h = rnd.randint(520, 860) + depth * 200
                d.rectangle([x - 16, base - 90, x + 16, base], fill=color)
                for k in range(3):
                    y = base - 80 - k * h // 4
                    w = 170 - k * 34 + depth * 40
                    d.polygon([(x - w, y), (x + w, y), (x, y - h // 2)], fill=color)
        d.rectangle([0, floor, BG_W, BG_H], fill=(26, 54, 34, 255))
        for _ in range(500):
            x, y = rnd.randint(0, BG_W), rnd.randint(floor, BG_H)
            d.line([x, y, x + rnd.randint(-8, 8), y - rnd.randint(12, 34)], fill=(72, 130, 70, 220), width=4)
    else:  # infierno
        _glow(img, BG_W // 2, floor - 160, 460, (255, 150, 40), 190)
        d = ImageDraw.Draw(img, "RGBA")
        for base, color, lo, hi in ((floor - 40, (86, 14, 14, 255), 300, 720), (floor + 20, (44, 6, 10, 255), 120, 460)):
            pts = [(-20, base)]
            for x in range(0, BG_W + 160, 150):
                pts += [(x, base - rnd.randint(lo, hi)), (x + 75, base - rnd.randint(30, 120))]
            d.polygon(pts + [(BG_W + 200, base)], fill=color)
        d.rectangle([0, floor, BG_W, BG_H], fill=(34, 8, 8, 255))
        for _ in range(26):
            x, y = rnd.randint(0, BG_W), rnd.randint(floor + 30, BG_H)
            d.line([x, y, x + rnd.randint(50, 140), y + rnd.randint(-30, 30)], fill=(255, 128, 30, 255), width=rnd.randint(4, 10))
    return img


@lru_cache(maxsize=len(BACKGROUNDS))
def background(name):
    return (_asset("fondos", name, (BG_W, BG_H)) or _draw_background(name)).convert("RGB")


INK = (34, 24, 40, 255)


@lru_cache(maxsize=len(EMOTIONS))
def character(emotion):
    """Protagonista (640x1000). Misma ropa, pelo y proporciones; solo cambian cara y brazos."""
    custom = _asset("personajes", f"protagonista_{emotion}", (640, 1000))
    if custom:
        return custom
    k = 2                                                     # se dibuja al doble para suavizar bordes
    im = Image.new("RGBA", (640 * k, 1000 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def S(*v):
        return [x * k for x in v]

    def limb(points, color, width):
        pts = [(x * k, y * k) for x, y in points]
        for col, wd in ((INK, width + 14), (color, width)):
            d.line(pts, fill=col, width=wd * k, joint="curve")
            for x, y in (pts[0], pts[-1]):
                r = wd * k / 2
                d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def oval(box, fill, line=7):
        d.ellipse(S(*box), fill=fill, outline=INK if line else None, width=line * k)

    skin, hoodie, shade = (196, 134, 92, 255), (20, 176, 168, 255), (14, 136, 134, 255)
    for x in (265, 375):                                      # piernas y zapatillas
        limb([(x, 700), (x, 920)], (52, 58, 104, 255), 54)
    for x0 in (210, 345):
        d.rounded_rectangle(S(x0, 905, x0 + 100, 965), 28 * k, fill=(250, 250, 250, 255), outline=INK, width=7 * k)
    arms = {
        "neutral": ([(225, 500), (150, 610), (160, 710)], [(415, 500), (490, 610), (480, 710)]),
        "feliz": ([(225, 500), (125, 430), (100, 320)], [(415, 500), (515, 430), (540, 320)]),
        "triste": ([(228, 510), (195, 640), (215, 740)], [(412, 510), (445, 640), (425, 740)]),
        "asustado": ([(225, 510), (120, 530), (170, 400)], [(415, 510), (520, 530), (470, 400)]),
        "enojado": ([(225, 500), (110, 580), (215, 660)], [(415, 500), (530, 580), (425, 660)]),
    }[emotion]
    d.rounded_rectangle(S(205, 440, 435, 740), 85 * k, fill=hoodie, outline=INK, width=7 * k)
    d.rounded_rectangle(S(255, 610, 385, 690), 30 * k, fill=shade)
    for x in (292, 348):
        limb([(x, 475), (x, 545)], (255, 224, 130, 255), 8)
    for arm in arms:
        limb(arm, hoodie, 50)
        x, y = arm[-1]
        oval((x - 36, y - 36, x + 36, y + 36), skin)

    for x in (148, 448):                                      # orejas
        oval((x, 255, x + 44, 320), skin)
    oval((165, 115, 475, 455), skin)
    hair = (38, 26, 34, 255)
    d.chord(S(158, 92, 482, 360), 180, 360, fill=hair)
    for cx, cy, r in ((200, 180, 52), (260, 125, 62), (335, 108, 66), (405, 135, 60), (450, 195, 46)):
        oval((cx - r, cy - r, cx + r, cy + r), hair, 0)
    d.polygon(S(315, 80, 385, 20, 395, 90), fill=hair)        # mechón característico

    ey = 290
    for i, cx in enumerate((262, 378)):
        inner = 1 if i == 0 else -1                           # hacia el centro de la cara
        big = 50 if emotion == "asustado" else 42
        if emotion == "feliz":
            d.arc(S(cx - 38, ey - 20, cx + 38, ey + 46), 200, 340, fill=INK, width=14 * k)
        else:
            oval((cx - big, ey - big, cx + big, ey + big), (255, 255, 255, 255), 6)
            p = 11 if emotion == "asustado" else 20
            dy = 14 if emotion == "triste" else 0
            oval((cx - p, ey - p + dy, cx + p, ey + p + dy), INK, 0)
            oval((cx + 3, ey - 13 + dy, cx + 13, ey - 3 + dy), (255, 255, 255, 255), 0)
        tilt = {"triste": -22, "asustado": -18, "enojado": 30}.get(emotion, 0)
        y = ey - 72 - (14 if emotion in ("asustado", "feliz") else 0)
        limb([(cx - 34 * inner, y - tilt / 2), (cx + 34 * inner, y + tilt / 2)], hair, 13)
    if emotion == "feliz":
        d.chord(S(262, 320, 378, 425), 0, 180, fill=(110, 30, 44, 255), outline=INK, width=7 * k)
        for cx in (215, 425):
            oval((cx - 24, 342, cx + 24, 372), (226, 110, 100, 255), 0)
    elif emotion == "triste":
        d.arc(S(278, 385, 362, 440), 200, 340, fill=INK, width=10 * k)
        oval((228, 345, 252, 392), (110, 200, 255, 255), 4)
    elif emotion == "asustado":
        oval((288, 357, 352, 430), (110, 30, 44, 255))
        oval((466, 190, 494, 244), (130, 208, 255, 255), 4)
    elif emotion == "enojado":
        d.rounded_rectangle(S(268, 370, 372, 412), 16 * k, fill=(255, 255, 255, 255), outline=INK, width=7 * k)
        d.line(S(268, 391, 372, 391), fill=INK, width=5 * k)
    else:
        limb([(292, 390), (348, 390)], INK, 4)
    return im.resize((640, 1000), Image.LANCZOS)


@lru_cache(maxsize=len(OBJECTS))
def prop(name):
    """Objeto de la escena (360x360, transparente)."""
    if name == "nada":
        return None
    custom = _asset("objetos", name, (360, 360))
    if custom:
        return custom
    im = Image.new("RGBA", (720, 720), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=150)
    if name == "contrato":
        d.rounded_rectangle([160, 70, 560, 650], 26, fill=(250, 240, 212, 255), outline=INK, width=14)
        for y in (60, 630):
            d.rounded_rectangle([130, y, 590, y + 46], 23, fill=(214, 184, 126, 255), outline=INK, width=12)
        for y in range(180, 460, 62):
            d.line([220, y, 500, y], fill=(110, 90, 80, 255), width=14)
        d.line([220, 540, 270, 500, 300, 550, 350, 510, 400, 540], fill=(40, 60, 170, 255), width=12, joint="curve")
        d.ellipse([430, 480, 530, 580], fill=(196, 40, 48, 255), outline=INK, width=10)
    elif name == "reloj":
        d.rounded_rectangle([320, 40, 400, 120], 20, fill=(212, 166, 60, 255), outline=INK, width=12)
        d.ellipse([80, 90, 640, 650], fill=(240, 196, 80, 255), outline=INK, width=16)
        d.ellipse([140, 150, 580, 590], fill=(255, 250, 236, 255), outline=INK, width=10)
        for i in range(12):
            a = i * math.pi / 6
            d.line([360 + 180 * math.cos(a), 370 + 180 * math.sin(a), 360 + 205 * math.cos(a), 370 + 205 * math.sin(a)], fill=INK, width=12)
        d.line([360, 370, 360, 220], fill=INK, width=20)
        d.line([360, 370, 470, 420], fill=(200, 50, 50, 255), width=16)
        d.ellipse([335, 345, 385, 395], fill=INK)
    elif name == "fuego":
        for scale, color in ((1.0, (240, 60, 24, 255)), (0.72, (255, 146, 30, 255)), (0.44, (255, 226, 90, 255))):
            pts = [(360, 30), (440, 210), (540, 150), (610, 400), (540, 610), (360, 690), (180, 610), (110, 400), (200, 200), (260, 290)]
            d.polygon([(360 + (x - 360) * scale, 690 + (y - 690) * scale) for x, y in pts], fill=color)
    elif name == "puerta":
        d.rounded_rectangle([170, 40, 550, 690], 24, fill=(70, 42, 30, 255), outline=INK, width=16)
        d.rectangle([215, 85, 505, 670], fill=(168, 104, 60, 255), outline=INK, width=10)
        for y in (135, 400):
            d.rounded_rectangle([260, y, 460, y + 200], 16, outline=(100, 60, 38, 255), width=16)
        d.ellipse([430, 355, 480, 405], fill=(255, 214, 96, 255), outline=INK, width=8)
    elif name == "dinero":
        for dx, dy in ((60, 250), (30, 180), (0, 110)):
            d.rounded_rectangle([80 + dx, 130 + dy, 580 + dx, 400 + dy], 24, fill=(96, 184, 112, 255), outline=INK, width=14)
        d.ellipse([250, 300, 410, 450], fill=(206, 238, 190, 255), outline=INK, width=10)
        d.text((330, 374), "$", font=font, fill=(30, 110, 60, 255), anchor="mm")
    elif name == "telefono":
        d.rounded_rectangle([190, 30, 530, 690], 60, fill=(36, 40, 56, 255), outline=INK, width=16)
        d.rounded_rectangle([222, 100, 498, 620], 20, fill=(92, 168, 255, 255))
        d.rounded_rectangle([300, 55, 420, 78], 11, fill=(120, 128, 150, 255))
        for y, x in ((170, 250), (290, 300), (410, 250)):
            d.rounded_rectangle([x, y, x + 210, y + 80], 30, fill=(240, 246, 255, 255))
    elif name == "corona":
        d.polygon([(80, 500), (110, 190), (250, 360), (360, 100), (470, 360), (610, 190), (640, 500)], fill=(255, 204, 56, 255), outline=INK, width=16)
        d.rounded_rectangle([80, 480, 640, 590], 24, fill=(240, 176, 40, 255), outline=INK, width=16)
        for x, color in ((200, (220, 50, 80, 255)), (360, (60, 140, 230, 255)), (520, (220, 50, 80, 255))):
            d.ellipse([x - 34, 505, x + 34, 573], fill=color, outline=INK, width=8)
        for x, y in ((110, 190), (360, 100), (610, 190)):
            d.ellipse([x - 34, y - 34, x + 34, y + 34], fill=(255, 226, 110, 255), outline=INK, width=10)
    return im.resize((360, 360), Image.LANCZOS)


@lru_cache(maxsize=1)
def _vignette():
    """Bordes oscuros y degradado inferior: look de cine y subtítulos legibles."""
    radial = Image.radial_gradient("L").resize((W, H)).point(lambda v: max(0, min(190, int((v - 110) * 1.5))))
    lower = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, int((v - 165) * 1.5)))
    black = Image.new("RGBA", (W, H), (6, 4, 14, 255))
    black.putalpha(ImageChops.lighter(radial, lower))
    return black


_PARTICLES = {  # color, velocidad vertical (px/s), tamaño
    "calle_noche": ((255, 214, 150), 28, (2, 5)), "habitacion": ((255, 220, 170), -14, (2, 5)),
    "cielo": ((255, 255, 255), -30, (3, 7)), "bosque": ((214, 255, 120), -22, (3, 7)),
    "ciudad": ((255, 196, 150), -26, (2, 5)), "infierno": ((255, 160, 40), -170, (3, 8)),
}


def frame(scene, index, t, seconds):
    """Un fotograma RGB 1080x1920 de la escena en el instante t."""
    p = min(1.0, t / max(0.1, seconds))
    ease = p * p * (3 - 2 * p)
    zoom = ease if index % 2 == 0 else 1 - ease            # acercar / alejar alternado
    cw = BG_W - (BG_W - W) * zoom * 0.85
    ch = cw * H / W
    shot = int(t // SHOT)                                   # cambio de plano cada ~2 s
    if shot % 2:
        cw, ch = cw * 0.84, ch * 0.84
    pan = 0.5 + (ease - 0.5) * (0.9 if index % 3 == 0 else -0.9)
    x0, y0 = (BG_W - cw) * pan, (BG_H - ch) * 0.6
    img = background(scene["fondo"]).transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BILINEAR).convert("RGBA")

    color, speed, (lo, hi) = _PARTICLES[scene["fondo"]]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))          # capa aparte: así la transparencia se mezcla de verdad
    d = ImageDraw.Draw(layer)
    rnd = random.Random(index * 31 + 5)
    for _ in range(46):
        x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.randint(lo, hi)
        x = (x + 24 * math.sin(t * 1.3 + y)) % W
        y = (y + speed * t) % H
        d.ellipse([x - r, y - r, x + r, y + r], fill=color + (rnd.randint(70, 190),))

    enter = 1 - (1 - min(1.0, t / 0.45)) ** 3
    breathe = 1 + 0.008 * math.sin(t * 3.1)
    char = character(scene["emocion"])
    k = 1.08 + 0.05 * zoom
    char = char.resize((int(char.width * k), int(char.height * k * breathe)), Image.BILINEAR)
    obj = prop(scene["objeto"])
    side = -1 if index % 2 else 1
    cx = W / 2 - side * (130 if obj else 0) - (ease - 0.5) * 40
    if scene["emocion"] == "asustado":
        cx += 6 * math.sin(t * 46)
    ground = 1460 + (1 - enter) * 90
    shadow = char.width * 0.3
    d.ellipse([cx - shadow, ground - 80, cx + shadow, ground - 30], fill=(0, 0, 0, 90))
    img.alpha_composite(layer)
    img.alpha_composite(char, (int(cx - char.width / 2), int(ground - char.height * 0.962)))
    if obj:
        pop = 1 + 0.18 * max(0.0, 1 - abs(t - 0.4) / 0.25)
        o = obj.resize((int(obj.width * pop), int(obj.height * pop)), Image.BILINEAR)
        o = o.rotate(4 * math.sin(t * 1.8), Image.BILINEAR, expand=True)
        ox = W / 2 + side * 300
        oy = 930 + 18 * math.sin(t * 2.2) + (1 - enter) * 160
        _glow_small(img, int(ox), int(oy))
        img.alpha_composite(o, (int(ox - o.width / 2), int(oy - o.height / 2)))
    img.alpha_composite(_vignette())
    out = img.convert("RGB")
    since = t - shot * SHOT
    if shot % 2:                                            # plano cercano: se acerca a la cara
        out = out.transform((W, H), Image.EXTENT, (W * 0.11, H * 0.17, W * 0.89, H * 0.95), Image.BILINEAR)
    if index and t < 0.14:                                  # destello al cambiar de escena
        out = Image.blend(out, Image.new("RGB", out.size, (255, 255, 255)), 0.55 * (1 - t / 0.14))
    elif shot and since < 0.07:
        out = Image.blend(out, Image.new("RGB", out.size, (255, 255, 255)), 0.18)
    return out


@lru_cache(maxsize=1)
def _halo():
    a = Image.radial_gradient("L").resize((620, 620)).point(lambda v: max(0, int((180 - v) * 0.55)))
    halo = Image.new("RGBA", (620, 620), (255, 232, 170, 0))
    halo.putalpha(a)
    return halo


def _glow_small(img, x, y):
    img.alpha_composite(_halo(), (max(0, x - 310), max(0, y - 310)), (max(0, 310 - x), max(0, 310 - y)))


# ----------------------------------------------------------------------------- subtítulos y CTA
_ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Montserrat,100,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,9,4,2,80,80,300,1
Style: Hook,Montserrat,96,&H0000E6FF,&H0000E6FF,&H00101010,&H00101010,-1,0,0,0,100,100,0,0,3,20,0,8,90,90,220,1
Style: CTA,Montserrat,82,&H00101010,&H00101010,&H0000E6FF,&H0000E6FF,-1,0,0,0,100,100,0,0,3,28,0,8,110,110,270,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build_subs(words, path, total, hook="", cta="", cta_start=None):
    """Bloques de hasta 3 palabras, con la palabra que se está diciendo en amarillo."""
    chunks, chunk = [], []
    for w in words:
        if chunk and (len(chunk) >= 3 or sum(len(c["w"]) for c in chunk) + len(w["w"]) > 16
                      or w["start"] - chunk[-1]["end"] > 0.3):
            chunks.append(chunk)
            chunk = []
        chunk.append(w)
    if chunk:
        chunks.append(chunk)
    lines = []
    for ci, ch in enumerate(chunks):
        limit = chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else total
        for i, w in enumerate(ch):
            a = w["start"]
            b = ch[i + 1]["start"] if i + 1 < len(ch) else min(limit, w["end"] + 0.3)
            text = " ".join(("{\\c&H00E6FF&}" + _clean(x["w"], 40).upper() + "{\\c&H00FFFFFF&}") if j == i
                            else _clean(x["w"], 40).upper() for j, x in enumerate(ch))
            if b > a:
                lines.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},Sub,,0,0,0,,{text}")
    if hook:
        lines.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(min(2.5, total))},Hook,,0,0,0,,{{\\fscx70\\fscy70\\t(0,180,\\fscx100\\fscy100)}}{_clean(hook, 45).upper()}")
    if cta and cta_start is not None:
        lines.append(f"Dialogue: 1,{_ass_time(cta_start)},{_ass_time(total)},CTA,,0,0,0,,{{\\fad(200,0)}}{_clean(cta, 90).upper()}")
    path.write_text(_ASS_HEAD + "\n".join(lines) + "\n", encoding="utf-8")
    return len(chunks)


# ----------------------------------------------------------------------------- montaje
def _run(cmd, cwd, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falló: " + (r.stderr or "")[-300:])


def _render_scene(scene, index, seconds, seg):
    """Manda los fotogramas a ffmpeg por una tubería (no se guardan miles de imágenes en disco)."""
    n = max(2, round(seconds * FPS))
    err = seg.with_suffix(".log")
    with open(err, "wb") as log:
        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "19",
             "-pix_fmt", "yuv420p", str(seg)], stdin=subprocess.PIPE, stderr=log)
        try:
            for i in range(n):
                proc.stdin.write(frame(scene, index, i / FPS, n / FPS).tobytes())
            proc.stdin.close()
            code = proc.wait(timeout=600)
        finally:
            if proc.poll() is None:
                proc.kill()
    if code != 0:
        raise RuntimeError("ffmpeg no pudo animar una escena: " + err.read_text(errors="ignore")[-300:])
    return n / FPS


def make_sfx(path, total, scene_starts, rate=48000):
    """Fondo de tensión, golpe inicial y 'whoosh' en cada cambio, generados por código (sin derechos de terceros)."""
    n = int(total * rate)
    t = np.arange(n) / rate
    pulse = 0.65 + 0.35 * np.sin(2 * np.pi * 0.5 * t)
    out = 0.035 * pulse * (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t) + 0.3 * np.sin(2 * np.pi * 110.5 * t))

    def add(start, clip):
        i = int(start * rate)
        if i < n:
            out[i:i + len(clip)] += clip[:n - i]

    boom_t = np.arange(int(0.7 * rate)) / rate
    add(0, 0.5 * np.sin(2 * np.pi * (70 - 30 * boom_t) * boom_t) * np.exp(-5 * boom_t))
    size = int(0.32 * rate)
    noise = np.random.default_rng(7).uniform(-1, 1, size)
    whoosh = 0.16 * np.convolve(noise, np.ones(14) / 14, mode="same") * np.sin(np.linspace(0, np.pi, size)) ** 2 * 3
    for start in scene_starts[1:]:
        add(max(0.0, start - 0.16), whoosh)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())


def build(plan, voice, work, cta=DEFAULT_CTA, st=None, alive=None, hf_opts=None):
    """Guion -> voz + escenas + tarjetas HyperFrames (si aplica) + subtítulos + MP4 final."""
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    hf_opts = hf_opts or {}
    style_cfg = estilo_studio.resolve_style(hf_opts, fallback_preset="cinematic")
    scenes = [dict(s) for s in plan["scenes"]]
    cta = _clean(cta, 90) or DEFAULT_CTA
    last = scenes[-1]
    scenes.append({**last, "narracion": cta, "emocion": "feliz", "objeto": "nada", "cta": True})
    words_all, segs, audio = [], [], []
    cursor, cta_start = 0.0, None
    starts = []
    st.begin("voz y escenas")
    for i, sc in enumerate(scenes):
        alive()
        mp3 = work / f"voz_{i}.mp3"
        words = _tts_retry(sc["narracion"], voice, mp3)
        spoken = _dur(mp3) or max(2.0, len(sc["narracion"].split()) / 2.6)
        seg = work / f"seg_{i}.mp4"
        seconds = _render_scene(sc, i, spoken + PAUSE, seg)
        wav = work / f"voz_{i}.wav"                          # la voz mide exactamente lo mismo que su escena
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3.name, "-af", "apad", "-t", f"{seconds:.4f}",
              "-ar", "48000", "-ac", "2", wav.name], work)
        if sc.get("cta"):
            cta_start = cursor                               # el CTA se ve en su tarjeta, sin subtítulo duplicado
        else:
            words_all += [{"w": w["w"], "start": cursor + w["start"], "end": cursor + w["end"]} for w in words]
        segs.append(seg)
        starts.append(cursor)
        audio.append(wav)
        cursor += seconds
        print(f"    escena {i + 1}/{len(scenes)}: {seconds:.1f}s · {sc['narracion'][:40]}", flush=True)

    # Tarjetas HyperFrames de gancho y cierre (HISTORIA_CARDS=0 o cards=false las apagan).
    use_cards = (hyperframes is not None and hyperframes.enabled_for("HISTORIA_CARDS", hf_opts.get("cards"), default=True))
    if use_cards:
        st.begin("tarjetas")
        got_in, got_out = hyperframes.wrap(
            segs, audio, words_all,
            title=plan.get("hook") or plan.get("title") or "",
            kicker="HISTORIA ANIMADA",
            fmt="historia_animada",
            foot_left="Historia animada",
            foot_right=getattr(config, "WATERMARK_TEXT", "") or "Mira hasta el final",
            cta=cta,
            intro_dur=style_cfg["intro_dur"],
            outro_dur=style_cfg["outro_dur"],
            preset=style_cfg["preset"],
            work=work,
        )
        if got_in > 0:
            starts = [0.0] + [t + got_in for t in starts]
            if cta_start is not None:
                cta_start += got_in
            cursor += got_in
        if got_out > 0:
            cursor += got_out
        # Normalizar silencios MP3 de HyperFrames a WAV 48kHz estéreo para que concat no mezcle codecs
        for idx, a in enumerate(audio):
            if a.suffix.lower() != ".wav":
                wav_path = work / f"{a.stem}.wav"
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.name,
                      "-ar", "48000", "-ac", "2", wav_path.name], work)
                audio[idx] = wav_path

    st.begin("montaje")
    (work / "video.txt").write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
    (work / "audio.txt").write_text("".join(f"file '{a.name}'\n" for a in audio), encoding="utf-8")
    n = build_subs(words_all, work / "subs.ass", cursor, hook=plan.get("hook") or plan.get("title", ""), cta=cta, cta_start=cta_start)
    print(f"  Montaje: {cursor:.1f}s · {n} bloques de subtítulos", flush=True)

    st.begin("render final")
    final = work / "final.mp4"
    make_sfx(work / "sfx.wav", cursor, starts)
    graph = (f"color=c=0xFFE600:s={W}x14:r={FPS}[bar];[0:v]ass=subs.ass[sub];"
             f"[sub][bar]overlay=x='-{W}+{W}*t/{cursor:.3f}':y=0:shortest=1[v];"
             "[1:a][2:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:LRA=11:TP=-1.5[a]")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "video.txt",
          "-f", "concat", "-safe", "0", "-i", "audio.txt", "-i", "sfx.wav",
          "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
          "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "20", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-ar", "48000", "-b:a", "160k", "-t", f"{cursor:.3f}", "-movflags", "+faststart",
          final.name], work, timeout=1800)
    extras.qa_report(final)
    return final, words_all, cursor


# ----------------------------------------------------------------------------- proceso
def process(job):
    sid = job["source_id"]
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    demo = p.get("demo") in (True, 1, "1", "true")
    tema = " ".join(str(p.get("tema") or "").split())[:300]
    script = str(p.get("guion") or "").strip()[:6000]
    seconds = max(15, min(60, int(p.get("seconds") or 30)))
    voice = VOICES.get(str(p.get("voice") or DEFAULT_VOICE).lower(), VOICES[DEFAULT_VOICE])
    cta = str(p.get("cta") or DEFAULT_CTA)
    work = Path(config.WORK_DIR) / f"anim_{sid[:8]}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    st = logx.Stages()

    def alive():
        if not db.source_exists(sid):
            raise Cancelled()

    try:
        if int(job.get("attempts") or 1) > 1:
            db.reset_source_outputs(sid)
        db.set_source(sid, status="analyzing", error=None)
        st.begin("guion")
        if demo:
            plan = validate_plan(DEMO_PLAN)
        elif script:
            plan = plan_from_text(script, title=tema)
        elif tema:
            plan = plan_from_ai(tema, seconds)      # si la IA falla, se reintenta: no se cambia por la demo
        else:
            raise RuntimeError("Falta el tema: escribe de qué va la historia.")
        print(f"  Historia animada: {len(plan['scenes'])} escenas · voz {voice}", flush=True)

        db.set_source(sid, status="clipping")
        final, words_all, total = build(
            plan, voice, work, cta=cta, st=st, alive=alive,
            hf_opts={"cards": p.get("cards"), "hf_preset": p.get("hf_preset"), "hf_contrast": p.get("hf_contrast")},
        )
        alive()

        st.begin("subida")
        path = f"{sid}/{uuid.uuid4()}.mp4"
        db.upload_clip(path, final)
        m = {
            "title": plan["title"],
            "score": 80,
            "reason": "Historia animada con voz y subtítulos.",
            "abs_start": 0.0,
            "abs_end": _dur(final) or total,
            "description": "\n\n".join(x for x in (
                plan.get("description") or plan["scenes"][0]["narracion"], _clean(cta, 90),
                " ".join(plan.get("hashtags") or ["#historias", "#historiasanimadas"])) if x),
        }
        clip_id = db.save_clip(sid, src.get("user_id"), m, path, final.stat().st_size, words_all)
        notify = getattr(db, "notify", None)
        if notify:
            notify(src.get("user_id"), "Historia lista", m["title"], url=f"/editor/{clip_id}", tipo="ok", clip_id=clip_id)
        db.set_source(sid, status="done", title=m["title"])
        db.finish_job(job["id"], ok=True)
        print(f"Historia animada lista: {m['title']} ({m['abs_end']:.0f}s) · {st.summary()}", flush=True)
    except Cancelled:
        print(f"  fuente {sid} quitada desde la web, cancelo.", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        jobq.fail(job, e, source_id=sid)
    finally:
        shutil.rmtree(work, ignore_errors=True)
