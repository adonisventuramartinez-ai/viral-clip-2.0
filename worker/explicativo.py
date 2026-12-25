"""Formato "Explicativo animado" (MVP brutal): gancho + pasos numerados + CTA.

Diseñado para reels verticales tipo "cómo funciona X" / "4 pasos para...".
Usa el stack ya presente en 2.0 (edge-tts/gTTS, ffmpeg, Pillow). Si HyperFrames
está instalado, puede usarse para tarjetas; este MVP renderiza con ffmpeg+PIL
para que funcione siempre.
"""
import json
import os
import random
import shutil
import subprocess
import uuid
from pathlib import Path

import config
import db
import jobq
import logx
from storyvideo import _tts_retry, _dur, _build_ass

try:
    import edge_tts  # noqa: F401
except Exception:
    edge_tts = None

W, H = 1080, 1920
FPS = 30
VOICES = {"hombre": "es-DO-EmilioNeural", "mujer": "es-DO-RamonaNeural"}
DEFAULT_VOICE = "hombre"

PALETTES = [
    ((18, 10, 45), (70, 20, 120), (255, 90, 90)),
    ((8, 20, 50), (10, 90, 140), (80, 255, 200)),
    ((30, 15, 10), (120, 50, 20), (255, 180, 80)),
    ((10, 25, 20), (20, 90, 70), (120, 255, 160)),
]

ICONS = {
    "telefono": "📱", "idea": "💡", "fuego": "🔥", "dinero": "💰", "cerebro": "🧠",
    "alerta": "⚠️", "check": "✅", "numero": "#", "herramienta": "🛠️", "cohete": "🚀",
}

DEMO = {
    "title": "4 pasos para crear tu primer short",
    "hook": "Haz esto antes de subir otro short",
    "cta": "Guárdalo y comenta SHORT",
    "steps": [
        {"n": 1, "titulo": "Elige una idea", "texto": "Busca un problema que la gente ya quiere resolver.", "icon": "idea"},
        {"n": 2, "titulo": "Escribe el gancho", "texto": "La primera frase decide si se quedan o se van.", "icon": "fuego"},
        {"n": 3, "titulo": "Muestra el proceso", "texto": "Cada paso necesita una imagen clara en pantalla.", "icon": "herramienta"},
        {"n": 4, "titulo": "Cierra con acción", "texto": "Pide un comentario o que guarden el video.", "icon": "cohete"},
    ],
}


def _safe_text(s, n=140):
    return " ".join(str(s or "").split())[:n].strip()


def _plan_from_ai(tema, n_steps=4):
    import llm
    prompt = f"""Eres guionista de reels explicativos virales en español.
Devuelve SOLO JSON válido:
{{"title":"...","hook":"...","cta":"...","steps":[{{"n":1,"titulo":"...","texto":"...","icon":"idea"}}]}}
Reglas:
- {n_steps} pasos (3-5).
- hook: 4-10 palabras, muy directo.
- titulo: 2-5 palabras.
- texto: 8-16 palabras, claro y concreto.
- icon: uno de {list(ICONS.keys())}
- CTA corto.
- Tema: {tema}
"""
    def _check(text):
        import re, json as _json
        m = re.search(r'\{.*\}', str(text), re.S)
        if not m: return None
        d = _json.loads(m.group(0))
        steps = d.get("steps")
        if not isinstance(steps, list) or len(steps) < 3: return None
        clean=[]
        for i, stp in enumerate(steps[:5], 1):
            icon = stp.get("icon") if stp.get("icon") in ICONS else "idea"
            clean.append({
                "n": i,
                "titulo": _safe_text(stp.get("titulo") or f"Paso {i}", 40),
                "texto": _safe_text(stp.get("texto") or "", 140),
                "icon": icon,
            })
        if not clean: return None
        return {
            "title": _safe_text(d.get("title") or tema or "Video explicativo", 100),
            "hook": _safe_text(d.get("hook") or "Mira esto", 80),
            "cta": _safe_text(d.get("cta") or "Guárdalo y comenta", 80),
            "steps": clean,
        }
    return llm.ask(prompt, check=_check)


