"""Música de fondo por estado de ánimo y ducking automático.

Sin APIs de pago: usa una biblioteca local (`worker/music/<mood>/*.mp3|wav|m4a|ogg`)
si existe; si no hay pistas, sintetiza un colchón suave con ffmpeg. La música
baja sola cuando alguien habla (sidechaincompress), así que nunca tapa la voz.

Todo es opcional: `apply()` devuelve None si algo falla y el clip sigue igual.
"""
import hashlib
import subprocess
from pathlib import Path

import config

MOODS = ("epico", "alegre", "tenso", "calma", "misterio")
EXTS = (".mp3", ".m4a", ".wav", ".ogg", ".opus", ".flac")
_AUTO_KINDS = {"reality", "juego", "gta", "gta6", "gta_rp", "directo"}

# Frecuencias base por mood (acorde suave de tres notas).
CHORDS = {
    "epico": (110.00, 164.81, 220.00),
    "alegre": (261.63, 329.63, 392.00),
    "tenso": (98.00, 116.54, 146.83),
    "calma": (174.61, 220.00, 261.63),
    "misterio": (82.41, 98.00, 123.47),
}

_MOOD_WORDS = {
    "tenso": ("pelea", "discute", "problema", "enfado", "grita", "traidor", "mentira", "peligro", "miedo", "nunca"),
    "epico": ("increíble", "increible", "victoria", "ganó", "gano", "récord", "record", "explosión", "explosion", "clutch", "épico", "epico"),
    "alegre": ("jaja", "risa", "gracioso", "feliz", "amor", "fiesta", "bueno", "mejor", "bravo", "celebra"),
    "misterio": ("secreto", "nadie", "oscuro", "extraño", "extrano", "desapareció", "desaparecio", "misterio", "oculto"),
    "calma": ("calma", "tranquilo", "reflexión", "reflexion", "paz", "respira", "silencio"),
}


def _norm(text):
    import unicodedata
    t = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def mood_for(profile=None, text="", opts=None):
    """Elige el mood por palabras del clip y, si no hay pistas, por tipo de contenido."""
    t = _norm(text)
    if t:
        best, score = "calma", 0
        for mood, words in _MOOD_WORDS.items():
            n = sum(1 for w in words if _norm(w) in t)
            if n > score:
                best, score = mood, n
        if score:
            return best
    kind = str((profile or {}).get("kind") or "").lower()
    label = str((profile or {}).get("label") or "").lower()
    if "reality" in kind or "reality" in label:
        return "tenso"
    if "juego" in kind or "gta" in kind or "gta" in label:
        return "epico"
    if "entrevista" in kind:
        return "calma"
    return "calma"


def wants(profile=None, opts=None):
    """¿Se pone música? opts.music manda; si no, CLIP_MUSIC (auto/1/0)."""
    opts = opts or {}
    raw = opts.get("music")
    if raw is not None:
        return str(raw).strip().lower() not in ("0", "false", "no", "off", "none", "")
    mode = str(config.CLIP_MUSIC or "auto").lower()
    if mode in ("0", "false", "no", "off"):
        return False
    if mode in ("1", "true", "yes", "on"):
        return True
    kind = str((profile or {}).get("label") or "").lower()
    return any(k in kind for k in ("reality", "juego", "gta", "directo"))


def library(root=None):
    """{mood: [rutas]} de la biblioteca local. Ignora moods sin pistas."""
    root = Path(root or config.MUSIC_DIR)
    out = {}
    for mood in MOODS:
        d = root / mood
        if not d.is_dir():
            continue
        files = sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() in EXTS)
        if files:
            out[mood] = files
    return out


def pick(mood, seed="", root=None):
    """Pista determinista para el mismo clip (no cambia entre reintentos)."""
    files = library(root).get(mood) or []
    if not files:
        return None
    h = int(hashlib.sha1(f"{mood}:{seed}".encode("utf-8")).hexdigest()[:8], 16)
    return files[h % len(files)]


def _run(cmd, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "").strip()[-300:])
    return r


def _duration(path):
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        return float(r.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0.0


def synth(mood, dur, out):
    """Colchón musical suave con ffmpeg (sin archivos ni internet)."""
    chord = CHORDS.get(mood, CHORDS["calma"])
    dur = max(2.0, min(600.0, float(dur)))
    out = Path(out)
    fade_out = max(0.0, dur - 2.0)
    graph = (
        "[0:a]volume=0.55[a0];[1:a]volume=0.45[a1];[2:a]volume=0.35[a2];"
        "[a0][a1][a2]amix=inputs=3:duration=longest:normalize=0,"
        "tremolo=f=0.35:d=0.22,lowpass=f=1600,volume=0.55,"
        f"afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out:.2f}:d=2.0[a]"
    )
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for f in chord:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={f}:sample_rate=48000:duration={dur:.2f}"]
    cmd += ["-filter_complex", graph, "-map", "[a]", "-t", f"{dur:.2f}",
            "-c:a", "aac", "-b:a", "160k", str(out.resolve())]
    _run(cmd)
    return out


def _mix(video, music, out, duration, volume):
    """Mezcla música con ducking: baja cuando hay voz (sidechain)."""
    fade_out = max(0.0, duration - 2.2)
    graph = (
        f"[1:a]atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=channel_layouts=stereo,volume={volume:.3f},"
        f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out:.2f}:d=2.2[m];"
        "[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[voice][sc];"
        "[m][sc]sidechaincompress=threshold=0.02:ratio=12:attack=20:release=350[mduck];"
        "[voice][mduck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"
    )
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(Path(video).resolve()),
           "-stream_loop", "-1", "-i", str(Path(music).resolve()),
           "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", str(Path(out).resolve())]
    _run(cmd)
    return out


def _has_audio(video):
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
             "-of", "csv=p=0", str(video)],
            capture_output=True, text=True, timeout=30,
        )
        return bool((r.stdout or "").strip())
    except (OSError, subprocess.SubprocessError):
        return False


def apply(path, profile=None, text="", opts=None, seed=""):
    """Pone música al clip ya renderizado. Devuelve la ruta final o None si se omite/falla."""
    opts = opts or {}
    if opts.get("live_fast") or not wants(profile, opts):
        return None
    path = Path(path)
    if not path.exists():
        return None
    dur = _duration(path)
    if dur < 3:
        return None
    mood = mood_for(profile, text, opts)
    try:
        music = pick(mood, seed=seed or str(path))
        temp_music = None
        if not music:
            temp_music = path.with_name(path.stem + f"_{mood}.m4a")
            music = synth(mood, dur, temp_music)
        out = path.with_name(path.stem + "_music.mp4")
        if _has_audio(path):
            _mix(path, music, out, dur, config.MUSIC_VOLUME)
        else:
            # Sin voz no hay a quién bajarle: entra la música sola, bajita.
            _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path.resolve()),
                  "-stream_loop", "-1", "-i", str(Path(music).resolve()),
                  "-map", "0:v:0", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                  "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out.resolve())])
        if out.exists() and out.stat().st_size > 1000:
            out.replace(path)
            print(f"  Música: {mood} con ducking", flush=True)
            return path
    except Exception as e:  # noqa: BLE001
        print(f"  Música: no pude mezclarla ({type(e).__name__}: {str(e)[:100]})", flush=True)
    finally:
        for tmp in (locals().get("temp_music"), locals().get("out")):
            try:
                if tmp and Path(tmp) != path and Path(tmp).exists() and Path(tmp).stat().st_size < 10_000_000:
                    Path(tmp).unlink(missing_ok=True)
            except OSError:
                pass
    return None
