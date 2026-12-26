"""Tarjetas y escenas cinemáticas animadas con HyperFrames (HTML + GSAP -> MP4, solo CPU).

HyperFrames (https://github.com/heygen-com/hyperframes, Apache-2.0) renderiza una
composición HTML cuadro por cuadro con Chrome headless y FFmpeg. Aquí se usa para
lo que ffmpeg no hace bien:
  - Tarjeta de gancho al inicio y tarjeta de cierre (CTA).
  - Escenas animadas por pasos para el modo Explicativo (anillo, barra de progreso,
    tipografía cinética, vidrio translúcido).
  - Tarjetas de dato/estadística con contador animado (GSAP).
  - Escenas ilustradas con zoom/paneo cinematográfico sobre una imagen IA o PIL.

Truco de velocidad: Chrome tarda ~2 s por cuadro con degradados + blur + ruido SVG
en vivo. Por eso el fondo (degradado, rayos, viñeta y grano) se hornea una vez con
PIL y el HTML solo anima transformaciones y opacidad: baja a ~0,28 s por cuadro.

Si Node/HyperFrames no están instalados, `available()` devuelve False y el video
sigue saliendo como antes (fallback automático a FFmpeg/PIL).
"""
import html
import json
import math
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

import config

W, H, FPS = 1080, 1920, 30
CARD_FPS = 30

NODE = os.environ.get("NODE_BIN") or "/opt/node/bin/node"
HF = os.environ.get("HYPERFRAMES_BIN") or "/opt/hf/bin/hyperframes"

_ok = None


# --------------------------------------------------------------------- entorno
def _exe(path, name):
    p = Path(path)
    if p.exists():
        return str(p)
    return shutil.which(name) or ""


def node_bin():
    return _exe(NODE, "node")


def hf_bin():
    return _exe(HF, "hyperframes")


def _truthy(value, default=True):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("0", "off", "no", "false"):
        return False
    if s in ("1", "on", "si", "sí", "yes", "true"):
        return True
    return default


def enabled():
    return _truthy(os.environ.get("HYPERFRAMES", "1"), default=True)


def enabled_for(env_name, payload_opt=None, default=True):
    """¿Deben correr las animaciones HyperFrames para este modo?

    Prioridad: interruptor maestro HYPERFRAMES -> opción por trabajo (`payload_opt`)
    -> variable de entorno del modo (`env_name`) -> `default`.
    """
    if not enabled():
        return False
    if payload_opt is not None:
        return _truthy(payload_opt, default=default)
    return _truthy(os.environ.get(env_name), default=default)


def available():
    """¿Se puede renderizar? (Node 22+, CLI de HyperFrames y FFmpeg)."""
    global _ok
    if _ok is None:
        _ok = bool(enabled() and node_bin() and hf_bin() and shutil.which("ffmpeg"))
    return _ok


def _default_workers():
    try:
        return max(1, min(6, int(os.environ.get("HYPERFRAMES_WORKERS") or 2)))
    except ValueError:
        return 2


def _env():
    e = dict(os.environ)
    node = node_bin()
    if node:
        e["PATH"] = str(Path(node).parent) + os.pathsep + e.get("PATH", "")
    e.setdefault("DO_NOT_TRACK", "1")
    e.setdefault("HYPERFRAMES_TELEMETRY", "0")
    e.setdefault("PUPPETEER_SKIP_DOWNLOAD", "0")
    return e


def _dir():
    p = Path(config.WORK_DIR) / "_hf"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _gsap(target: Path):
    """Copia GSAP del paquete de HyperFrames (funciona sin internet)."""
    if target.exists() and target.stat().st_size > 50000:
        return True
    base = Path(hf_bin()).resolve().parent.parent  # /opt/hf/bin -> /opt/hf
    found = sorted(base.glob("**/gsap@*/dist/gsap.min.js")) if base.exists() else []
    if not found:
        found = sorted(Path("/opt/hf").glob("**/gsap@*/dist/gsap.min.js"))
    if found:
        shutil.copy2(found[-1], target)
        return True
    try:
        urllib.request.urlretrieve(
            "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js", target)
        return target.stat().st_size > 50000
    except Exception as e:  # noqa: BLE001
        print(f"  Tarjetas: sin GSAP local ({e})", flush=True)
        return False


# --------------------------------------------------------------------- presets y paletas
PRESETS = {
    "cinematic": {
        "ease": "power4.out",
        "in_dur": 0.85,
        "blur": "blur(14px)",
        "scale0": 0.94,
        "y0": 52,
        "zoom0": 1.12,
        "sweep_opacity": 1.0,
    },
    "punchy": {
        "ease": "back.out(1.45)",
        "in_dur": 0.50,
        "blur": "blur(6px)",
        "scale0": 0.84,
        "y0": 64,
        "zoom0": 1.16,
        "sweep_opacity": 0.95,
    },
    "minimal": {
        "ease": "power2.out",
        "in_dur": 0.55,
        "blur": "blur(0px)",
        "scale0": 0.98,
        "y0": 26,
        "zoom0": 1.05,
        "sweep_opacity": 0.35,
    },
}


def normalize_preset(preset=None):
    cand = str(preset or os.environ.get("HYPERFRAMES_PRESET") or "cinematic").strip().lower()
    return cand if cand in PRESETS else "cinematic"