def _bg(i, size=(W, H)):
    from PIL import Image, ImageDraw
    w, h = size
    top, mid, accent = PALETTES[i % len(PALETTES)]
    img = Image.new("RGB", (w, h), top)
    px = img.load()
    for y in range(h):
        t = y / max(1, h-1)
        c = tuple(int(top[j]*(1-t) + mid[j]*t) for j in range(3))
        for x in range(w):
            px[x, y] = c
    d = ImageDraw.Draw(img, "RGBA")
    # glow
    for r in range(500, 0, -25):
        a = int(26 * (1-r/500))
        d.ellipse([w*0.5-r, h*0.32-r, w*0.5+r, h*0.32+r], fill=accent+(a,))
    # grid lines
    for y in range(0, h, 120):
        d.line([0, y, w, y], fill=(255,255,255,10), width=1)
    for x in range(0, w, 120):
        d.line([x, 0, x, h], fill=(255,255,255,10), width=1)
    return img
import math
from PIL import Image, ImageDraw, ImageFont

def _font(size, bold=True):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _wrap(text, max_chars=18):
    words = str(text or "").split()
    lines, line = [], ""
    for w in words:
        t = (line + " " + w).strip()
        if len(t) > max_chars and line:
            lines.append(line); line = w
        else:
            line = t
    if line: lines.append(line)
    return lines[:5]


def _draw_progress(d, step, total, accent):
    y = H - 110
    pad = 90
    w = W - pad*2
    d.rounded_rectangle([pad, y, pad+w, y+26], 13, fill=(255,255,255,35))
    fill = int(w * (step/max(1,total)))
    if fill > 0:
        d.rounded_rectangle([pad, y, pad+fill, y+26], 13, fill=accent+(235,))
    # step dots
    for i in range(total):
        cx = pad + int(w * ((i+0.5)/total))
        r = 16 if (i+1)==step else 10
        col = accent+(255,) if i < step else (255,255,255,70)
        d.ellipse([cx-r, y+13-r, cx+r, y+13+r], fill=col)


def _render_intro(plan, out):
    img = _bg(0)
    d = ImageDraw.Draw(img, "RGBA")
    accent = PALETTES[0][2]
    d.rounded_rectangle([120, 260, W-120, 390], 30, fill=accent+(230,))
    d.text((W/2, 292), "MIRA ESTO", font=_font(56), fill=(20,10,20,255), anchor="mt")
    # big hook
    lines = _wrap(plan.get("hook",""), 16)
    y = 520
    for ln in lines[:3]:
        d.text((W/2+3, y+3), ln, font=_font(92), fill=(0,0,0,180), anchor="mt")
        d.text((W/2, y), ln, font=_font(92), fill=(255,255,255,255), anchor="mt")
        y += 110
    # numbers row
    steps = plan.get("steps", [])
    n = len(steps)
    box_w = 150
    gap = 30
    total = n*box_w + (n-1)*gap
    x0 = (W-total)//2
    for i in range(n):
        x = x0 + i*(box_w+gap)
        d.rounded_rectangle([x, 1050, x+box_w, 1200], 28, fill=(255,255,255,25), outline=accent+(220,), width=4)
        d.text((x+box_w/2, 1085), str(i+1), font=_font(86), fill=accent+(255,), anchor="mt")
    d.text((W/2, 1320), plan.get("title","")[:60], font=_font(44), fill=(255,255,255,210), anchor="mt")
    _draw_progress(d, 0, max(1,n), accent)
    img.save(out, quality=92)
    return out


