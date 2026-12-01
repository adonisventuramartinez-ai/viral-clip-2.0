"""Cine IA: short cinematográfico armado con clips de video generados por IA.

Flujo: guion con gancho (Groq) -> prompts visuales en inglés -> un clip 9:16 por
escena (Agnes AI, gratis) -> cortes cada ~2 s (como los shorts de referencia) ->
voz en off + subtítulos palabra a palabra + música tenue.

Si Agnes no está configurado, avisa claro en vez de entregar un video feo.
"""
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import agnes
import config
import db
import jobq
import logx
import storyvideo

W, H, FPS = storyvideo.W, storyvideo.H, storyvideo.FPS
MAX_SCENES = 8

_PLAN_PROMPT = """Eres guionista y director de shorts cinematográficos virales en español.

Escribe un short de {seconds} segundos sobre: {tema}

{guion}

Estructura de las {n} escenas:
1. GANCHO: primera frase que detenga el scroll (dato imposible, pregunta o contradicción).
2. CONTEXTO: quién, dónde y cuándo.
3-{n2}. DESARROLLO: los hechos, uno por escena, con un detalle concreto.
{n}. GIRO + CIERRE: revelación final y frase que provoque comentar.

Reglas:
- "narra": lo que dice la voz, 12 a 16 palabras por escena, español neutro, frases cortas.
- "visual": prompt en INGLÉS para un generador de video. Debe describir UNA sola toma
  cinematográfica vertical, con el mismo personaje y el mismo estilo en todas las escenas,
  luz cálida dorada, humo/polvo en el aire, lente 35mm, movimiento de cámara suave.
  Prohibido pedir texto, letras, logos, marcas de agua o personas reales.
- No inventes nombres, fechas ni cifras verificables: si no lo sabes, di "un hombre",
  "una ciudad", "hace años".

Devuelve SOLO este JSON:
{{"title": "titular de 6 a 10 palabras", "style": "descripción corta en inglés del look fijo",
 "scenes": [{{"narra": "…", "visual": "…"}}], "hashtags": ["#tema", "#tema2", "#tema3"]}}"""


def _parse(text):
    m = re.search(r"\{.*\}", str(text), re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    raw = d.get("scenes")
    if not isinstance(raw, list) or len(raw) < 2:
        return None
    scenes = []
    for sc in raw[:MAX_SCENES]:
        if not isinstance(sc, dict):
            continue
        narra = " ".join(str(sc.get("narra") or "").split())
        visual = " ".join(str(sc.get("visual") or "").split())
        if len(narra) < 8 or len(visual) < 15:
            continue
        scenes.append({"narra": narra[:400], "visual": visual[:700]})
    if len(scenes) < 2:
        return None
    tags = [str(t) for t in (d.get("hashtags") or []) if str(t).startswith("#")][:6]
    return {"title": str(d.get("title") or "").strip()[:100],
            "style": " ".join(str(d.get("style") or "").split())[:300],
            "scenes": scenes, "hashtags": tags}


def make_plan(tema, script, seconds):
    import llm
    n = max(4, min(MAX_SCENES, round(seconds / 6)))
    guion = ("Respeta este guion, solo divídelo en escenas y escribe el visual de cada una:\n" + script) \
        if script else ""
    prompt = _PLAN_PROMPT.format(seconds=seconds, tema=tema or "el guion de abajo",
                                guion=guion, n=n, n2=max(3, n - 1))
    print("  Cine IA: pidiéndole el guion a la IA…", flush=True)
    plan = llm.ask(prompt, check=_parse)
    if not plan:
        raise RuntimeError("La IA no devolvió un guion válido. Pega un guion a mano y reintenta.")
    print(f"  Cine IA: {len(plan['scenes'])} escenas · {plan['title'][:60]}", flush=True)
    return plan


def _visual(plan, sc, index):
    style = plan.get("style") or ("cinematic film still, warm golden light, volumetric dust, "
                                  "35mm lens, shallow depth of field")
    return (f"{sc['visual']}. {style}. Vertical 9:16 composition, cinematic color grade, "
            f"natural motion, no text, no captions, no logos, no watermark. "
            f"Shot {index + 1}, same protagonist and wardrobe as the rest of the short.")


# --------------------------------------------------------------------- cortes
def _run(cmd, cwd=None, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falló: " + (r.stderr or "")[-400:])


def _shot(clip, out, offset, seconds, zoom_in):
    """Un corte de `seconds` desde `clip`, con un punch-in/out leve (2 s por plano)."""
    frames = max(2, round(seconds * FPS))
    z = f"1+0.10*on/{frames}" if zoom_in else f"max(1.001,1.10-0.10*on/{frames})"
    vf = (f"scale=1296:2304:flags=lanczos,"
          f"zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={FPS},setsar=1")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1",
          "-ss", f"{max(0.0, offset):.3f}", "-i", str(clip), "-t", f"{seconds:.3f}",
          "-vf", vf, "-frames:v", str(frames), "-an",
          "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
          "-pix_fmt", "yuv420p", str(out)])


