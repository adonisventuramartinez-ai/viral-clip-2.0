"""Historias animadas (MVP): guion JSON -> voz -> escenas con assets -> MP4.

Paso 1: demo fija de 15s. Paso 2+: guion por IA con assets limitados.
"""
import asyncio
import json
import math
import os
import random
import shutil
import subprocess
import uuid
from pathlib import Path

import config
import db
import extras
import jobq
import logx
from storyvideo import _tts_retry, _dur, _build_ass

try:
    import edge_tts
except Exception:
    edge_tts = None

W, H = 1080, 1920
FPS = 30
VOICES = {"hombre": "es-DO-EmilioNeural", "mujer": "es-DO-RamonaNeural"}
DEFAULT_VOICE = "hombre"

BACKGROUNDS = ["calle_noche", "habitacion", "cielo", "bosque", "ciudad", "infierno"]
EMOTIONS = ["feliz", "triste", "asustado", "enojado", "neutral"]
OBJECTS = ["contrato", "reloj", "fuego", "puerta", "dinero", "telefono", "corona", "nada"]

DEMO_SCENES = [
    {"narracion": "Le ofrecieron vivir para siempre, pero había una condición.", "fondo": "calle_noche", "personaje": "protagonista", "emocion": "neutral", "objeto": "contrato"},
    {"narracion": "Al principio sonó perfecto: nada de dolor, nada de miedo, nada de final.", "fondo": "ciudad", "personaje": "protagonista", "emocion": "feliz", "objeto": "corona"},
    {"narracion": "Pero el trato pedía algo a cambio: olvidar a todos los que amaba.", "fondo": "habitacion", "personaje": "protagonista", "emocion": "triste", "objeto": "reloj"},
    {"narracion": "Y cuando firmó, entendió que la eternidad también puede ser una cárcel.", "fondo": "infierno", "personaje": "protagonista", "emocion": "asustado", "objeto": "fuego"},
]
def _lerp(a, b, t):
    return a + (b - a) * t


def _bg(name, size=(W, H)):
    from PIL import Image, ImageDraw
    w, h = size
    palettes = {
        "calle_noche": ((20, 24, 48), (5, 6, 14), (255, 210, 120)),
        "habitacion": ((60, 44, 72), (18, 14, 24), (255, 180, 120)),
        "cielo": ((70, 140, 220), (20, 40, 90), (255, 255, 255)),
        "bosque": ((30, 70, 45), (8, 18, 10), (160, 255, 180)),
        "ciudad": ((55, 60, 90), (10, 12, 24), (120, 210, 255)),
        "infierno": ((120, 30, 20), (20, 5, 5), (255, 120, 60)),
    }
    top, bot, glow = palettes.get(name, palettes["calle_noche"])
    img = Image.new("RGB", (w, h), bot)
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        pxrow = tuple(int(_lerp(top[i], bot[i], t)) for i in range(3))
        for x in range(w):
            px[x, y] = pxrow
    d = ImageDraw.Draw(img, "RGBA")
    # glow
    gx, gy = w * 0.5, h * 0.35
    for r in range(420, 0, -20):
        a = int(18 * (1 - r / 420))
        d.ellipse([gx - r, gy - r, gx + r, gy + r], fill=glow + (a,))
    # ground
    d.rectangle([0, int(h * 0.72), w, h], fill=(0, 0, 0, 70))
    # stars / particles
    rnd = random.Random(hash(name) % 9999)
    for _ in range(60):
        x = rnd.randint(0, w - 1)
        y = rnd.randint(0, int(h * 0.6))
        r = rnd.randint(1, 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(40, 140)))
    return img