LOOKS = {
    "warm": ((255, 146, 44), (255, 196, 120), (9, 5, 3)),
    "ember": ((255, 84, 24), (255, 150, 60), (8, 3, 2)),
    "night": ((70, 120, 255), (150, 200, 255), (3, 5, 10)),
    # un fondo por formato viral (mismos colores que las escenas de storyvideo.py)
    "mystery": ((30, 52, 86), (255, 216, 77), (2, 4, 9)),
    "paper": ((198, 148, 92), (228, 196, 148), (204, 188, 156)),
    "cosmos": ((22, 110, 168), (57, 230, 255), (2, 5, 12)),
    "gold": ((176, 120, 28), (255, 209, 92), (5, 5, 5)),
    "violet": ((96, 58, 190), (172, 126, 255), (3, 2, 7)),
    "toon": ((70, 110, 255), (255, 160, 90), (10, 8, 40)),   # animación 3D: azul vivo + naranja cálido
    # nuevos modos
    "tech": ((14, 126, 182), (80, 255, 210), (5, 10, 24)),   # explicativo
    "studio_light": ((224, 236, 255), (255, 255, 255), (242, 246, 252)),  # contraste claro limpio
    "story": ((184, 104, 38), (255, 224, 120), (10, 8, 18)),  # historia animada
    "ai": ((148, 44, 220), (255, 96, 178), (6, 4, 18)),      # video IA directo
}

# Cada formato viral entra con su propia paleta, como sus escenas.
THEMES = {
    "cine": {"look": "warm", "cta_look": "ember", "hot": "#ff7a1a", "amber": "#ffb35c",
             "ink": "#fff6e9", "foot": "rgba(255,246,233,.74)", "shadow": "0 16px 52px rgba(0,0,0,.62)",
             "kicker": "CINE IA"},
    "pixar": {"look": "toon", "cta_look": "toon", "hot": "#ff5d8f", "amber": "#ffd23f",
              "ink": "#fffaf0", "foot": "rgba(255,250,240,.78)", "shadow": "0 14px 44px rgba(20,10,60,.55)",
              "kicker": "ANIMACIÓN 3D"},
    "misterio": {"look": "mystery", "cta_look": "night", "hot": "#d8323a", "amber": "#ffd84d",
                 "ink": "#f4f7fb", "foot": "rgba(220,232,246,.72)", "shadow": "0 16px 52px rgba(0,0,0,.72)",
                 "kicker": "CASO REAL"},
    "historia": {"look": "paper", "cta_look": "paper", "hot": "#b06a3c", "amber": "#c0603a",
                 "ink": "#22303c", "foot": "rgba(34,48,60,.74)", "shadow": "0 10px 30px rgba(255,255,255,.35)",
                 "kicker": "HISTORIA REAL"},
    "ciencia": {"look": "cosmos", "cta_look": "cosmos", "hot": "#2e8bff", "amber": "#39e6ff",
                "ink": "#eaf6ff", "foot": "rgba(210,240,255,.72)", "shadow": "0 16px 52px rgba(0,0,0,.66)",
                "kicker": "¿QUÉ PASARÍA SI…?"},
    "dinero": {"look": "gold", "cta_look": "gold", "hot": "#e8a01e", "amber": "#ffd15c",
               "ink": "#f7f3e6", "foot": "rgba(247,243,230,.72)", "shadow": "0 16px 52px rgba(0,0,0,.68)",
               "kicker": "DINERO REAL"},
    "3d": {"look": "violet", "cta_look": "violet", "hot": "#7c4dff", "amber": "#b98aff",
           "ink": "#f0f3ff", "foot": "rgba(230,224,255,.72)", "shadow": "0 16px 52px rgba(0,0,0,.66)",
           "kicker": "EN 3D"},
    "explicativo": {"look": "tech", "cta_look": "cosmos", "hot": "#00d4ff", "amber": "#66ffc8",
                    "ink": "#f2fbff", "foot": "rgba(215,245,255,.78)", "shadow": "0 14px 46px rgba(0,12,30,.7)",
                    "kicker": "PASO A PASO"},
    "historia_animada": {"look": "story", "cta_look": "ember", "hot": "#ff9e2c", "amber": "#ffe066",
                         "ink": "#fff8ea", "foot": "rgba(255,244,218,.76)", "shadow": "0 16px 52px rgba(0,0,0,.72)",
                         "kicker": "HISTORIA ANIMADA"},
    "ia": {"look": "ai", "cta_look": "violet", "hot": "#ff4da6", "amber": "#c792ff",
           "ink": "#faf4ff", "foot": "rgba(244,230,255,.76)", "shadow": "0 16px 52px rgba(0,0,0,.70)",
           "kicker": "CREADO CON IA"},
}


def _plate(path: Path, look="warm", seed=7):
    """Fondo cinematográfico 1080x1920: degradado radial, rayos, viñeta y grano."""
    hot, glow, ground = LOOKS.get(look, LOOKS["warm"])
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.40
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / math.hypot(W * 0.62, H * 0.50)
    t = np.clip(1.0 - d, 0.0, 1.0) ** 2

    ang = np.arctan2(yy - cy, xx - cx)
    rays = 0.5 + 0.5 * np.cos(ang * 6.0 + 0.7)
    rays = (rays ** 6) * np.clip(1.0 - d * 0.85, 0.0, 1.0) * 0.55

    glow_lo = np.array(glow, np.float32)
    hot_c = np.array(hot, np.float32)
    base = np.array(ground, np.float32)
    color = base + (hot_c - base) * (t * 0.78)[..., None] + (glow_lo - base) * rays[..., None]
    color = np.clip(color, 0, 255)

    vig = np.clip(1.35 - 1.05 * (d ** 1.6), 0.0, 1.0)[..., None]
    if look == "studio_light":
        # Fondo claro limpio: viñeta suave sin oscurecer esquinas
        vig = np.clip(1.04 - 0.14 * (d ** 1.4), 0.88, 1.0)[..., None]
    color = color * vig

    noise_sigma = 2.0 if look == "studio_light" else 5.5
    color = color + rng.normal(0, noise_sigma, (H, W, 1)).astype(np.float32)
    Image.fromarray(np.clip(color, 0, 255).astype(np.uint8)).save(path, quality=93)


