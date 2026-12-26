"""Cine IA: short cinematográfico armado con clips de video generados por IA.

Flujo: guion con gancho (Groq) -> prompts visuales en inglés -> un clip 9:16 por
escena (Agnes AI, gratis) -> cortes cada ~2 s (como los shorts de referencia) ->
voz en off + subtítulos palabra a palabra + música tenue.

Si Agnes no está configurado, avisa claro en vez de entregar un video feo.
"""
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import agnes
import localimg
import config
import db
import extras
import hyperframes
import jobq
import logx
import storyvideo

W, H, FPS = storyvideo.W, storyvideo.H, storyvideo.FPS
MAX_SCENES = 12
ZOOM = 0.26          # cuánto acerca el plano mientras dura (punch-in)
SHAKE = True         # temblor leve de cámara en mano
SAT = 1.16           # saturación (la referencia venía en 147 de 255)
GAMMA = 1.12         # levanta las sombras: los clips IA salen muy oscuros

# Estilos visuales. "cine" = película real cálida; "pixar" = animación 3D de largometraje.
STYLES = {
    "cine": {
        "card_fmt": "cine", "label": "Cine IA", "fixed_seed": False, "cut": 1.9,
        "grade": {"zoom": 0.26, "shake": True, "sat": 1.16, "gamma": 1.12, "contrast": 1.06},
        "default_look": ("cinematic 35mm film look, warm golden hour light, "
                         "rich warm color grade, volumetric dust"),
        "rules": ('"visual": prompt en INGLÉS para un generador de video. Debe describir UNA sola toma\n'
                  "  cinematográfica vertical con MUCHO movimiento visible: la persona camina, gira o\n"
                  "  trabaja, el viento mueve la ropa, hay humo, chispas o polvo en el aire y la cámara\n"
                  "  se desplaza. La luz debe ser cálida y BIEN ILUMINADA (nunca una escena negra):\n"
                  "  atardecer dorado, ventanas encendidas, lámparas de tungsteno. Mismo personaje y mismo\n"
                  "  estilo en todas las escenas, lente 35mm. Prohibido pedir texto, letras, logos, marcas\n"
                  "  de agua o personas reales."),
        "tail": ("Vertical 9:16 composition, cinematic color grade, bright warm exposure, well lit with "
                 "glowing golden light, visible midtones, not dark, not underexposed. strong visible motion: "
                 "the subject moves, walks and turns, wind in the fabric, dust and sparks floating, the "
                 "camera pushes in."),
        "tags": ["#cine", "#historiasreales", "#datoscuriosos"],
    },
    "pixar": {
        "card_fmt": "pixar", "label": "Animación 3D", "fixed_seed": True, "cut": 3.2,
        "grade": {"zoom": 0.16, "shake": False, "sat": 1.08, "gamma": 1.04, "contrast": 1.03},
        "default_look": ("high-end 3D animated feature film look, Pixar-quality CGI, soft subsurface "
                         "scattering skin, rounded stylized shapes, detailed fabric and hair, "
                         "global illumination, volumetric light, shallow depth of field, vibrant colors"),
        "rules": ('"visual": prompt en INGLÉS para un generador de video. UNA sola toma de película de\n'
                  "  animación 3D estilo largometraje (Pixar-quality CGI): personaje estilizado de ojos grandes y\n"
                  "  muy expresivos, formas redondeadas, piel suave, ropa y pelo con detalle, decorado rico,\n"
                  "  luz cálida volumétrica, colores vivos y bien iluminados (nunca oscuro). ACTUACIÓN\n"
                  "  exagerada: la emoción se ve en la cara y el cuerpo (sorpresa, miedo, alegría), con una\n"
                  "  acción clara y la cámara en movimiento (dolly, travelling, push-in).\n"
                  "  Prohibido pedir texto, letras, logos, marcas de agua, personas reales o personajes\n"
                  "  existentes de cualquier estudio: inventa un personaje original."),
        "tail": ("Vertical 9:16 composition, 3D animated movie frame, expressive character acting, "
                 "bright vibrant colors, soft cinematic lighting, smooth camera motion, clean render."),
        "tags": ["#animacion3d", "#cuentos", "#historia"],
    },
}