def _draw_character(d, emotion="neutral", cx=540, cy=1180):
    # simple stylized character (placeholder assets)
    skin = (245, 220, 200, 255)
    hair = (40, 30, 30, 255)
    shirt = (70, 120, 255, 255)
    pants = (35, 40, 70, 255)
    # body
    d.rounded_rectangle([cx - 120, cy - 120, cx + 120, cy + 260], 45, fill=shirt)
    d.rounded_rectangle([cx - 110, cy + 220, cx - 10, cy + 520], 35, fill=pants)
    d.rounded_rectangle([cx + 10, cy + 220, cx + 110, cy + 520], 35, fill=pants)
    d.rounded_rectangle([cx - 210, cy - 90, cx - 100, cy + 160], 35, fill=shirt)
    d.rounded_rectangle([cx + 100, cy - 90, cx + 210, cy + 160], 35, fill=shirt)
    # neck/head
    d.rectangle([cx - 35, cy - 180, cx + 35, cy - 110], fill=skin)
    d.ellipse([cx - 130, cy - 420, cx + 130, cy - 150], fill=skin)
    d.ellipse([cx - 135, cy - 430, cx + 135, cy - 260], fill=hair)
    # eyes/mouth by emotion
    eye_y = cy - 300
    if emotion == "feliz":
        d.arc([cx - 80, eye_y - 10, cx - 30, eye_y + 30], 200, 340, fill=(30, 30, 30, 255), width=6)
        d.arc([cx + 30, eye_y - 10, cx + 80, eye_y + 30], 200, 340, fill=(30, 30, 30, 255), width=6)
        d.arc([cx - 45, cy - 240, cx + 45, cy - 170], 20, 160, fill=(30, 30, 30, 255), width=6)
    elif emotion == "triste":
        d.ellipse([cx - 75, eye_y - 10, cx - 45, eye_y + 20], fill=(30, 30, 30, 255))
        d.ellipse([cx + 45, eye_y - 10, cx + 75, eye_y + 20], fill=(30, 30, 30, 255))
        d.arc([cx - 40, cy - 210, cx + 40, cy - 150], 200, 340, fill=(30, 30, 30, 255), width=5)
    elif emotion == "asustado":
        d.ellipse([cx - 85, eye_y - 25, cx - 35, eye_y + 25], outline=(30,30,30,255), width=5)
        d.ellipse([cx + 35, eye_y - 25, cx + 85, eye_y + 25], outline=(30,30,30,255), width=5)
        d.ellipse([cx - 65, eye_y - 5, cx - 55, eye_y + 5], fill=(30,30,30,255))
        d.ellipse([cx + 55, eye_y - 5, cx + 65, eye_y + 5], fill=(30,30,30,255))
        d.ellipse([cx - 35, cy - 235, cx + 35, cy - 165], outline=(30,30,30,255), width=5)
    elif emotion == "enojado":
        d.line([cx - 90, eye_y - 20, cx - 35, eye_y], fill=(30,30,30,255), width=6)
        d.line([cx + 35, eye_y, cx + 90, eye_y - 20], fill=(30,30,30,255), width=6)
        d.ellipse([cx - 70, eye_y, cx - 45, eye_y + 20], fill=(30,30,30,255))
        d.ellipse([cx + 45, eye_y, cx + 70, eye_y + 20], fill=(30,30,30,255))
        d.line([cx - 40, cy - 190, cx + 40, cy - 190], fill=(30,30,30,255), width=6)
    else:
        d.ellipse([cx - 75, eye_y - 10, cx - 45, eye_y + 20], fill=(30, 30, 30, 255))
        d.ellipse([cx + 45, eye_y - 10, cx + 75, eye_y + 20], fill=(30, 30, 30, 255))
        d.line([cx - 35, cy - 200, cx + 35, cy - 200], fill=(30, 30, 30, 255), width=5)
def _draw_object(d, name, cx=760, cy=980):
    if name == "nada":
        return
    if name == "contrato":
        d.rectangle([cx-90, cy-120, cx+90, cy+120], fill=(245,240,225,255), outline=(60,50,40,255), width=4)
        for yy in range(cy-80, cy+90, 28):
            d.line([cx-60, yy, cx+60, yy], fill=(90,80,70,255), width=3)
        d.line([cx-20, cy+95, cx+60, cy+95], fill=(180,40,40,255), width=5)
    elif name == "reloj":
        d.ellipse([cx-90, cy-90, cx+90, cy+90], fill=(240,240,245,255), outline=(40,40,50,255), width=6)
        d.line([cx, cy, cx, cy-55], fill=(30,30,40,255), width=6)
        d.line([cx, cy, cx+45, cy+10], fill=(200,60,60,255), width=5)
    elif name == "fuego":
        for i, col in enumerate([(255,220,80,220),(255,140,40,220),(255,70,20,220)]):
            r=90-i*22
            d.ellipse([cx-r, cy-r+i*10, cx+r, cy+r+i*10], fill=col)
    elif name == "puerta":
        d.rounded_rectangle([cx-90, cy-160, cx+90, cy+160], 12, fill=(90,60,35,255), outline=(50,30,15,255), width=5)
        d.ellipse([cx+45, cy, cx+65, cy+20], fill=(255,210,100,255))
    elif name == "dinero":
        d.rounded_rectangle([cx-120, cy-70, cx+120, cy+70], 12, fill=(80,170,100,255), outline=(30,90,40,255), width=5)
        d.ellipse([cx-35, cy-35, cx+35, cy+35], outline=(240,245,220,255), width=4)
        d.text((cx-10, cy-18), "$", fill=(240,245,220,255))
    elif name == "telefono":
        d.rounded_rectangle([cx-70, cy-130, cx+70, cy+130], 18, fill=(30,35,45,255), outline=(120,130,150,255), width=5)
        d.rectangle([cx-55, cy-100, cx+55, cy+95], fill=(90,160,255,255))
    elif name == "corona":
        pts=[(cx-90,cy+40),(cx-70,cy-60),(cx-20,cy+10),(cx,cy-90),(cx+20,cy+10),(cx+70,cy-60),(cx+90,cy+40)]
        d.polygon(pts, fill=(255,210,70,255), outline=(180,130,20,255))
        d.rectangle([cx-95, cy+40, cx+95, cy+75], fill=(255,210,70,255), outline=(180,130,20,255))


