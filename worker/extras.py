"""Complementos open source del worker, todos opcionales.

Cada función comprueba si su librería está instalada y, si algo falla, devuelve
None / una lista vacía en vez de tumbar el trabajo. Así el worker sigue
funcionando aunque falte un modelo.

  - PySceneDetect  -> cortes de escena de verdad (modo En vivo)
  - rembg          -> recorte del sujeto para miniaturas (fondo desenfocado)
  - kokoro-onnx    -> voz neuronal offline de respaldo si edge-tts falla
  - demucs         -> separa voz y música (limpiar audio de un directo)
  - moondream      -> revisa cuadros y avisa si una escena salió negra

Los dos últimos pesan mucho (torch + modelos). En la VM de 4 GB van apagados
por defecto: se prenden con LIVE_DEMUCS=1 y QA_MOONDREAM=1.
"""
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import config

MODELS = Path(config.WORK_DIR) / "models"
_SESSION = None
_KOKORO = None
_MOON = None

# Kokoro v1.0 (thewh1teagle/kokoro-onnx, MIT). Se bajan una vez al WORK_DIR.
KOKORO_URLS = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}
KOKORO_VOICES = {"mujer": "ef_dora", "mujer2": "ef_dora", "hombre": "em_alex", "hombre2": "em_santa"}


def _env(name, default="0"):
    return str(os.environ.get(name) or default).strip().lower() not in ("0", "off", "no", "false", "")


def _model(name):
    """Ruta del modelo: variable de entorno, /opt (horneado) y WORK_DIR/models."""
    env_key = "KOKORO_VOICES" if name.endswith(".bin") else "KOKORO_MODEL"
    candidates = [os.environ.get(env_key) or "", str(Path("/opt/kokoro") / name), str(MODELS / name)]
    for c in candidates:
        p = Path(c)
        if c and p.exists() and p.stat().st_size > 1000:
            return p
    return None


def _download(name):
    import urllib.request
    MODELS.mkdir(parents=True, exist_ok=True)
    out = MODELS / name
    if out.exists() and out.stat().st_size > 1000:
        return out
    tmp = out.with_suffix(out.suffix + ".part")
    print(f"  Extras: bajando {name} (una sola vez)…", flush=True)
    urllib.request.urlretrieve(KOKORO_URLS[name], tmp)
    tmp.replace(out)
    return out


def status():
    """Qué complementos están disponibles (para el arranque del worker)."""
    out = {}
    for mod, label in (("scenedetect", "cortes"), ("rembg", "miniatura"),
                       ("kokoro_onnx", "voz"), ("demucs", "audio"), ("transformers", "QA")):
        try:
            __import__(mod)
            out[label] = True
        except Exception:  # noqa: BLE001
            out[label] = False
    return out


# --------------------------------------------------------------------- escenas
def cuts(video, threshold=27.0):
    """Segundos donde cambia la escena (PySceneDetect). Vacío si no está instalado."""
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
    except Exception:  # noqa: BLE001
        return []
    try:
        v = open_video(str(video))
        sm = SceneManager()
        sm.add_detector(ContentDetector(threshold=threshold))
        sm.detect_scenes(v, show_progress=False)
        scenes = sm.get_scene_list()
        return [round(s[0].get_seconds(), 2) for s in scenes[1:]]
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: cortes de escena no disponibles ({type(e).__name__}: {str(e)[:90]})", flush=True)
        return []


def _boost_scene(cuts_list, base, lv_scene):
    """Suma los cortes detectados a la pista de cambio de imagen (segundos absolutos)."""
    for t in cuts_list:
        k = int(base + float(t))
        lv_scene[k] = max(0.85, float(lv_scene.get(k) or 0.0))
    return len(cuts_list)


# --------------------------------------------------------------------- rembg
def _rembg():
    global _SESSION
    if _SESSION is None:
        from rembg import new_session
        model = (os.environ.get("REMBG_MODEL") or "u2netp").strip()
        _SESSION = new_session(model)
    return _SESSION


def cutout(image):
    """Devuelve la imagen RGBA sin fondo (o None si rembg no está)."""
    try:
        from rembg import remove
        return remove(image, session=_rembg())
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: recorte no disponible ({type(e).__name__}: {str(e)[:90]})", flush=True)
        return None


def thumb_plate(image):
    """Fondo desenfocado + sujeto nítido, para la miniatura. Si falla, devuelve la imagen tal cual."""
    if not _env("THUMB_CUTOUT", "1"):
        return image
    try:
        from PIL import ImageFilter
        cut = cutout(image)
        if cut is None:
            return image
        bg = image.filter(ImageFilter.GaussianBlur(20))
        bg = bg.point(lambda v: int(v * 0.55))
        bg.paste(cut, (0, 0), cut)
        return bg
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: miniatura sin recorte ({type(e).__name__}: {str(e)[:90]})", flush=True)
        return image


# --------------------------------------------------------------------- kokoro
def kokoro_ready():
    return bool(_model("kokoro-v1.0.onnx") or _env("KOKORO_DOWNLOAD", "0"))


def _kokoro():
    global _KOKORO
    if _KOKORO is None:
        from kokoro_onnx import Kokoro
        model = _model("kokoro-v1.0.onnx") or _download("kokoro-v1.0.onnx")
        voices = _model("voices-v1.0.bin") or _download("voices-v1.0.bin")
        _KOKORO = Kokoro(str(model), str(voices))
    return _KOKORO


