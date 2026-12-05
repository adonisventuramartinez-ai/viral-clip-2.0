"""Tarjetas cinemáticas animadas con HyperFrames (HTML + GSAP -> MP4, solo CPU).

HyperFrames (https://github.com/heygen-com/hyperframes, Apache-2.0) renderiza una
composición HTML cuadro por cuadro con Chrome headless y FFmpeg. Aquí se usa para
lo que ffmpeg no hace bien: tarjeta de gancho al inicio y tarjeta de cierre, con
tipografía que entra con desenfoque, barrido de luz y grano.

Truco de velocidad: Chrome tarda ~2 s por cuadro con degradados + blur + ruido SVG
en vivo. Por eso el fondo (degradado, rayos, viñeta y grano) se hornea una vez con
PIL y el HTML solo anima transformaciones y opacidad: baja a ~0,28 s por cuadro.

Si Node/HyperFrames no están instalados, `available()` devuelve False y el video
sigue saliendo como antes (sin tarjetas).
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


def enabled():
    return os.environ.get("HYPERFRAMES", "1").strip().lower() not in ("0", "off", "no", "false")


def available():
    """¿Se puede renderizar? (Node 22+, CLI de HyperFrames y FFmpeg)."""
    global _ok
    if _ok is None:
        _ok = bool(enabled() and node_bin() and hf_bin() and shutil.which("ffmpeg"))
    return _ok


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


# --------------------------------------------------------------------- fondo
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
    color = color * vig

    color = color + rng.normal(0, 5.5, (H, W, 1)).astype(np.float32)
    Image.fromarray(np.clip(color, 0, 255).astype(np.uint8)).save(path, quality=93)


# --------------------------------------------------------------------- HTML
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
      tl.fromTo("#sweep", {{ x: 0, opacity: 0 }}, {{ x: {sweep_x}, opacity: 1, duration: 1.1, ease: "power2.inOut" }}, {sweep_at});
      tl.fromTo("#kicker", {{ opacity: 0, y: 24, letterSpacing: "0.85em" }},
        {{ opacity: 1, y: 0, letterSpacing: "0.40em", duration: .7, ease: "power4.out" }}, .08);
      tl.fromTo("#lines", {{ opacity: 0, y: 52, scale: .94, filter: "blur(14px)" }},
        {{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: .85, ease: "power4.out" }}, .26);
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


def _html(spec):
    theme = THEMES.get(str(spec.get("fmt") or "").lower(), {})
    lines = spec.get("lines") or []
    accent = spec.get("accent")
    body = "<br />".join(
        (f'<span class="accent">{html.escape(x)}</span>') if (accent and i == len(lines) - 1) else html.escape(x)
        for i, x in enumerate(lines))
    dur = float(spec.get("dur") or 2.6)
    extra = ""
    if spec.get("kind") == "cta":
        extra = ('tl.fromTo("#lines", { scale: 1 }, { scale: 1.035, duration: ' + f"{dur - 0.6:.2f}" +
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
        zoom0=spec.get("zoom0") or 1.12,
        sweep_x=1400, sweep_at=round(dur * 0.18, 2),
        extra=extra,
    )


# --------------------------------------------------------------------- render
def render_card(spec, work: Path, log=print):
    """Renderiza una tarjeta y devuelve el MP4 (o None si algo falla)."""
    if not available():
        return None
    kind = spec.get("kind") or "hook"
    dur = float(spec.get("dur") or 2.6)
    proj = Path(work) / f"hf_{kind}"
    shutil.rmtree(proj, ignore_errors=True)
    proj.mkdir(parents=True, exist_ok=True)
    try:
        if not _gsap(proj / "gsap.min.js"):
            return None
        _plate(proj / "plate.jpg", look=spec.get("look") or "warm", seed=int(spec.get("seed") or 7))
        (proj / "index.html").write_text(_html(spec), encoding="utf-8")
        out = proj / "card.mp4"
        cmd = [hf_bin(), "render", str(proj), "--fps", str(CARD_FPS),
               "--quality", "looks", "--workers", str(spec.get("workers") or 2),
               "-o", str(out), "--quiet"]
        t0 = time.time()
        r = subprocess.run(cmd, cwd=str(proj), env=_env(), capture_output=True,
                           text=True, timeout=int(spec.get("timeout") or 480))
        if r.returncode != 0 or not out.exists() or out.stat().st_size < 20000:
            tail = ((r.stderr or "") + (r.stdout or ""))[-300:].strip()
            log(f"    Tarjeta {kind}: HyperFrames falló ({tail[:200]})")
            return None
        log(f"    Tarjeta {kind} lista · {dur:.1f}s en {time.time() - t0:.0f}s")
        return out
    except subprocess.TimeoutExpired:
        log(f"    Tarjeta {kind}: se pasó del tiempo, sigo sin tarjeta")
        return None
    except Exception as e:  # noqa: BLE001
        log(f"    Tarjeta {kind}: {str(e)[:160]}")
        return None


def _encode(card: Path, out: Path):
    """Deja la tarjeta con los mismos parámetros que los planos del montaje."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(card),
                    "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1",
                    "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
                    "-pix_fmt", "yuv420p", "-an", str(out)],
                   check=True, timeout=300)


def _silence(out: Path, seconds: float):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "anullsrc=r=48000:cl=mono", "-t", f"{seconds:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "128k", str(out)],
                   check=True, timeout=120)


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


def wrap(segs, audio, words_all, *, title="", kicker="", handle="", foot_left="",
         foot_right="Mira hasta el final", fmt="cine", work, intro_dur=2.6, outro_dur=2.4,
         cta="Sígueme para la siguiente", log=print):
    """Mete tarjeta de gancho al inicio y de cierre al final.

    `fmt` elige la paleta del formato viral (misterio, historia, ciencia, dinero, 3d,
    cine). Modifica las listas del montaje (`segs`, `audio`) y corre los tiempos de
    `words_all` para que los subtítulos sigan cuadrando. Devuelve (intro, outro)
    en segundos; (0, 0) si no se pudo.
    """
    if not available():
        return 0.0, 0.0
    theme = THEMES.get(str(fmt or "cine").lower(), THEMES["cine"])
    watermark = (handle or getattr(config, "WATERMARK_TEXT", "") or "").strip()
    label = (kicker or theme.get("kicker") or watermark.lstrip("@") or "").strip()
    hook = _sentences(title, 7) or "Mira esto"
    intro = render_card({
        "kind": "hook", "dur": intro_dur, "lines": _lines(hook), "fmt": fmt,
        "accent": True, "kicker": label[:24],
        "foot_left": foot_left, "foot_right": foot_right or watermark,
        "look": theme["look"], "seed": 11,
    }, work, log=log)
    closer = render_card({
        "kind": "cta", "dur": outro_dur,
        "lines": _lines(cta, max_len=14, max_lines=2), "fmt": fmt,
        "accent": True, "kicker": (watermark or theme.get("kicker") or "")[:24],
        "look": theme["cta_look"], "seed": 23,
        "foot_left": "", "foot_right": "",
    }, work, log=log)

    got_in = got_out = 0.0
    if intro:
        seg = work / "card_intro.mp4"
        _encode(intro, seg)
        sil = work / "card_intro.mp3"
        got_in = _dur(seg)
        _silence(sil, got_in)
        segs.insert(0, seg)
        audio.insert(0, sil)
        for w in words_all:
            w["start"] += got_in
            w["end"] += got_in
    if closer:
        seg = work / "card_outro.mp4"
        _encode(closer, seg)
        sil = work / "card_outro.mp3"
        got_out = _dur(seg)
        _silence(sil, got_out)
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