def _scene_image(scene, out):
    from PIL import Image, ImageDraw, ImageFont
    img = _bg(scene.get("fondo", "calle_noche"))
    d = ImageDraw.Draw(img, "RGBA")
    # dark overlay for readability
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 35))
    _draw_character(d, scene.get("emocion", "neutral"))
    _draw_object(d, scene.get("objeto", "nada"))
    # caption box
    text = str(scene.get("narracion") or "").strip()
    box_h = 320
    d.rectangle([0, H-box_h-120, W, H-80], fill=(0,0,0,120))
    # simple wrapped text
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 54)
    except Exception:
        font = ImageFont.load_default()
    words = text.split()
    lines, line = [], ""
    for w in words:
        test = (line + " " + w).strip()
        if len(test) > 28 and line:
            lines.append(line); line = w
        else:
            line = test
    if line: lines.append(line)
    y = H - box_h - 70
    for ln in lines[:4]:
        d.text((W/2, y), ln, font=font, fill=(255,255,255,255), anchor="ma")
        y += 72
    img.save(out, quality=92)
    return out


def _kenburns(img, seg, seconds, zoom_in=True):
    frames = max(2, round(seconds * FPS))
    z = f"1+0.08*on/{frames}" if zoom_in else f"max(1.001,1.08-0.08*on/{frames})"
    vf = (f"scale=1296:2304:flags=lanczos," 
          f"zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={FPS},setsar=1")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS),
           "-i", str(img), "-vf", vf, "-frames:v", str(frames), "-an",
           "-c:v", "libx264", "-preset", config.CLIP_PRESET, "-crf", "19",
           "-pix_fmt", "yuv420p", str(seg)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg no pudo animar una escena: " + (r.stderr or "")[-300:])
def build_demo(plan, voice, work, st=None, alive=None):
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    scenes = plan["scenes"]
    words_all, segs, audio = [], [], []
    cursor = 0.0
    st.begin("voz y escenas")
    for i, sc in enumerate(scenes):
        alive()
        mp3 = work / f"voz_{i}.mp3"
        words = _tts_retry(sc["narracion"], voice, mp3)
        d = _dur(mp3) or max(2.0, len(sc["narracion"].split()) / 2.6)
        for w in words:
            words_all.append({"w": w["w"], "start": cursor + w["start"], "end": cursor + w["end"]})
        img = _scene_image(sc, work / f"escena_{i}.jpg")
        seg = work / f"seg_{i}.mp4"
        _kenburns(img, seg, d, zoom_in=(i % 2 == 0))
        segs.append(seg); audio.append(mp3); cursor += d
        print(f"    escena {i+1}/{len(scenes)}: {d:.1f}s · {sc['narracion'][:40]}", flush=True)

    st.begin("montaje")
    listing = work / "video.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
    alist = work / "audio.txt"
    alist.write_text("".join(f"file '{a.name}'\n" for a in audio), encoding="utf-8")
    silent = work / "silent.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",listing.name,"-c","copy",str(silent)], cwd=work, check=True, timeout=900)
    audio_m4a = work / "voz.m4a"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",alist.name,"-c:a","aac","-b:a","192k",str(audio_m4a)], cwd=work, check=True, timeout=600)
    total = min(_dur(silent), _dur(audio_m4a))
    subs = work / "subs.ass"
    n = _build_ass(words_all, subs, total)
    print(f"  Montaje: {total:.1f}s · {n} bloques de subtítulos", flush=True)

    st.begin("render final")
    final = work / "final.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",silent.name,"-i",audio_m4a.name,
                    "-vf","ass=subs.ass","-af","loudnorm=I=-14:LRA=11:TP=-1.5",
                    "-c:v","libx264","-preset",config.CLIP_PRESET,"-crf","20",
                    "-pix_fmt","yuv420p","-c:a","aac","-b:a","160k",
                    "-shortest","-movflags","+faststart",final.name], cwd=work, check=True, timeout=1800)
    return final, words_all, total