def style_of(fmt):
    return STYLES.get(str(fmt or "cine").lower(), STYLES["cine"])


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
- {visual_rules}
- "character": descripción FIJA en inglés (25-40 palabras) del protagonista: edad, rasgos, ropa y
  colores exactos. Se repite en todas las escenas para que sea siempre el mismo personaje.
- No inventes nombres, fechas ni cifras verificables: si no lo sabes, di "un hombre",
  "una ciudad", "hace años".

Devuelve SOLO este JSON:
{{"title": "titular de 6 a 10 palabras", "style": "descripción corta en inglés del look fijo",
 "character": "…",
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
            "character": " ".join(str(d.get("character") or "").split())[:400],
            "scenes": scenes, "hashtags": tags}


def make_plan(tema, script, seconds, fmt="cine"):
    import llm
    n = max(4, min(MAX_SCENES, round(seconds / 6.5)))
    guion = ("Respeta este guion, solo divídelo en escenas y escribe el visual de cada una:\n" + script) \
        if script else ""
    prompt = _PLAN_PROMPT.format(seconds=seconds, tema=tema or "el guion de abajo",
                                guion=guion, n=n, n2=max(3, n - 1),
                                visual_rules=style_of(fmt)["rules"])
    print("  Cine IA: pidiéndole el guion a la IA…", flush=True)
    plan = llm.ask(prompt, check=_parse)
    if not plan:
        raise RuntimeError("La IA no devolvió un guion válido. Pega un guion a mano y reintenta.")
    print(f"  {style_of(fmt)['label']}: {len(plan['scenes'])} escenas · {plan['title'][:60]}", flush=True)
    return plan


def _visual(plan, sc, index, fmt="cine"):
    st = style_of(fmt)
    look = plan.get("style") or st["default_look"]
    who = plan.get("character") or ""
    cast = (f"Protagonist (identical in every shot): {who}. " if who
            else f"Shot {index + 1}, same protagonist and wardrobe as the rest of the short. ")
    return (f"{cast}{sc['visual']}. {look}. {st['tail']} "
            f"No text, no captions, no logos, no watermark.")


_IMG_LOOK = {
    "pixar": "3D animated movie still, Pixar style CGI, big expressive eyes, soft studio lighting, vibrant colors, highly detailed, bright",
    "cine": "cinematic film still, 35mm, warm golden light, highly detailed, bright",
}


def _image_prompt(plan, sc, index, fmt="cine"):
    """Prompt corto (Stable Diffusion corta a ~77 tokens): personaje + escena + look."""
    who = (plan.get("character") or "")[:160]
    scene = sc["visual"][:170]
    return f"{_IMG_LOOK.get(fmt, _IMG_LOOK['cine'])}, {who}, {scene}"


def _make_image(plan, sc, index, fmt, img):
    """Una imagen de la escena: primero tu PC (gratis), si no Agnes. Escribe en `img`."""
    if localimg.configured():
        try:
            seed = 777 if style_of(fmt)["fixed_seed"] else 777 + index
            img.write_bytes(localimg.create_image(_image_prompt(plan, sc, index, fmt), seed=seed))
            print(f"    imagen IA local · {img.stat().st_size // 1024} KB", flush=True)
            return
        except localimg.LocalImgError as e:
            if not agnes.configured():
                raise
            print(f"    imagen local falló ({str(e)[:100]}); uso Agnes.", flush=True)
    data, acc = agnes.create_image(_visual(plan, sc, index, fmt), size="2K", ratio="9:16")
    img.write_bytes(data)
    print(f"    imagen IA en cuenta #{acc} · {len(data) // 1024} KB", flush=True)


# --------------------------------------------------------------------- cortes
def _run(cmd, cwd=None, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falló: " + (r.stderr or "")[-400:])


def _vf(seconds, zoom_in, pan=0.5, grade=None):
    """Cadena de filtros de un plano: cámara en mano + punch-in + color cálido."""
    g = grade or {}
    frames = max(2, round(seconds * FPS))
    a = g.get("zoom", ZOOM)
    SHAKE_ = g.get("shake", SHAKE)
    z = f"1+{a}*on/{frames}" if zoom_in else f"max(1.001,{1 + a}-{a}*on/{frames})"
    shake = (f"crop=1296:2304:'(iw-1296)/2+7*sin(t*2.1)':"
             f"'(ih-2304)/2+7*cos(t*1.7)',") if SHAKE_ else ""
    return (f"scale=1400:2489:flags=lanczos,{shake}"
            f"zoompan=z='{z}':x='(iw-iw/zoom)*{pan}':y='(ih-ih/zoom)*0.45':"
            f"d=1:s={W}x{H}:fps={FPS},"
            f"eq=saturation={g.get('sat', SAT)}:contrast={g.get('contrast', 1.06)}:gamma={g.get('gamma', GAMMA)},setsar=1")


def _shot(clip, out, offset, seconds, zoom_in, pan=0.5, grade=None):
    """Un corte de `seconds` desde `clip`, con punch-in/out y paneo leve (~1,8 s por plano)."""
    frames = max(2, round(seconds * FPS))
    _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1",
          "-ss", f"{max(0.0, offset):.3f}", "-i", str(clip), "-t", f"{seconds:.3f}",
          "-vf", _vf(seconds, zoom_in, pan, grade), "-frames:v", str(frames), "-an",
          "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
          "-pix_fmt", "yuv420p", str(out)])