def _concat(paths, out, work):
    listing = out.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.name}'\n" for p in paths), encoding="utf-8")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
          "-i", listing.name, "-c", "copy", str(out)], cwd=work)


def _music(final, work, total):
    """Pad tenue de fondo (no depende de bajar nada) y loudnorm final."""
    out = work / "cine_final.mp4"
    fade = max(0.0, total - 3)
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", final.name,
          "-f", "lavfi", "-i", "sine=frequency=110:sample_rate=48000",
          "-f", "lavfi", "-i", "sine=frequency=164.81:sample_rate=48000",
          "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000",
          "-filter_complex",
          "[1:a]volume=0.09[a1];[2:a]volume=0.05[a2];[3:a]volume=0.035[a3];"
          "[0:a][a1][a2][a3]amix=inputs=4:duration=first:dropout_transition=0,"
          f"lowpass=f=900,loudnorm=I=-14:LRA=11:TP=-1.5,"
          f"afade=t=in:st=0:d=1.5,afade=t=out:st={fade:.2f}:d=3[a]",
          "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
          "-shortest", "-movflags", "+faststart", out.name], cwd=work)
    return out


# --------------------------------------------------------------------- proceso
def build(plan, voice, work, st=None, alive=None):
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    scenes = plan["scenes"]
    words_all, segs, audio = [], [], []
    cursor = 0.0

    for i, sc in enumerate(scenes):
        alive()
        mp3 = work / f"voz_{i}.mp3"
        words = storyvideo._tts_retry(sc["narra"], voice, mp3)
        d = storyvideo._dur(mp3) or max(1.5, len(sc["narra"].split()) / 2.6)
        for w in words:
            words_all.append({"w": w["w"], "start": cursor + w["start"], "end": cursor + w["end"]})

        clip = work / f"clip_{i}.mp4"
        if not clip.exists() or clip.stat().st_size < 20000:
            segs_needed = max(4, min(12, int(round(d)) + 1))
            print(f"  Cine IA: escena {i + 1}/{len(scenes)} → video IA de {segs_needed}s "
                  f"({sc['narra'][:40]}…)", flush=True)
            data, acc = agnes.create_video(_visual(plan, sc, i), seconds=segs_needed,
                                           aspect="9:16", seed=1200 + i)
            clip.write_bytes(data)
            print(f"    clip listo en cuenta #{acc} · {len(data) // 1024} KB", flush=True)

        clip_len = storyvideo._dur(clip) or d
        shots = max(1, min(6, round(d / 2)))
        each = d / shots
        parts = []
        for k in range(shots):
            out = work / f"seg_{i}_{k}.mp4"
            span = max(0.5, clip_len - each - 0.15)
            offset = (k * each * 0.85) % span
            _shot(clip, out, offset, each, zoom_in=(k % 2 == 0))
            parts.append(out)
        seg = work / f"seg_{i}.mp4"
        _concat(parts, seg, work)
        segs.append(seg)
        audio.append(mp3)
        cursor += d
        print(f"    escena {i + 1}/{len(scenes)}: {d:.1f}s · {shots} cortes", flush=True)

    st.begin("montaje")
    listing = work / "video.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
    alist = work / "audio.txt"
    alist.write_text("".join(f"file '{a.name}'\n" for a in audio), encoding="utf-8")
    silent = work / "silent.mp4"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
          "-i", listing.name, "-c", "copy", silent.name], cwd=work)
    voz = work / "voz.m4a"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
          "-i", alist.name, "-c:a", "aac", "-b:a", "192k", voz.name], cwd=work)

    total = min(storyvideo._dur(silent), storyvideo._dur(voz))
    subs = work / "subs.ass"
    n = storyvideo._build_ass(words_all, subs, total)
    print(f"  Montaje: {total:.1f}s · {n} bloques de subtítulos", flush=True)

    st.begin("render final")
    plain = work / "cine_plain.mp4"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent.name, "-i", voz.name,
          "-vf", "ass=subs.ass", "-c:v", "libx264", "-preset", config.CLIP_PRESET,
          "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
          "-shortest", "-movflags", "+faststart", plain.name], cwd=work)
    final = _music(plain, work, total)
    return final, words_all, total


