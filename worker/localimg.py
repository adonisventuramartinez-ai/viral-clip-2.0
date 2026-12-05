"""Imágenes con IA en TU PC (gratis, sin marca de agua, sin límites): Stable Diffusion por su API local.

Funciona con AUTOMATIC1111 o Forge (los dos hablan /sdapi/v1/txt2img). Se abre en Windows con
`--api --listen --no-half` (la GTX 16xx necesita --no-half) y el worker, que corre dentro de la VM,
lo alcanza en http://10.0.2.2:7860 (la IP del PC visto desde VirtualBox NAT).

Variables (worker/.env):  LOCAL_SD_URL=http://10.0.2.2:7860   (vacío = apagado)
  LOCAL_SD_W / LOCAL_SD_H (512x896), LOCAL_SD_STEPS (22), LOCAL_SD_CFG (6.5), LOCAL_SD_SAMPLER,
  LOCAL_SD_TIMEOUT (900 s por imagen), LOCAL_SD_HIRES=1 para el "hires fix" (más nítido, más lento).
"""
import base64
import json
import os
import urllib.error
import urllib.request

NEGATIVE = ("text, letters, watermark, logo, signature, caption, blurry, lowres, deformed, "
            "extra fingers, extra limbs, bad anatomy, ugly, dark, underexposed")


def url():
    return (os.environ.get("LOCAL_SD_URL") or "").strip().rstrip("/")


def configured():
    return bool(url())


def _int(name, default, lo, hi):
    try:
        return max(lo, min(hi, int(float(os.environ.get(name) or default))))
    except ValueError:
        return default


class LocalImgError(RuntimeError):
    pass


def create_image(prompt, seed=-1, negative=None, w=None, h=None):
    """Devuelve los bytes de un PNG vertical. Lanza LocalImgError con el motivo si algo falla."""
    base = url()
    if not base:
        raise LocalImgError("Falta LOCAL_SD_URL en worker/.env (ej. http://10.0.2.2:7860).")
    body = {
        "prompt": str(prompt)[:900], "negative_prompt": negative or NEGATIVE,
        "width": w or _int("LOCAL_SD_W", 512, 256, 1536), "height": h or _int("LOCAL_SD_H", 896, 256, 1792),
        "steps": _int("LOCAL_SD_STEPS", 22, 4, 60), "seed": int(seed),
        "cfg_scale": float(os.environ.get("LOCAL_SD_CFG") or 6.5),
        "sampler_name": os.environ.get("LOCAL_SD_SAMPLER") or "Euler a",
        "batch_size": 1, "n_iter": 1,
    }
    if (os.environ.get("LOCAL_SD_HIRES") or "0").strip().lower() in ("1", "true", "si", "yes"):
        body.update({"enable_hr": True, "hr_scale": 1.5, "denoising_strength": 0.45, "hr_second_pass_steps": 12})
    req = urllib.request.Request(base + "/sdapi/v1/txt2img", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=_int("LOCAL_SD_TIMEOUT", 900, 30, 3600)) as r:
            data = json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as e:
        raise LocalImgError(f"el generador local respondió {e.code}: {e.read()[:160]!r}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise LocalImgError(f"no alcanzo el generador local en {base} ({type(e).__name__}). "
                            f"¿Está abierto con --api --listen?") from None
    imgs = data.get("images") or []
    if not imgs:
        raise LocalImgError("el generador local no devolvió imagen.")
    png = base64.b64decode(imgs[0].split(",", 1)[-1])
    if len(png) < 2000:
        raise LocalImgError("la imagen llegó vacía (¿falta --no-half en la GTX 16xx? sale negra).")
    return png