def _still_shot(img, out, seconds, zoom_in, pan=0.5, grade=None):
    """Punch-in/out sobre una foto fija (respaldo cuando no hay video)."""
    frames = max(2, round(seconds * FPS))
    _run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS),
          "-i", str(img), "-vf", _vf(seconds, zoom_in, pan, grade), "-frames:v", str(frames), "-an",
          "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "18",
          "-pix_fmt", "yuv420p", str(out)])


def _concat(paths, out, work):
    listing = out.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.name}'\n" for p in paths), encoding="utf-8")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
          "-i", listing.name, "-c", "copy", str(out)], cwd=work)


def _music(final, work, total):
    """Pad cálido tenue de fondo (sintetizado) y loudnorm, sin apagar la voz."""
    out = work / "cine_final.mp4"
    fade = max(0.0, total - 3)
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", final.name,
          "-f", "lavfi", "-i", "sine=frequency=110:sample_rate=48000",
          "-f", "lavfi", "-i", "sine=frequency=164.81:sample_rate=48000",
          "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000",
          "-f", "lavfi", "-i", "anoisesrc=colour=pink:sample_rate=48000:amplitude=0.6",
          "-filter_complex",
          "[1:a]volume=0.060[m1];[2:a]volume=0.032[m2];[3:a]volume=0.020[m3];"
          "[4:a]volume=0.012,lowpass=f=700[m4];"
          "[m1][m2][m3][m4]amix=inputs=4:duration=longest,"
          "lowpass=f=1300,tremolo=f=0.12:d=0.30,"
          "aformat=channel_layouts=stereo[mus];"
          "[0:a]aformat=channel_layouts=stereo[voz];"
          "[voz][mus]amix=inputs=2:duration=first:dropout_transition=0,"
          "loudnorm=I=-14:LRA=11:TP=-1.5,"
          f"afade=t=in:st=0:d=1.5,afade=t=out:st={fade:.2f}:d=3[a]",
          "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
          "-shortest", "-movflags", "+faststart", out.name], cwd=work)
    return out


# --------------------------------------------------------------------- proceso
def _photo_shots(img, work, tag, seconds, shots, grade=None):
    """Planos 2.5D desde una imagen IA (para cuando la cola de video está llena)."""
    from PIL import Image
    im = Image.open(img).convert("RGB")
    w, h = im.size
    parts = []
    for k in range(shots):
        zoom = 1.0 if k % 2 == 0 else 1.12
        cw, ch = int(w / zoom), int(h / zoom)
        fx = 0.5 + 0.14 * ((k % 3) - 1)
        cx = int(max(0, min(w - cw, (w - cw) * fx)))
        cy = int(max(0, (h - ch) * 0.45))
        still = work / f"{tag}_{k}.jpg"
        im.crop((cx, cy, cx + cw, cy + ch)).resize((int(W * 1.2), int(H * 1.2)),
                                                   Image.LANCZOS).save(still, quality=93)
        out = work / f"{tag}_{k}.mp4"
        _still_shot(still, out, seconds / shots, zoom_in=(k % 2 == 0),
                    pan=(0.5, 0.34, 0.66)[k % 3], grade=grade)
        parts.append(out)
    return parts