def _render_step(plan, step, idx, total, out):
    img = _bg(idx+1)
    d = ImageDraw.Draw(img, "RGBA")
    accent = PALETTES[(idx+1) % len(PALETTES)][2]
    # step badge
    d.rounded_rectangle([80, 180, 420, 300], 26, fill=accent+(235,))
    d.text((250, 205), f"PASO {step.get('n',idx+1)}", font=_font(62), fill=(15,10,15,255), anchor="mt")
    # icon circle
    cx, cy, r = W//2, 620, 220
    for rr in range(r, 0, -8):
        a = int(70*(1-rr/r))
        d.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], fill=accent+(a,))
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=accent+(240,), width=8)
    icon = ICONS.get(step.get("icon","idea"), "💡")
    # PIL default font can't render emoji reliably; draw number/icon fallback
    d.text((cx, cy-70), str(step.get("n",idx+1)), font=_font(170), fill=(255,255,255,245), anchor="mt")
    # title
    lines = _wrap(step.get("titulo",""), 16)
    y = 930
    for ln in lines[:2]:
        d.text((W/2+2, y+2), ln, font=_font(84), fill=(0,0,0,170), anchor="mt")
        d.text((W/2, y), ln, font=_font(84), fill=(255,255,255,255), anchor="mt")
        y += 100
    # body box
    body = step.get("texto","")
    blines = _wrap(body, 24)
    box_h = 90 + len(blines)*70
    d.rounded_rectangle([70, 1220, W-70, 1220+box_h], 30, fill=(0,0,0,110), outline=(255,255,255,35), width=2)
    yy = 1260
    for ln in blines[:4]:
        d.text((W/2, yy), ln, font=_font(48, False), fill=(245,245,245,255), anchor="mt")
        yy += 70
    _draw_progress(d, idx+1, total, accent)
    img.save(out, quality=92)
    return out


def _render_outro(plan, out):
    img = _bg(len(PALETTES)-1)
    d = ImageDraw.Draw(img, "RGBA")
    accent = PALETTES[-1][2]
    d.text((W/2, 420), "LISTO", font=_font(130), fill=accent+(255,), anchor="mt")
    lines = _wrap(plan.get("cta","Guárdalo y comenta"), 14)
    y = 700
    for ln in lines[:3]:
        d.text((W/2+2, y+2), ln, font=_font(86), fill=(0,0,0,170), anchor="mt")
        d.text((W/2, y), ln, font=_font(86), fill=(255,255,255,255), anchor="mt")
        y += 105
    d.rounded_rectangle([140, 1150, W-140, 1280], 32, fill=accent+(235,))
    d.text((W/2, 1182), "COMENTA / GUARDA", font=_font(52), fill=(15,10,15,255), anchor="mt")
    _draw_progress(d, len(plan.get("steps",[])), max(1,len(plan.get("steps",[]))), accent)
    img.save(out, quality=92)
    return out

def _zoompan(img, seg, seconds, zoom_in=True):
    frames = max(2, round(seconds * FPS))
    z = f"1+0.06*on/{frames}" if zoom_in else f"max(1.001,1.06-0.06*on/{frames})"
    vf = (f"scale=1296:2304:flags=lanczos," 
          f"zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={FPS},"
          f"format=yuv420p,setsar=1")
    cmd = ["ffmpeg","-y","-loglevel","error","-loop","1","-framerate",str(FPS),
           "-i",str(img),"-vf",vf,"-frames:v",str(frames),"-an",
           "-c:v","libx264","-preset",config.CLIP_PRESET,"-crf","20","-pix_fmt","yuv420p",str(seg)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg no pudo animar escena explicativa: " + (r.stderr or "")[-300:])


def build(plan, voice, work, st=None, alive=None):
    st = st or logx.Stages()
    alive = alive or (lambda: None)
    steps = plan["steps"]
    words_all, segs, audio = [], [], []
    cursor = 0.0

    # intro
    st.begin("voz y escenas")
    intro_txt = f"{plan.get('hook','Mira esto')}. {plan.get('title','') }."
    mp3 = work/"voz_intro.mp3"
    words = _tts_retry(intro_txt, voice, mp3)
    d = _dur(mp3) or 3.0
    for w in words: words_all.append({"w":w["w"],"start":cursor+w["start"],"end":cursor+w["end"]})
    img = work/"intro.jpg"; _render_intro(plan, img)
    seg = work/"seg_intro.mp4"; _zoompan(img, seg, d, True)
    segs.append(seg); audio.append(mp3); cursor += d

    for i, step in enumerate(steps):
        alive()
        txt = f"Paso {step['n']}. {step['titulo']}. {step['texto']}"
        mp3 = work/f"voz_{i}.mp3"
        words = _tts_retry(txt, voice, mp3)
        d = _dur(mp3) or max(2.5, len(txt.split())/2.6)
        for w in words: words_all.append({"w":w["w"],"start":cursor+w["start"],"end":cursor+w["end"]})
        img = work/f"step_{i}.jpg"; _render_step(plan, step, i, len(steps), img)
        seg = work/f"seg_{i}.mp4"; _zoompan(img, seg, d, zoom_in=(i%2==0))
        segs.append(seg); audio.append(mp3); cursor += d
        print(f"    paso {i+1}/{len(steps)}: {d:.1f}s · {step['titulo']}", flush=True)

    # outro
    outro_txt = plan.get("cta","Guárdalo y comenta")
    mp3 = work/"voz_outro.mp3"
    words = _tts_retry(outro_txt, voice, mp3)
    d = _dur(mp3) or 2.5
    for w in words: words_all.append({"w":w["w"],"start":cursor+w["start"],"end":cursor+w["end"]})
    img = work/"outro.jpg"; _render_outro(plan, img)
    seg = work/"seg_outro.mp4"; _zoompan(img, seg, d, False)
    segs.append(seg); audio.append(mp3); cursor += d

    st.begin("montaje")
    listing = work/"video.txt"; listing.write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
    alist = work/"audio.txt"; alist.write_text("".join(f"file '{a.name}'\n" for a in audio), encoding="utf-8")
    silent = work/"silent.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",listing.name,"-c","copy",str(silent)], cwd=work, check=True, timeout=900)
    audio_m4a = work/"voz.m4a"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",alist.name,"-c:a","aac","-b:a","192k",str(audio_m4a)], cwd=work, check=True, timeout=600)
    total = min(_dur(silent), _dur(audio_m4a))
    subs = work/"subs.ass"; n = _build_ass(words_all, subs, total)
    print(f"  Montaje: {total:.1f}s · {n} bloques de subtítulos", flush=True)

    st.begin("render final")
    final = work/"final.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",silent.name,"-i",audio_m4a.name,
                    "-vf",f"ass={subs.name}",
                    "-af","loudnorm=I=-14:LRA=11:TP=-1.5",
                    "-c:v","libx264","-preset",config.CLIP_PRESET,"-crf","20",
                    "-pix_fmt","yuv420p","-c:a","aac","-b:a","160k",
                    "-shortest","-movflags","+faststart",final.name], cwd=work, check=True, timeout=1800)
    return final, words_all, total