def _prepare_plate(image_path, dest: Path, look="warm", seed=7):
    """Usa una imagen existente (IA/PIL) ajustada a 1080x1920 o hornea una placa PIL."""
    if image_path and Path(image_path).exists():
        try:
            with Image.open(image_path) as im:
                im = im.convert("RGB")
                iw, ih = im.size
                scale = max(W / max(1, iw), H / max(1, ih))
                nw, nh = max(W, round(iw * scale)), max(H, round(ih * scale))
                im = im.resize((nw, nh), Image.LANCZOS)
                left = (nw - W) // 2
                top = (nh - H) // 2
                im.crop((left, top, left + W, top + H)).save(dest, quality=92)
            return True
        except Exception:  # noqa: BLE001
            pass
    _plate(dest, look=look, seed=seed)
    return False


# --------------------------------------------------------------------- HTML: tarjetas gancho/CTA
_TEMPLATE = """<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: #050302;
        font-family: "Montserrat", "DejaVu Sans", sans-serif; }}
      #stage {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
      #plate {{ position: absolute; inset: 0; width: {w}px; height: {h}px; object-fit: cover;
        transform-origin: 50% 42%; }}
      #sweep {{ position: absolute; top: -20%; left: -60%; width: 46%; height: 140%;
        background: linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,236,205,.16) 50%, rgba(255,255,255,0) 100%);
        transform: rotate(9deg); }}
      #copy {{ position: absolute; inset: 0; display: flex; flex-direction: column;
        justify-content: center; padding: 0 92px 130px; }}
      #kicker {{ color: {amber}; font-size: 25px; font-weight: 700; letter-spacing: .40em;
        text-transform: uppercase; margin-bottom: 38px; }}
      #lines {{ color: {ink}; font-weight: 800; text-transform: uppercase;
        font-size: {size}px; line-height: 1.0; letter-spacing: -.028em;
        text-shadow: {shadow}; }}
      #lines .accent {{ color: {amber}; }}
      #bar {{ width: 168px; height: 9px; margin-top: 40px; border-radius: 6px;
        background: linear-gradient(90deg, {hot}, {amber});
        box-shadow: 0 0 34px rgba(255,140,50,.7); transform-origin: 0 50%; }}
      #foot {{ position: absolute; left: 92px; right: 92px; bottom: 126px;
        display: flex; align-items: center; justify-content: space-between;
        color: {foot_ink}; font-size: 25px; font-weight: 600;
        letter-spacing: .16em; text-transform: uppercase; }}
      #foot .dot {{ width: 10px; height: 10px; border-radius: 50%; background: {hot};
        box-shadow: 0 0 18px {hot}; display: inline-block; margin-right: 13px;
        vertical-align: middle; }}
    </style>
  </head>
  <body>
    <div id="stage" data-composition-id="main" data-start="0" data-duration="{dur}"
         data-width="{w}" data-height="{h}" data-fps="{fps}">
      <img id="plate" src="./plate.jpg" />
      <div id="sweep"></div>
      <div id="copy">
        <div id="kicker">{kicker}</div>
        <h1 id="lines">{lines}</h1>
        <div id="bar"></div>
      </div>
      <div id="foot"{foot_style}><div><span class="dot"></span>{foot_left}</div><div>{foot_right}</div></div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#plate", {{ scale: {zoom0} }}, {{ scale: 1, duration: {dur}, ease: "none" }}, 0);
      tl.fromTo("#sweep", {{ x: 0, opacity: 0 }}, {{ x: {sweep_x}, opacity: {sweep_op}, duration: 1.1, ease: "power2.inOut" }}, {sweep_at});
      tl.fromTo("#kicker", {{ opacity: 0, y: 24, letterSpacing: "0.85em" }},
        {{ opacity: 1, y: 0, letterSpacing: "0.40em", duration: .7, ease: "{ease}" }}, .08);
      tl.fromTo("#lines", {{ opacity: 0, y: {y0}, scale: {scale0}, filter: "{blur}" }},
        {{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: {in_dur}, ease: "{ease}" }}, .26);
      tl.fromTo("#bar", {{ scaleX: 0, opacity: 0 }},
        {{ scaleX: 1, opacity: 1, duration: .55, ease: "power3.out" }}, .92);
      tl.fromTo("#foot", {{ opacity: 0, y: 16 }},
        {{ opacity: 1, y: 0, duration: .5, ease: "power2.out" }}, 1.1);
      {extra}
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def _fit(lines):
    """Tamaño de letra según la línea más larga (para que no se salga del ancho)."""
    n = max((len(x) for x in lines), default=8)
    size = int(min(132, max(64, 1250 / max(7, n) * 1.35)))
    return size


def _theme_of(spec):
    return THEMES.get(str(spec.get("fmt") or "").lower(), THEMES["cine"])


def _html(spec):
    theme = _theme_of(spec)
    preset = PRESETS[normalize_preset(spec.get("preset"))]
    lines = spec.get("lines") or []
    accent = spec.get("accent")
    body = "<br />".join(
        (f'<span class="accent">{html.escape(x)}</span>') if (accent and i == len(lines) - 1) else html.escape(x)
        for i, x in enumerate(lines))
    dur = float(spec.get("dur") or 2.6)
    extra = ""
    if spec.get("kind") == "cta":
        extra = ('tl.fromTo("#lines", { scale: 1 }, { scale: 1.035, duration: ' + f"{max(0.4, dur - 0.6):.2f}" +
                 ', ease: "sine.inOut" }, .9);\n      ')
    return _TEMPLATE.format(
        w=W, h=H, fps=CARD_FPS, dur=f"{dur:.2f}",
        kicker=html.escape(spec.get("kicker") or ""),
        lines=body, size=_fit(lines),
        amber=spec.get("amber") or theme.get("amber") or "#ffb35c",
        ink=spec.get("ink") or theme.get("ink") or "#fff6e9",
        hot=spec.get("hot") or theme.get("hot") or "#ff7a1a",
        foot_ink=spec.get("foot") or theme.get("foot") or "rgba(255,246,233,.74)",
        shadow=spec.get("shadow") or theme.get("shadow") or "0 16px 52px rgba(0,0,0,.62)",
        foot_left=html.escape(spec.get("foot_left") or ""),
        foot_right=html.escape(spec.get("foot_right") or ""),
        foot_style="" if (spec.get("foot_left") or spec.get("foot_right")) else ' style="display:none"',
        zoom0=spec.get("zoom0") or preset["zoom0"],
        sweep_x=1400, sweep_at=round(dur * 0.18, 2),
        sweep_op=preset["sweep_opacity"],
        ease=preset["ease"],
        y0=preset["y0"],
        scale0=preset["scale0"],
        blur=preset["blur"],
        in_dur=preset["in_dur"],
        extra=extra,
    )


# --------------------------------------------------------------------- HTML: escena de paso (Explicativo)
_STEP_TEMPLATE = """<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: #040814;
        font-family: "Montserrat", "DejaVu Sans", sans-serif; }}
      #stage {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
      #plate {{ position: absolute; inset: 0; width: {w}px; height: {h}px; object-fit: cover;
        transform-origin: 50% 45%; }}
      #grid {{ position: absolute; inset: 0;
        background-image: linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px),
                          linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px);
        background-size: 96px 96px; opacity: .85; }}
      #sweep {{ position: absolute; top: -20%; left: -60%; width: 42%; height: 140%;
        background: linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,255,255,.14) 50%, rgba(255,255,255,0) 100%);
        transform: rotate(9deg); }}
      #top {{ position: absolute; top: 138px; left: 84px; right: 84px;
        display: flex; align-items: center; justify-content: space-between; }}
      #badge {{ display: inline-flex; align-items: center; gap: 14px;
        padding: 18px 34px; border-radius: 999px;
        background: {hot}; color: {badge_ink}; font-weight: 800;
        font-size: 36px; letter-spacing: .09em; text-transform: uppercase;
        box-shadow: 0 12px 38px rgba(0,0,0,.30); }}
      #kicker {{ color: {amber}; font-size: 26px; font-weight: 700;
        letter-spacing: .24em; text-transform: uppercase; }}
      #center {{ position: absolute; left: 84px; right: 84px; top: 340px;
        display: flex; flex-direction: column; align-items: center; text-align: center; }}
      #ring-wrap {{ position: relative; width: 320px; height: 320px; margin-bottom: 58px;
        display: flex; align-items: center; justify-content: center; }}
      #ring-wrap svg {{ position: absolute; inset: 0; transform: rotate(-90deg); }}
      #num {{ position: relative; z-index: 1; color: {ink}; font-size: 162px; font-weight: 900; line-height: 1;
        text-shadow: {shadow}; }}
      #title {{ color: {ink}; font-size: {title_size}px; font-weight: 800;
        line-height: 1.06; letter-spacing: -.02em; text-transform: uppercase;
        text-shadow: {shadow}; margin-bottom: 44px; max-width: 900px; }}
      #card {{ width: 100%; padding: 48px 52px; border-radius: 34px;
        background: {card_bg}; border: 2px solid {card_border};
        box-shadow: 0 24px 60px rgba(0,0,0,.32); }}
      #body {{ color: {body_ink}; font-size: 46px; font-weight: 600;
        line-height: 1.32; }}
      #stamp {{ display: inline-flex; align-items: center; margin-top: 34px;
        padding: 12px 28px; border-radius: 999px;
        border: 3px solid {amber}; color: {amber};
        font-size: 26px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase;
        background: {stamp_bg}; transform: rotate(-2deg); }}
      #prog {{ position: absolute; left: 84px; right: 84px; bottom: 132px; }}
      #track {{ position: relative; height: 18px; border-radius: 99px;
        background: {track_bg}; overflow: hidden; }}
      #fill {{ position: absolute; inset: 0; width: 100%; height: 100%; border-radius: 99px;
        background: linear-gradient(90deg, {hot}, {amber}); transform-origin: 0 50%; }}
      #dots {{ display: flex; justify-content: space-between; margin-top: 24px; padding: 0 8px; }}
      .dot {{ width: 22px; height: 22px; border-radius: 50%;
        background: {dot_off}; border: 2px solid {dot_border}; }}
      .dot.on {{ background: {amber}; border-color: {amber};
        box-shadow: 0 0 18px {amber}; }}
    </style>
  </head>
  <body>
    <div id="stage" data-composition-id="main" data-start="0" data-duration="{dur}"
         data-width="{w}" data-height="{h}" data-fps="{fps}">
      <img id="plate" src="./plate.jpg" />
      <div id="grid"></div>
      <div id="sweep"></div>
      <div id="top">
        <div id="badge">PASO {step_n}</div>
        <div id="kicker">{kicker}</div>
      </div>
      <div id="center">
        <div id="ring-wrap">
          <svg width="320" height="320" viewBox="0 0 320 320">
            <circle cx="160" cy="160" r="142" fill="{ring_fill}" stroke="{ring_track}" stroke-width="14" />
            <circle id="ring-arc" cx="160" cy="160" r="142" fill="none" stroke="{amber}" stroke-width="14"
              stroke-linecap="round" stroke-dasharray="{circ}" stroke-dashoffset="{circ}" />
          </svg>
          <div id="num">{step_n}</div>
        </div>
        <h1 id="title">{title}</h1>
        <div id="card"><p id="body">{body}</p></div>
        <div id="stamp"{stamp_style}>{stamp}</div>
      </div>
      <div id="prog">
        <div id="track"><div id="fill"></div></div>
        <div id="dots">{dots}</div>
      </div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#plate", {{ scale: {zoom0} }}, {{ scale: 1, duration: {dur}, ease: "none" }}, 0);
      tl.fromTo("#sweep", {{ x: 0, opacity: 0 }}, {{ x: 1450, opacity: {sweep_op}, duration: 1.0, ease: "power2.inOut" }}, 0.15);
      tl.fromTo("#badge", {{ opacity: 0, x: -42, scale: .9 }},
        {{ opacity: 1, x: 0, scale: 1, duration: .45, ease: "{ease}" }}, .05);
      tl.fromTo("#kicker", {{ opacity: 0, x: 32 }},
        {{ opacity: 1, x: 0, duration: .45, ease: "power3.out" }}, .10);
      tl.fromTo("#ring-wrap", {{ opacity: 0, scale: .72 }},
        {{ opacity: 1, scale: 1, duration: .55, ease: "back.out(1.5)" }}, .12);
      tl.fromTo("#ring-arc", {{ strokeDashoffset: {circ} }},
        {{ strokeDashoffset: {ring_end}, duration: {ring_dur}, ease: "power3.out" }}, .20);
      tl.fromTo("#title", {{ opacity: 0, y: {y0}, scale: {scale0}, filter: "{blur}" }},
        {{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: {in_dur}, ease: "{ease}" }}, .25);
      tl.fromTo("#card", {{ opacity: 0, y: 48, scale: .96 }},
        {{ opacity: 1, y: 0, scale: 1, duration: .55, ease: "power3.out" }}, .48);
      tl.fromTo("#stamp", {{ opacity: 0, scale: 1.35, rotation: -8 }},
        {{ opacity: 1, scale: 1, rotation: -2, duration: .42, ease: "back.out(1.7)" }}, .62);
      tl.fromTo("#fill", {{ scaleX: {prog_prev} }},
        {{ scaleX: {prog_cur}, duration: .8, ease: "power2.out" }}, .20);
      tl.fromTo("#ring-wrap", {{ scale: 1 }},
        {{ scale: 1.045, duration: {pulse_dur}, ease: "sine.inOut" }}, .9);
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def _step_html(spec):
    theme = _theme_of(spec)
    preset = PRESETS[normalize_preset(spec.get("preset"))]
    step_n = max(1, int(spec.get("n") or 1))
    total = max(step_n, int(spec.get("total") or step_n))
    dur = max(1.5, float(spec.get("dur") or 4.0))
    title = str(spec.get("titulo") or f"Paso {step_n}")
    body = str(spec.get("texto") or "")
    stamp = str(spec.get("stamp") or "").strip()[:24]
    light = bool(spec.get("light", False))
    circ = round(2 * math.pi * 142, 2)
    prog_prev = round(max(0.0, (step_n - 1) / total), 4)
    prog_cur = round(min(1.0, step_n / total), 4)
    ring_end = round(circ * (1.0 - prog_cur), 2)
    tlen = len(title)
    title_size = int(min(82, max(54, 1500 / max(12, tlen) * 1.1)))
    dots = "".join(
        f'<span class="dot{" on" if i < step_n else ""}"></span>'
        for i in range(total)
    )
    if light:
        ink = "#0f172a"
        hot = spec.get("hot") or "#2563eb"
        amber = spec.get("amber") or "#0ea5e9"
        badge_ink = "#ffffff"
        ring_fill = "rgba(255,255,255,.86)"
        ring_track = "rgba(15,23,42,.12)"
        shadow = "0 8px 24px rgba(15,23,42,.10)"
        card_bg = "rgba(255,255,255,.96)"
        card_border = "rgba(37,99,235,.22)"
        body_ink = "#1e293b"
        track_bg = "rgba(15,23,42,.12)"
        dot_off = "rgba(15,23,42,.16)"
        dot_border = "rgba(15,23,42,.22)"
        stamp_bg = "rgba(255,255,255,.94)"
    else:
        ink = spec.get("ink") or theme["ink"]
        hot = spec.get("hot") or theme["hot"]
        amber = spec.get("amber") or theme["amber"]
        badge_ink = "#051018"
        ring_fill = "rgba(4,10,22,.66)"
        ring_track = "rgba(255,255,255,.18)"
        shadow = spec.get("shadow") or theme["shadow"]
        card_bg = "rgba(6, 12, 26, .74)"
        card_border = "rgba(255,255,255,.18)"
        body_ink = "rgba(242,251,255,.97)"
        track_bg = "rgba(255,255,255,.16)"
        dot_off = "rgba(255,255,255,.22)"
        dot_border = "rgba(255,255,255,.28)"
        stamp_bg = "rgba(6,12,26,.72)"
    return _STEP_TEMPLATE.format(
        w=W, h=H, fps=CARD_FPS, dur=f"{dur:.2f}",
        step_n=step_n,
        kicker=html.escape(spec.get("kicker") or theme.get("kicker") or "PASO A PASO"),
        title=html.escape(title),
        title_size=title_size,
        body=html.escape(body),
        stamp=html.escape(stamp),
        stamp_style="" if stamp else ' style="display:none"',
        hot=hot,
        amber=amber,
        ink=ink,
        badge_ink=badge_ink,
        ring_fill=ring_fill,
        ring_track=ring_track,
        shadow=shadow,
        card_bg=card_bg,
        card_border=card_border,
        body_ink=body_ink,
        track_bg=track_bg,
        dot_off=dot_off,
        dot_border=dot_border,
        stamp_bg=stamp_bg,
        circ=circ,
        ring_end=ring_end,
        ring_dur=f"{min(1.4, max(0.5, dur * 0.4)):.2f}",
        prog_prev=prog_prev,
        prog_cur=prog_cur,
        dots=dots,
        zoom0=preset["zoom0"],
        sweep_op=preset["sweep_opacity"],
        ease=preset["ease"],
        y0=preset["y0"],
        scale0=preset["scale0"],
        blur=preset["blur"],
        in_dur=preset["in_dur"],
        pulse_dur=f"{max(0.5, dur - 1.0):.2f}",
    )