def _lane(fn, index, lane):
    """Lanza una petición con un retardo creciente por carril (evita ráfagas)."""
    if lane:
        time.sleep(7 * lane)
    return fn(index)


def _prefetch(plan, scenes, work, durs, log=print, fmt="cine"):
    """Pide los clips de video a Agnes repartidos entre las cuentas.

    Cada cuenta aguanta UN video a la vez (si pides dos, el segundo recibe 503
    "queue full"), así que se abre un hilo por cuenta y no más. Con 1 cuenta los
    clips van en fila (~4 min cada uno); con 3 cuentas salen 3 a la vez.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    pending = [i for i in range(len(scenes))
               if not ((work / f"clip_{i}.mp4").exists()
                       and (work / f"clip_{i}.mp4").stat().st_size >= 20000)]
    if not pending:
        return True
    accounts = max(1, int(agnes.accounts().get("total") or 1))
    lanes = max(1, min(accounts, 4, len(pending)))
    log(f"  Cine IA: {len(pending)} clip(s) a pedir en {lanes} carril(es) "
        f"({accounts} cuenta(s))…")

    def one(i):
        want = max(4, min(12, int(round(durs[i])) + 1))
        log(f"  Cine IA: pidiendo clip {i + 1}/{len(scenes)} ({want}s)…")
        # pixar: misma semilla en todas las escenas = mismo personaje y mismo look
        seed = 1200 if style_of(fmt)["fixed_seed"] else 1200 + i
        data, acc = agnes.create_video(_visual(plan, scenes[i], i, fmt), seconds=want,
                                       aspect="9:16", seed=seed)
        tmp = work / f"clip_{i}.part"
        tmp.write_bytes(data)
        tmp.replace(work / f"clip_{i}.mp4")
        log(f"    clip {i + 1} listo en cuenta #{acc} · {len(data) // 1024} KB")

    fails = []
    with ThreadPoolExecutor(max_workers=lanes) as ex:
        # Escalona los pedidos: si los 4 hilos disparan el POST a la vez, la cola
        # gratis los rechaza en bloque.
        futs = {ex.submit(_lane, one, i, n % lanes): i for n, i in enumerate(pending)}
        for f in as_completed(futs):
            try:
                f.result()
            except agnes.NoKeys:
                raise
            except agnes.AgnesError as e:
                fails.append((futs[f], str(e)[:120]))
    if fails:
        log(f"    video IA no disponible ({fails[0][1]}); {len(fails)} escena(s) "
            f"van con imagen IA.")
    return len(fails) < len(pending)


def build(plan, voice, work, st=None, alive=None, fmt="cine", hf_opts=None):
    style = style_of(fmt)
    grade = style["grade"]
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    scenes = plan["scenes"]
    words_all, segs, audio = [], [], []
    media = (os.environ.get("AGNES_MEDIA") or "auto").strip().lower()
    video_ok = media not in ("imagen", "image", "foto", "fotos") and agnes.configured()

    # 1) voz de cada escena (rápido) para saber cuánto dura y pedir el clip exacto
    durs, spoken = [], []
    for i, sc in enumerate(scenes):
        alive()
        mp3 = work / f"voz_{i}.mp3"
        words = storyvideo._tts_retry(sc["narra"], voice, mp3)
        durs.append(storyvideo._dur(mp3) or max(1.5, len(sc["narra"].split()) / 2.6))
        spoken.append(words)

    # 2) clips IA en paralelo: con 3-5 cuentas un short de 45 s sale en minutos
    if video_ok:
        st.begin("video IA")
        video_ok = _prefetch(plan, scenes, work, durs, fmt=fmt)

    # 3) planos, cortes y montaje
    cursor = 0.0
    for i, sc in enumerate(scenes):
        alive()
        d = durs[i]
        for w in spoken[i]:
            words_all.append({"w": w["w"], "start": cursor + w["start"], "end": cursor + w["end"]})

        clip = work / f"clip_{i}.mp4"
        shots = max(2, min(7, round(d / style["cut"])))
        if clip.exists() and clip.stat().st_size >= 20000:
            clip_len = storyvideo._dur(clip) or d
            each = d / shots
            parts = []
            for k in range(shots):
                out = work / f"seg_{i}_{k}.mp4"
                span = max(0.5, clip_len - each - 0.15)
                offset = (k * each * 0.85) % span
                _shot(clip, out, offset, each, zoom_in=(k % 2 == 0),
                      pan=(0.5, 0.34, 0.66)[k % 3], grade=grade)
                parts.append(out)
            mode = "video"
        else:
            img = work / f"escena_{i}.jpg"
            if not img.exists():
                _make_image(plan, sc, i, fmt, img)
            parts = _photo_shots(img, work, f"seg_{i}", d, shots, grade=grade)
            mode = "imagen"
        seg = work / f"seg_{i}.mp4"
        _concat(parts, seg, work)
        segs.append(seg)
        audio.append(work / f"voz_{i}.mp3")
        cursor += d
        print(f"    escena {i + 1}/{len(scenes)}: {d:.1f}s · {shots} cortes ({mode})", flush=True)

    # 4) tarjetas animadas (HyperFrames: HTML+GSAP -> MP4) al inicio y al cierre
    hf_opts = hf_opts or {}
    if hyperframes.enabled_for("CINE_CARDS", hf_opts.get("cards"), default=True):
        st.begin("tarjetas")
        preset = hf_opts.get("hf_preset") if isinstance(hf_opts.get("hf_preset"), str) else None
        hyperframes.wrap(segs, audio, words_all, title=plan.get("title") or "",
                         fmt=style["card_fmt"], foot_left=style["label"],
                         preset=preset, work=work, log=print)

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
    extras.qa_report(final)
    return final, words_all, total


def process(job):
    sid = job["source_id"]
    fmt = "pixar" if str((job.get("payload") or {}).get("format") or "").lower() == "pixar" else "cine"
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    if not (agnes.configured() or localimg.configured()):
        raise RuntimeError("Este formato necesita un generador de IA: una cuenta gratis de Agnes AI "
                           "(platform.agnes-ai.com -> worker/agnes_keys.txt) o Stable Diffusion en tu PC "
                           "(LOCAL_SD_URL en worker/.env).")
    voice = storyvideo.VOICES.get(str(p.get("voice") or storyvideo.DEFAULT_VOICE).lower(),
                                  storyvideo.VOICES[storyvideo.DEFAULT_VOICE])
    seconds = max(25, min(90, int(p.get("seconds") or 65)))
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
        plan = make_plan(tema, script, seconds, fmt)
        title = plan.get("title") or tema or "Short"
        print(f"  Cine IA: {len(plan['scenes'])} escenas · voz {voice} · "
              f"{agnes.accounts()['total']} cuenta(s) Agnes", flush=True)

        st.begin("video IA")
        db.set_source(sid, status="clipping")
        final, words_all, total = build(plan, voice, work, st=st, alive=alive, fmt=fmt,
                                        hf_opts={"cards": p.get("cards"), "hf_preset": p.get("hf_preset")})
        alive()

        st.begin("subida")
        cid = str(uuid.uuid4())
        path = f"{sid}/{cid}.mp4"
        db.upload_clip(path, final)
        narra = " ".join(sc["narra"] for sc in plan["scenes"])
        tags = plan.get("hashtags") or style_of(fmt)["tags"]
        desc = narra[:1200] + "\n\n" + " ".join(tags)
        m = {
            "title": title[:100],
            "score": 86,
            "reason": ("IA · Short de animación 3D con video IA, gancho, voz y subtítulos." if fmt == "pixar"
                       else "IA · Short cinematográfico con video IA, gancho, voz y subtítulos."),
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