def process(job):
    sid = job["source_id"]
    src = db.get_source(sid) or {}
    p = job.get("payload") or {}
    tema = " ".join(str(p.get("tema") or src.get("title") or "").split())[:300]
    voice = VOICES.get(str(p.get("voice") or DEFAULT_VOICE).lower(), VOICES[DEFAULT_VOICE])
    n_steps = max(3, min(5, int(p.get("steps") or 4)))
    use_ai = bool(tema) and not p.get("demo")
    work = Path(config.WORK_DIR) / f"expl_{sid[:8]}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    st = logx.Stages()
    try:
        db.set_source(sid, status="analyzing", error=None)
        st.begin("guion")
        if use_ai:
            try:
                plan = _plan_from_ai(tema, n_steps=n_steps)
                print(f"  Guion IA: {len(plan['steps'])} pasos", flush=True)
            except Exception:
                plan = dict(DEMO); plan["title"] = tema or DEMO["title"]
        else:
            plan = dict(DEMO)
            if tema: plan["title"] = tema[:100]
        db.set_source(sid, status="clipping")
        final, words_all, total = build(plan, voice, work, st=st)
        st.begin("subida")
        cid = str(uuid.uuid4())
        path = f"{sid}/{cid}.mp4"
        db.upload_clip(path, final)
        desc = f"{plan.get('hook','')}\n\n" + "\n".join([f"{s['n']}. {s['titulo']}: {s['texto']}" for s in plan.get('steps',[])])
        desc += f"\n\nCTA: {plan.get('cta','')}\n\n#explicativo #aprendeentiktok #datoscuriosos #shorts"
        m = {
            "title": (plan.get("title") or "Video explicativo")[:100],
            "score": 82,
            "reason": "Explicativo animado (hook + pasos + CTA).",
            "abs_start": 0.0,
            "abs_end": total,
            "description": desc[:1500],
        }
        db.save_clip(sid, src.get("user_id"), m, path, final.stat().st_size, words_all)
        db.set_source(sid, status="done", title=m["title"])
        db.finish_job(job["id"], ok=True)
        print(f"Explicativo listo: {m['title']} ({total:.0f}s) · {st.summary()}", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        jobq.fail(job, e, source_id=sid)
    finally:
        shutil.rmtree(work, ignore_errors=True)