def _times(text, total):
    """Tiempos aproximados por palabra (Kokoro no da fronteras)."""
    words = [w for w in str(text).split() if w]
    if not words:
        return []
    weights = [max(1, len(w.strip(".,;:¡!¿?…"))) for w in words]
    acc, out = 0.0, []
    for w, wt in zip(words, weights):
        d = total * wt / sum(weights)
        out.append({"w": w, "start": round(acc, 3), "end": round(min(total, acc + d), 3)})
        acc += d
    return out


def tts(text, voice, out_wav):
    """Voz de respaldo con kokoro-onnx. Devuelve palabras con tiempos o None."""
    try:
        kokoro = _kokoro()
        name = KOKORO_VOICES.get(str(voice or "").lower())
        if not name:
            name = "ef_dora" if any(k in str(voice).lower() for k in ("mujer", "ramona", "female")) else "em_alex"
        samples, rate = kokoro.create(str(text), voice=name, speed=1.0, lang="es")
        out_wav = Path(out_wav)
        with wave.open(str(out_wav), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(int(rate))
            try:
                pcm = (samples * 32767.0).clip(-32768, 32767).astype("int16")
            except Exception:  # noqa: BLE001
                pcm = samples.astype("int16")
            f.writeframes(pcm.tobytes())
        return _times(text, len(samples) / float(rate))
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: voz de respaldo falló ({type(e).__name__}: {str(e)[:110]})", flush=True)
        return None


# --------------------------------------------------------------------- demucs
def separate(video, out_dir):
    """Separa voz y acompañamiento. Devuelve {'vocals': Path, 'no_vocals': Path} o None."""
    try:
        import demucs  # noqa: F401
    except Exception:  # noqa: BLE001
        return None
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals",
                            "-n", "htdemucs", "-o", str(out_dir), str(video)],
                           capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            print(f"  Extras: demucs falló ({r.stderr[-160:]})", flush=True)
            return None
        root = out_dir / "htdemucs" / Path(video).stem
        voc, bg = root / "vocals.wav", root / "no_vocals.wav"
        if voc.exists() and bg.exists():
            return {"vocals": voc, "no_vocals": bg}
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: demucs {type(e).__name__}: {str(e)[:100]}", flush=True)
    return None


def clean_voice(video, out):
    """Sube la voz y baja la música de fondo con demucs. Si falla, devuelve None."""
    if not _env("LIVE_DEMUCS", "0"):
        return None
    stems = separate(video, Path(out).parent / "demucs")
    if not stems:
        return None
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
                        "-i", str(stems["vocals"]), "-i", str(stems["no_vocals"]),
                        "-filter_complex",
                        "[1:a]volume=1.25[voc];[2:a]volume=0.45[bg];"
                        "[voc][bg]amix=inputs=2:duration=longest:dropout_transition=0,"
                        "loudnorm=I=-14:LRA=11:TP=-1.5[a]",
                        "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "160k", "-shortest", str(out)],
                       capture_output=True, text=True, timeout=600)
        if Path(out).exists() and Path(out).stat().st_size > 1000:
            return Path(out)
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: mezcla demucs {type(e).__name__}: {str(e)[:100]}", flush=True)
    return None


# --------------------------------------------------------------------- moondream
def _moondream():
    global _MOON
    if _MOON is None:
        from transformers import AutoModelForCausalLM
        _MOON = AutoModelForCausalLM.from_pretrained(
            os.environ.get("MOONDREAM_MODEL") or "vikhyatk/moondream2",
            trust_remote_code=True, revision=os.environ.get("MOONDREAM_REV") or "2025-01-09")
    return _MOON


def qa_frames(video, times=(1.0,), prompt=None):
    """Pregunta a moondream por unos cuadros. Devuelve lista de respuestas o None."""
    if not _env("QA_MOONDREAM", "0"):
        return None
    try:
        from PIL import Image
        model = _moondream()
        q = prompt or ("Mira este cuadro de un short vertical. Responde en una frase: "
                       "¿se ve bien o está negro, borroso o vacío?")
        out = []
        for t in times:
            tmp = Path(config.WORK_DIR) / "_qa.jpg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{float(t):.2f}",
                            "-i", str(video), "-frames:v", "1", str(tmp)],
                           capture_output=True, timeout=60)
            if not tmp.exists():
                continue
            im = Image.open(tmp).convert("RGB")
            out.append(str(model.query(im, q)))
            tmp.unlink(missing_ok=True)
        return out or None
    except Exception as e:  # noqa: BLE001
        print(f"  Extras: QA visual no disponible ({type(e).__name__}: {str(e)[:100]})", flush=True)
        return None


def qa_report(video, log=print):
    """Revisa 3 cuadros y avisa en el log (nunca cambia el video)."""
    if not _env("QA_MOONDREAM", "0"):
        return None
    dur = 0.0
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nk=1:nw=1", str(video)],
                           capture_output=True, text=True, timeout=60)
        dur = float(r.stdout.strip())
    except Exception:  # noqa: BLE001
        pass
    if not dur:
        return None
    answers = qa_frames(video, (dur * 0.15, dur * 0.5, dur * 0.85))
    if answers:
        for a in answers:
            log(f"  QA visual: {a[:160]}")
    return answers


if __name__ == "__main__":  # utilidad manual: python extras.py video.mp4
    import json
    target = sys.argv[1] if len(sys.argv) > 1 else ""
    print(json.dumps(status(), ensure_ascii=False))
    if target:
        print("cortes:", cuts(target)[:20])
        print("QA:", qa_report(target))