def plan_from_ai(tema, seconds=30):
    import llm
    prompt = f"""Eres guionista de historias animadas virales en español.
Devuelve SOLO JSON válido con esta forma:
{{"title":"...","scenes":[{{"narracion":"...","fondo":"calle_noche","personaje":"protagonista","emocion":"feliz","objeto":"contrato"}}]}}

Reglas:
- 4 a 6 escenas para {seconds} segundos.
- narracion: 10-18 palabras, hook fuerte, español dominicano/neutro.
- Usa SOLO estos fondos: {BACKGROUNDS}
- Usa SOLO estas emociones: {EMOTIONS}
- Usa SOLO estos objetos: {OBJECTS}
- Tema: {tema}
"""
    def _check(text):
        import re, json as _json
        m = re.search(r'\{.*\}', str(text), re.S)
        if not m: return None
        d = _json.loads(m.group(0))
        scenes = d.get("scenes")
        if not isinstance(scenes, list) or len(scenes) < 3: return None
        clean=[]
        for sc in scenes[:6]:
            clean.append({
                "narracion": " ".join(str(sc.get("narracion") or "").split())[:220],
                "fondo": sc.get("fondo") if sc.get("fondo") in BACKGROUNDS else "calle_noche",
                "personaje":"protagonista",
                "emocion": sc.get("emocion") if sc.get("emocion") in EMOTIONS else "neutral",
                "objeto": sc.get("objeto") if sc.get("objeto") in OBJECTS else "nada",
            })
        if not clean: return None
        return {"title": str(d.get("title") or "Historia animada")[:100], "scenes": clean}
    return llm.ask(prompt, check=_check)


def process(job):
    sid = job["source_id"]
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    tema = " ".join(str(p.get("tema") or src.get("title") or "").split())[:300]
    seconds = max(15, min(60, int(p.get("seconds") or 20)))
    voice = VOICES.get(str(p.get("voice") or DEFAULT_VOICE).lower(), VOICES[DEFAULT_VOICE])
    use_ai = bool(tema) and not p.get("demo")
    work = Path(config.WORK_DIR) / f"anim_{sid[:8]}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    st = logx.Stages()
    try:
        db.set_source(sid, status="analyzing", error=None)
        st.begin("guion")
        if use_ai:
            try:
                plan = plan_from_ai(tema, seconds=seconds)
                print(f"  Guion IA: {len(plan['scenes'])} escenas", flush=True)
            except Exception:
                plan = {"title": tema or "Historia animada", "scenes": DEMO_SCENES}
        else:
            plan = {"title": "Demo historia animada", "scenes": DEMO_SCENES}
        db.set_source(sid, status="clipping")
        final, words_all, total = build_demo(plan, voice, work, st=st)
        st.begin("subida")
        cid = str(uuid.uuid4())
        path = f"{sid}/{cid}.mp4"
        db.upload_clip(path, final)
        m = {
            "title": (plan.get("title") or "Historia animada")[:100],
            "score": 80,
            "reason": "Historia animada (MVP assets + voz + subtítulos).",
            "abs_start": 0.0,
            "abs_end": total,
            "description": (tema or plan.get("title") or "")[:1000],
        }
        clip_id = db.save_clip(sid, src.get("user_id"), m, path, final.stat().st_size, words_all)
        db.set_source(sid, status="done", title=m["title"])
        db.finish_job(job["id"], ok=True)
        print(f"Historia animada lista: {m['title']} ({total:.0f}s) · {st.summary()}", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        jobq.fail(job, e, source_id=sid)
    finally:
        shutil.rmtree(work, ignore_errors=True)