# --------------------------------------------------------------------- HTML: tarjeta de dato / stat animado
_STAT_TEMPLATE = """<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: #05050b;
        font-family: "Montserrat", "DejaVu Sans", sans-serif; }}
      #stage {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
      #plate {{ position: absolute; inset: 0; width: {w}px; height: {h}px; object-fit: cover; }}
      #wrap {{ position: absolute; inset: 0; display: flex; flex-direction: column;
        justify-content: center; align-items: center; text-align: center; padding: 0 90px; }}
      #kicker {{ color: {amber}; font-size: 28px; font-weight: 700; letter-spacing: .34em;
        text-transform: uppercase; margin-bottom: 34px; }}
      #val {{ color: {amber}; font-size: 168px; font-weight: 900; line-height: .95;
        text-shadow: 0 18px 60px rgba(0,0,0,.65); margin-bottom: 32px; }}
      #headline {{ color: {ink}; font-size: 74px; font-weight: 800; line-height: 1.08;
        text-transform: uppercase; text-shadow: {shadow}; margin-bottom: 28px; }}
      #sub {{ color: {foot_ink}; font-size: 38px; font-weight: 600; line-height: 1.35; max-width: 820px; }}
      #bar {{ width: 220px; height: 10px; border-radius: 99px; margin-top: 44px;
        background: linear-gradient(90deg, {hot}, {amber}); transform-origin: 50% 50%; }}
    </style>
  </head>
  <body>
    <div id="stage" data-composition-id="main" data-start="0" data-duration="{dur}"
         data-width="{w}" data-height="{h}" data-fps="{fps}">
      <img id="plate" src="./plate.jpg" />
      <div id="wrap">
        <div id="kicker">{kicker}</div>
        <div id="val">{val_text}</div>
        <h1 id="headline">{headline}</h1>
        <p id="sub">{sub}</p>
        <div id="bar"></div>
      </div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#plate", {{ scale: {zoom0} }}, {{ scale: 1, duration: {dur}, ease: "none" }}, 0);
      tl.fromTo("#kicker", {{ opacity: 0, y: -20 }}, {{ opacity: 1, y: 0, duration: .45, ease: "power3.out" }}, .08);
      tl.fromTo("#val", {{ opacity: 0, scale: .65, y: 40 }}, {{ opacity: 1, scale: 1, y: 0, duration: .65, ease: "back.out(1.6)" }}, .18);
      tl.fromTo("#headline", {{ opacity: 0, y: 44, filter: "{blur}" }},
        {{ opacity: 1, y: 0, filter: "blur(0px)", duration: {in_dur}, ease: "{ease}" }}, .38);
      tl.fromTo("#sub", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: .5, ease: "power2.out" }}, .58);
      tl.fromTo("#bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .55, ease: "power3.out" }}, .68);
      {counter_js}
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def _stat_html(spec):
    theme = _theme_of(spec)
    preset = PRESETS[normalize_preset(spec.get("preset"))]
    dur = max(1.5, float(spec.get("dur") or 3.2))
    raw_val = spec.get("value")
    val_text = html.escape(str(raw_val or ""))
    counter_js = ""
    if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
        prefix = html.escape(str(spec.get("prefix") or ""))
        suffix = html.escape(str(spec.get("suffix") or ""))
        is_float = isinstance(raw_val, float) and raw_val % 1 != 0
        fmt_js = "Math.round(c.n).toLocaleString('es-ES')" if not is_float else "c.n.toFixed(1)"
        counter_js = (
            f'const c = {{ n: 0 }}; const el = document.getElementById("val"); '
            f'tl.to(c, {{ n: {raw_val}, duration: {min(1.2, dur * 0.45):.2f}, ease: "power2.out", '
            f'onUpdate: () => {{ el.textContent = {json.dumps(prefix)} + ({fmt_js}) + {json.dumps(suffix)}; }} }}, .18);'
        )
        val_text = f"{prefix}0{suffix}"
    return _STAT_TEMPLATE.format(
        w=W, h=H, fps=CARD_FPS, dur=f"{dur:.2f}",
        kicker=html.escape(spec.get("kicker") or theme["kicker"]),
        val_text=val_text,
        headline=html.escape(spec.get("headline") or ""),
        sub=html.escape(spec.get("subtext") or ""),
        hot=spec.get("hot") or theme["hot"],
        amber=spec.get("amber") or theme["amber"],
        ink=spec.get("ink") or theme["ink"],
        foot_ink=spec.get("foot") or theme["foot"],
        shadow=spec.get("shadow") or theme["shadow"],
        zoom0=preset["zoom0"],
        blur=preset["blur"],
        in_dur=preset["in_dur"],
        ease=preset["ease"],
        counter_js=counter_js,
    )


# --------------------------------------------------------------------- HTML: escena ilustrada con movimiento
_SCENE_TEMPLATE = """<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: #04040a;
        font-family: "Montserrat", "DejaVu Sans", sans-serif; }}
      #stage {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
      #plate {{ position: absolute; inset: 0; width: {w}px; height: {h}px; object-fit: cover;
        transform-origin: {origin}; }}
      #shade {{ position: absolute; inset: 0;
        background: linear-gradient(180deg, rgba(0,0,0,.52) 0%, rgba(0,0,0,.12) 40%, rgba(0,0,0,.78) 100%); }}
      #badge {{ position: absolute; top: 120px; left: 82px;
        padding: 14px 30px; border-radius: 999px;
        background: rgba(0,0,0,.48); border: 2px solid {amber};
        color: {amber}; font-size: 28px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }}
      #copy {{ position: absolute; left: 82px; right: 82px; bottom: 250px; }}
      #headline {{ color: {ink}; font-size: {size}px; font-weight: 800; line-height: 1.08;
        text-shadow: 0 12px 40px rgba(0,0,0,.85); }}
      #bar {{ width: 140px; height: 8px; border-radius: 99px; margin-top: 30px;
        background: linear-gradient(90deg, {hot}, {amber}); transform-origin: 0 50%; }}
    </style>
  </head>
  <body>
    <div id="stage" data-composition-id="main" data-start="0" data-duration="{dur}"
         data-width="{w}" data-height="{h}" data-fps="{fps}">
      <img id="plate" src="./plate.jpg" />
      <div id="shade"></div>
      <div id="badge"{badge_style}>{badge}</div>
      <div id="copy">
        <h1 id="headline">{headline}</h1>
        <div id="bar"></div>
      </div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#plate", {{ scale: {s0}, x: {x0}, y: {py0} }},
        {{ scale: {s1}, x: {x1}, y: {py1}, duration: {dur}, ease: "none" }}, 0);
      tl.fromTo("#badge", {{ opacity: 0, y: -18 }}, {{ opacity: 1, y: 0, duration: .45, ease: "power3.out" }}, .1);
      tl.fromTo("#headline", {{ opacity: 0, y: {y0}, filter: "{blur}" }},
        {{ opacity: 1, y: 0, filter: "blur(0px)", duration: {in_dur}, ease: "{ease}" }}, .18);
      tl.fromTo("#bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .55, ease: "power3.out" }}, .42);
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def _scene_html(spec):
    theme = _theme_of(spec)
    preset = PRESETS[normalize_preset(spec.get("preset"))]
    dur = max(1.5, float(spec.get("dur") or 3.5))
    text = str(spec.get("text") or "")
    badge = str(spec.get("badge") or "")
    zoom_in = spec.get("zoom_in", True)
    s0, s1 = (1.03, 1.15) if zoom_in else (1.15, 1.03)
    pan_dir = int(spec.get("seed") or 0) % 3
    x0, x1 = [(-14, 14), (14, -14), (0, 0)][pan_dir]
    py0, py1 = [(0, -10), (-10, 0), (12, -12)][pan_dir]
    size = int(min(74, max(46, 1300 / max(12, len(text) // 2) * 1.15)))
    return _SCENE_TEMPLATE.format(
        w=W, h=H, fps=CARD_FPS, dur=f"{dur:.2f}",
        origin="50% 45%",
        s0=s0, s1=s1, x0=x0, x1=x1, py0=py0, py1=py1,
        badge=html.escape(badge),
        badge_style="" if badge else ' style="display:none"',
        headline=html.escape(text),
        size=size,
        hot=spec.get("hot") or theme["hot"],
        amber=spec.get("amber") or theme["amber"],
        ink=spec.get("ink") or theme["ink"],
        y0=preset["y0"],
        blur=preset["blur"],
        in_dur=preset["in_dur"],
        ease=preset["ease"],
    )


# --------------------------------------------------------------------- render genérico
def _render_html(kind, html_doc, work: Path, *, dur=2.6, look="warm", seed=7,
                 image_path=None, workers=None, timeout=480, log=print):
    if not available():
        return None
    proj = Path(work) / f"hf_{kind}"
    shutil.rmtree(proj, ignore_errors=True)
    proj.mkdir(parents=True, exist_ok=True)
    try:
        if not _gsap(proj / "gsap.min.js"):
            return None
        _prepare_plate(image_path, proj / "plate.jpg", look=look, seed=int(seed or 7))
        (proj / "index.html").write_text(html_doc, encoding="utf-8")
        out = proj / "card.mp4"
        cmd = [hf_bin(), "render", str(proj), "--fps", str(CARD_FPS),
               "--quality", "looks", "--workers", str(workers or _default_workers()),
               "-o", str(out), "--quiet"]
        t0 = time.time()
        r = subprocess.run(cmd, cwd=str(proj), env=_env(), capture_output=True,
                           text=True, timeout=int(timeout or 480))
        if r.returncode != 0 or not out.exists() or out.stat().st_size < 20000:
            tail = ((r.stderr or "") + (r.stdout or ""))[-300:].strip()
            log(f"    Tarjeta {kind}: HyperFrames falló ({tail[:200]})")
            return None
        log(f"    HyperFrames {kind} lista · {dur:.1f}s en {time.time() - t0:.0f}s")
        return out
    except subprocess.TimeoutExpired:
        log(f"    Tarjeta {kind}: se pasó del tiempo, sigo sin ella")
        return None
    except Exception as e:  # noqa: BLE001
        log(f"    Tarjeta {kind}: {str(e)[:160]}")
        return None


def render_card(spec, work: Path, log=print):
    """Renderiza una tarjeta de gancho o cierre y devuelve el MP4 (o None)."""
    return _render_html(
        spec.get("kind") or "hook",
        _html(spec),
        work,
        dur=float(spec.get("dur") or 2.6),
        look=spec.get("look") or _theme_of(spec)["look"],
        seed=int(spec.get("seed") or 7),
        image_path=spec.get("image_path"),
        workers=spec.get("workers"),
        timeout=int(spec.get("timeout") or 480),
        log=log,
    )


def render_step_card(step, *, total, fmt="explicativo", work: Path, dur=4.0,
                     kicker="", preset=None, light=False, stamp="", workers=None, log=print):
    """Renderiza una escena de paso animada con HyperFrames para el modo Explicativo."""
    theme = THEMES.get(str(fmt).lower(), THEMES["explicativo"])
    n = int(step.get("n") or 1)
    spec = {
        "n": n,
        "total": total,
        "titulo": step.get("titulo") or f"Paso {n}",
        "texto": step.get("texto") or "",
        "fmt": fmt,
        "kicker": kicker or theme["kicker"],
        "dur": dur,
        "preset": preset or "punchy",
        "light": light,
        "stamp": stamp,
    }
    look = "studio_light" if light else theme["look"]
    return _render_html(
        f"step_{n}",
        _step_html(spec),
        work,
        dur=float(dur),
        look=look,
        seed=30 + n * 7,
        workers=workers,
        timeout=480,
        log=log,
    )


def render_stat_card(headline, value, *, subtext="", prefix="", suffix="",
                     fmt="dinero", work: Path, dur=3.2, kicker="", preset=None, log=print):
    """Renderiza una tarjeta de dato/número animado (GSAP counter)."""
    theme = THEMES.get(str(fmt).lower(), THEMES["dinero"])
    spec = {
        "headline": headline,
        "value": value,
        "subtext": subtext,
        "prefix": prefix,
        "suffix": suffix,
        "fmt": fmt,
        "kicker": kicker or theme["kicker"],
        "dur": dur,
        "preset": preset or "punchy",
    }
    return _render_html(
        "stat",
        _stat_html(spec),
        work,
        dur=float(dur),
        look=theme["look"],
        seed=53,
        timeout=480,
        log=log,
    )


def render_scene_card(text, *, badge="", image_path=None, fmt="ia", work: Path,
                      dur=3.5, seed=0, zoom_in=True, preset=None, log=print):
    """Renderiza una escena con movimiento Ken Burns y texto cinético (con o sin imagen base)."""
    theme = THEMES.get(str(fmt).lower(), THEMES["ia"])
    spec = {
        "text": text,
        "badge": badge,
        "fmt": fmt,
        "dur": dur,
        "seed": seed,
        "zoom_in": zoom_in,
        "preset": preset,
    }
    return _render_html(
        f"scene_{seed}",
        _scene_html(spec),
        work,
        dur=float(dur),
        look=theme["look"],
        seed=17 + int(seed or 0) * 5,
        image_path=image_path,
        timeout=480,
        log=log,
    )


def encode_segment(card: Path, out: Path):
    """Deja la tarjeta/escena con los mismos parámetros que los planos del montaje."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(card),
                    "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1",
                    "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
                    "-pix_fmt", "yuv420p", "-an", str(out)],
                   check=True, timeout=300)


def make_silence(out: Path, seconds: float):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=48000:cl=mono", "-t", f"{seconds:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "128k", str(out)],
                   check=True, timeout=120)


# Alias internos conservados por compatibilidad con pruebas existentes
_encode = encode_segment
_silence = make_silence


def _sentences(text, limit):
    text = " ".join(str(text or "").split())
    cut = text.split("·")[0].split("|")[0].split(" ¡")[0]
    for sep in (". ", "? ", "! ", ": ", ", "):
        if sep in cut:
            cut = cut.split(sep)[0] + ("" if sep.startswith(",") else ".")
            break
    words = cut.split()
    if len(words) > limit:
        words = words[:limit]
        cut = " ".join(words).rstrip(",;:")
    return cut.strip(" .·|")


def _lines(text, max_len=15, max_lines=3):
    words = text.upper().replace(".", "").replace(",", "").split()
    out, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_len:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
        if len(out) == max_lines:
            break
    if cur and len(out) < max_lines:
        out.append(cur)
    return out or ["SIN TITULO"]


def shift_word_times(words_all, delta):
    """Corre las marcas de tiempo de los subtítulos cuando se antepone una tarjeta de intro."""
    if not delta:
        return
    for w in words_all:
        w["start"] += delta
        w["end"] += delta


def wrap(segs, audio, words_all, *, title="", kicker="", handle="", foot_left="",
         foot_right="Mira hasta el final", fmt="cine", work, intro_dur=2.6, outro_dur=2.4,
         cta="Sígueme para la siguiente", preset=None, workers=None, log=print):
    """Mete tarjeta de gancho al inicio y de cierre al final.

    `fmt` elige la paleta del formato viral (misterio, historia, ciencia, dinero, 3d,
    cine, pixar, explicativo, historia_animada, ia). Modifica las listas del montaje
    (`segs`, `audio`) y corre los tiempos de `words_all` para que los subtítulos sigan
    cuadrando. Devuelve (intro, outro) en segundos; (0, 0) si no se pudo.
    """
    if not available():
        return 0.0, 0.0
    theme = THEMES.get(str(fmt or "cine").lower(), THEMES["cine"])
    use_preset = normalize_preset(preset)
    watermark = (handle or getattr(config, "WATERMARK_TEXT", "") or "").strip()
    label = (kicker or theme.get("kicker") or watermark.lstrip("@") or "").strip()
    hook = _sentences(title, 7) or "Mira esto"
    intro = render_card({
        "kind": "hook", "dur": intro_dur, "lines": _lines(hook), "fmt": fmt,
        "accent": True, "kicker": label[:24],
        "foot_left": foot_left, "foot_right": foot_right or watermark,
        "look": theme["look"], "seed": 11, "preset": use_preset, "workers": workers,
    }, work, log=log)
    closer = render_card({
        "kind": "cta", "dur": outro_dur,
        "lines": _lines(cta, max_len=14, max_lines=2), "fmt": fmt,
        "accent": True, "kicker": (watermark or theme.get("kicker") or "")[:24],
        "look": theme["cta_look"], "seed": 23, "preset": use_preset, "workers": workers,
        "foot_left": "", "foot_right": "",
    }, work, log=log)

    got_in = got_out = 0.0
    if intro:
        seg = work / "card_intro.mp4"
        encode_segment(intro, seg)
        sil = work / "card_intro.mp3"
        got_in = _dur(seg)
        make_silence(sil, got_in)
        segs.insert(0, seg)
        audio.insert(0, sil)
        shift_word_times(words_all, got_in)
    if closer:
        seg = work / "card_outro.mp4"
        encode_segment(closer, seg)
        sil = work / "card_outro.mp3"
        got_out = _dur(seg)
        make_silence(sil, got_out)
        segs.append(seg)
        audio.append(sil)
    return got_in, got_out


def _dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, timeout=120)
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return 0.0
