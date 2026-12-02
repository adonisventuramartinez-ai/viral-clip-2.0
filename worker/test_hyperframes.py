"""Tarjetas HyperFrames: partes rápidas siempre; render real solo con HF_SLOW=1.

Ejecuta: python test_hyperframes.py
      o: HF_SLOW=1 python test_hyperframes.py   (tarda ~40 s y necesita Chrome)
"""
import os
import tempfile
from pathlib import Path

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

    spec = {"kind": "hook", "dur": 2.6, "lines": ["NADIE CREYÓ", "QUE PODÍA", "HACERLO"],
            "accent": True, "kicker": "EL CONTENI2", "foot_left": "Historia"}
    html = hf._html(spec)
    for needle in ('data-composition-id="main"', 'data-width="1080"', 'data-height="1920"',
                   'window.__timelines["main"]', "HACERLO", "gsap.min.js"):
        check(f"html trae {needle}", needle in html)
    check("acento en la última línea", 'class="accent">HACERLO' in html)
    check("texto escapado", "&lt;" in hf._html({**spec, "lines": ["<script>"]}))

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