def process(job):
    sid = job["source_id"]
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    if not agnes.configured():
        raise RuntimeError("El formato Cine IA necesita una cuenta gratis de Agnes AI: "
                           "crea la llave en platform.agnes-ai.com y agrégala en "
                           "worker/agnes_keys.txt.")
    voice = storyvideo.VOICES.get(str(p.get("voice") or storyvideo.DEFAULT_VOICE).lower(),
                                  storyvideo.VOICES[storyvideo.DEFAULT_VOICE])
    seconds = max(25, min(75, int(p.get("seconds") or 45)))
    tema = " ".join(str(p.get("tema") or p.get("prompt") or src.get("title") or "").split())[:300]
    script = str(p.get("guion") or p.get("script") or "").strip()[:4000]
    if not tema and not script:
        raise RuntimeError("Falta el tema: escribe de qué va el short.")

    work = Path(config.WORK_DIR) / f"cine_{sid[:8]}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    st = logx.Stages()

    def alive():
        if not db.source_exists(sid):
            raise storyvideo.Cancelled()

    try:
        if int(job.get("attempts") or 1) > 1:
            n = db.reset_source_outputs(sid)
            print(f"  Reintento: limpié {n} clip(s) a medias del intento anterior", flush=True)

        st.begin("guion")
        db.set_source(sid, status="analyzing", error=None)
        plan = make_plan(tema, script, seconds)
        title = plan.get("title") or tema or "Short"
        print(f"  Cine IA: {len(plan['scenes'])} escenas · voz {voice} · "
              f"{agnes.accounts()['total']} cuenta(s) Agnes", flush=True)

        st.begin("video IA")
        db.set_source(sid, status="clipping")
        final, words_all, total = build(plan, voice, work, st=st, alive=alive)
        alive()

        st.begin("subida")
        cid = str(uuid.uuid4())
        path = f"{sid}/{cid}.mp4"
        db.upload_clip(path, final)
        narra = " ".join(sc["narra"] for sc in plan["scenes"])
        tags = plan.get("hashtags") or ["#cine", "#historiasreales", "#datoscuriosos"]
        desc = narra[:1200] + "\n\n" + " ".join(tags)
        m = {
            "title": title[:100],
            "score": 86,
            "reason": "Short cinematográfico con video IA, gancho, voz y subtítulos.",
            "abs_start": 0.0,
            "abs_end": storyvideo._dur(final) or total,
            "description": desc,
        }
        clip_id = db.save_clip(sid, src.get("user_id"), m, path, final.stat().st_size, words_all)
        notify = getattr(db, "notify", None)
        if notify:
            notify(src.get("user_id"), "Short listo", m["title"], url=f"/editor/{clip_id}",
                   tipo="ok", clip_id=clip_id)
        db.set_source(sid, status="done", title=m["title"])
        db.finish_job(job["id"], ok=True)
        print(f"Cine IA listo: {m['title']} ({m['abs_end']:.0f} s) · {st.summary()}", flush=True)
    except storyvideo.Cancelled:
        print(f"  fuente {sid} quitada desde la web, cancelo.", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        jobq.fail(job, e, source_id=sid)
    finally:
        shutil.rmtree(work, ignore_errors=True)
