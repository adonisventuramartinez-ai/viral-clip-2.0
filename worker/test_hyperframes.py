"""Tarjetas HyperFrames: partes rápidas siempre; render real solo con HF_SLOW=1.

Ejecuta: python test_hyperframes.py
      o: HF_SLOW=1 python test_hyperframes.py   (tarda ~40 s y necesita Chrome)
"""
import os
import tempfile
from pathlib import Path

import supa_stub
supa_stub.install()
import hyperframes as hf

ok = 0


def check(name, cond):
    global ok
    assert cond, name
    ok += 1


# ---- texto de la tarjeta
check("frase corta se respeta", hf._sentences("El último engranaje", 7) == "El último engranaje")
check("frase larga se corta en palabras", len(hf._sentences("Nadie creyó que podía hacerlo pero al final lo logró", 4).split()) <= 4)
check("corta en el primer punto", hf._sentences("Uno. Dos. Tres", 8) == "Uno")
check("líneas no pasan del ancho", all(len(l) <= 20 for l in hf._lines("LA CONDENARON A GIRAR EL ULTIMO ENGRANAJE")))
check("máximo 3 líneas", len(hf._lines(" ".join(["PALABRA"] * 30))) <= 3)

# ---- HTML válido y con la composición que espera HyperFrames
with tempfile.TemporaryDirectory() as td:
    work = Path(td)
    hf._plate(work / "plate.jpg", look="warm", seed=3)
    check("placa generada", (work / "plate.jpg").stat().st_size > 30000)
    for look in hf.LOOKS:
        p = work / f"plate_{look}.jpg"
        hf._plate(p, look=look, seed=5)
        check(f"placa {look}", p.exists() and p.stat().st_size > 30000)

    spec = {"kind": "hook", "dur": 2.6, "lines": ["NADIE CREYÓ", "QUE PODÍA", "HACERLO"],
            "accent": True, "kicker": "EL CONTENI2", "foot_left": "Historia"}
    html = hf._html(spec)
    for needle in ('data-composition-id="main"', 'data-width="1080"', 'data-height="1920"',
                   'window.__timelines["main"]', "HACERLO", "gsap.min.js"):
        check(f"html trae {needle}", needle in html)
    check("acento en la última línea", 'class="accent">HACERLO' in html)
    check("texto escapado", "&lt;" in hf._html({**spec, "lines": ["<script>"]}))

# ---- un tema por formato viral (mismas paletas que storyvideo.py)
import storyvideo  # noqa: E402
for fmt in storyvideo.FORMATS:
    check(f"tema {fmt}", fmt in hf.THEMES)
    check(f"look {fmt}", hf.THEMES[fmt]["look"] in hf.LOOKS)
    check(f"cta look {fmt}", hf.THEMES[fmt]["cta_look"] in hf.LOOKS)
check("historia usa tinta oscura", "#22303c" in hf._html({**spec, "fmt": "historia"}))
check("ciencia usa cian", "#39e6ff" in hf._html({**spec, "fmt": "ciencia"}))
for fmt in ("explicativo", "historia_animada", "ia"):
    check(f"tema nuevo {fmt}", fmt in hf.THEMES)
    check(f"look nuevo {fmt}", hf.THEMES[fmt]["look"] in hf.LOOKS)
    check(f"cta look nuevo {fmt}", hf.THEMES[fmt]["cta_look"] in hf.LOOKS)

# ---- presets y control por trabajo / env
for preset in ("cinematic", "punchy", "minimal"):
    check(f"preset {preset}", preset in hf.PRESETS and hf.normalize_preset(preset) == preset)
check("preset inválido vuelve a cinematic", hf.normalize_preset("inexistente") == "cinematic")
check("enabled_for respeta payload False", hf.enabled_for("NO_EXISTE_ENV", False) is False)
check("enabled_for respeta payload True", hf.enabled_for("NO_EXISTE_ENV", True) is True)

# ---- nuevas plantillas: step (oscuro/claro + sello), stat y scene
step_dark = hf._step_html({"n": 2, "total": 4, "titulo": "Escribe <el> gancho", "texto": "Primera frase viral",
                           "fmt": "explicativo", "dur": 4.2, "stamp": "GRATIS", "light": False})
for needle in ('data-composition-id="main"', 'window.__timelines["main"]', "PASO 2", "GRATIS", "Escribe &lt;el&gt; gancho", "#ring-arc"):
    check(f"step oscuro trae {needle}", needle in step_dark)
step_light = hf._step_html({"n": 2, "total": 4, "titulo": "Contraste claro", "texto": "Limpio", "fmt": "explicativo", "light": True})
check("step claro usa fondo blanco y texto oscuro", "rgba(255,255,255,.96)" in step_light and "#0f172a" in step_light and "badge_ink" not in step_light)

stat_doc = hf._stat_html({"headline": "Más retención", "value": 85, "suffix": "%", "subtext": "en 3 s", "fmt": "dinero"})
check("stat trae contador animado", "tl.to(c," in stat_doc and "Más retención" in stat_doc and '"%"' in stat_doc)

scene_doc = hf._scene_html({"text": "Escena animada", "badge": "IA", "fmt": "ia", "dur": 3.5, "seed": 1})
check("scene trae movimiento y badge", "Escena animada" in scene_doc and "IA" in scene_doc and 'window.__timelines["main"]' in scene_doc)

# ---- desplazamiento de subtítulos
ws = [{"w": "hola", "start": 0.5, "end": 1.0}]
hf.shift_word_times(ws, 2.5)
check("shift_word_times desplaza inicio y fin", abs(ws[0]["start"] - 3.0) < 1e-6 and abs(ws[0]["end"] - 3.5) < 1e-6)

# ---- hoja de estilo (reglas/estilo.md)
import estilo_studio  # noqa: E402
st_cfg = estilo_studio.load_style()
check("estilo_studio devuelve preset válido", st_cfg["preset"] in hf.PRESETS)
check("estilo_studio resuelve override", estilo_studio.resolve_style({"hf_preset": "minimal", "hf_contrast": "light", "hf_stamp": "NUEVO"})["contrast"] == "light")

# ---- extras: no revienta aunque falten modelos
import extras  # noqa: E402
st = extras.status()
check("extras.status devuelve las 5 claves", set(st) == {"cortes", "miniatura", "voz", "audio", "QA"})
t = extras._times("uno dos tres", 3.0)
check("tiempos de kokoro: 3 palabras", len(t) == 3)
check("tiempos de kokoro: no pasan del total", t[-1]["end"] <= 3.0 + 1e-6 and t[0]["start"] == 0)

# ---- disponibilidad: no revienta aunque no esté Node
av = hf.available()
print("HyperFrames disponible:", av, "· node:", hf.node_bin() or "no", "· cli:", hf.hf_bin() or "no")

if os.environ.get("HF_SLOW") == "1" and av:
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        card = hf.render_card({"kind": "hook", "dur": 2.0, "lines": ["PRUEBA", "REAL"],
                               "accent": True}, work)
        check("render real devuelve mp4", card is not None and card.stat().st_size > 20000)
        check("duración ~2 s", abs(hf._dur(card) - 2.0) < 0.2)

print(f"TODO OK ({ok} comprobaciones)")
