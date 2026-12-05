"""Voz del gancho: una voz (edge-tts / kokoro / espeak, sin APIs de pago) dice
el gancho en los primeros segundos del clip, encima del audio real.

Se activa por trabajo (`opts["hook_tts"]`) o con HOOK_TTS=1. Si no hay voz
disponible, devuelve None y el clip sigue exactamente igual.
"""
import subprocess
from pathlib import Path

import config


def wants(opts=None):
    opts = opts or {}
    raw = opts.get("hook_tts")
    if raw is not None:
        return str(raw).strip().lower() not in ("0", "false", "no", "off", "")
    return bool(config.HOOK_TTS)


def _duration(path):
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        return float(r.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0.0


def apply(path, text, workdir, voice="hombre", opts=None):
    """Genera la voz y la mezcla al inicio. Devuelve la ruta o None."""
    if not wants(opts):
        return None
    text = " ".join(str(text or "").split())[:180]
    if len(text) < 4:
        return None
    path = Path(path)
    if not path.exists():
        return None
    try:
        import original
        vmap = {"mujer": "es-DO-RamonaNeural", "mujer2": "es-DO-RamonaNeural",
                "hombre": config.NARRATOR_VOICE, "hombre2": config.NARRATOR_VOICE}
        spoken = original.tts(text, Path(workdir) / f"{path.stem}_hook.mp3", vmap.get(str(voice or "hombre"), config.NARRATOR_VOICE))
        if not spoken or not Path(spoken).exists():
            return None
        mp3 = Path(spoken)
        vd = _duration(mp3)
        if vd < 0.2:
            return None
        vd = min(vd, 8.0)
        out = path.with_name(path.stem + "_hookmix.mp4")
        # La voz entra en el cuadro 0; el audio real baja durante el gancho y vuelve solo.
        graph = (
            f"[0:a]volume=volume=0.30:enable='between(t,0,{vd:.2f})'[base];"
            f"[1:a]adelay=0|0,aresample=48000,aformat=channel_layouts=stereo,"
            f"volume={config.HOOK_TTS_VOLUME:.2f},apad=pad_dur=0.2[voice];"
            "[base][voice]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"
        )
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(path.resolve()), "-i", str(mp3.resolve()),
               "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", str(out.resolve())]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if r.returncode != 0 or not out.exists():
            print(f"  Voz del gancho: ffmpeg falló ({r.stderr[-160:]})", flush=True)
            return None
        out.replace(path)
        print(f"  Voz del gancho: {vd:.1f} s al inicio", flush=True)
        return path
    except Exception as e:  # noqa: BLE001
        print(f"  Voz del gancho: no pude ({type(e).__name__}: {str(e)[:100]})", flush=True)
        return None
    finally:
        try:
            Path(workdir, f"{path.stem}_hook.mp3").unlink(missing_ok=True)
        except OSError:
            pass
