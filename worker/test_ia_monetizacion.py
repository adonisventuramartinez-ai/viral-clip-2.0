"""Duración real de los shorts con IA y etiqueta de contenido sintético al publicar."""
import sys
sys.path.insert(0, ".")
import os
os.environ.setdefault("SUPABASE_URL", "http://localhost"); os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "x")
import config, packager, publisher_yt, storyvideo, cine_ia

fails = 0
def check(name, ok):
    global fails
    print(("ok   " if ok else "FALLA"), name)
    fails += 0 if ok else 1

# 1) las escenas alcanzan la duración pedida (~6 s de voz por escena)
for secs in (30, 45, 65, 90):
    n = max(5, min(storyvideo.MAX_SCENES, round(secs / 6)))
    check(f"{secs}s -> {n} escenas (~{n*6}s)", abs(n * 6 - secs) <= 9 and n <= storyvideo.MAX_SCENES)
check("el parser acepta 14 escenas", storyvideo.MAX_SCENES >= 14 and cine_ia.MAX_SCENES >= 12)

# 2) etiqueta IA
ia = {"reason": "IA · Short contado (Misterio) con gancho, voz y subtítulos.", "description": "Un caso raro. Más.", "hashtags": ["#misterio"]}
humano = {"reason": "Clip viral de un directo", "description": "Algo pasó.", "hashtags": []}
check("clip IA detectado", packager.is_ai_made(ia) and not packager.is_ai_made(humano))
check("caption de clip IA lleva la etiqueta", config.AI_DISCLOSURE_TEXT in packager.caption_for(ia, "reels"))
check("caption normal no la lleva", config.AI_DISCLOSURE_TEXT not in packager.caption_for(humano, "reels"))

# 3) YouTube recibe containsSyntheticMedia
sent = {}
class R:
    ok = True; headers = {"Location": "http://x/up"}
    def json(self): return {"id": "V1"}
publisher_yt.access_token = lambda: "tok"
publisher_yt.requests.post = lambda url, **k: (sent.update(k.get("json") or {}) or R())
publisher_yt.requests.put = lambda url, **k: R()
publisher_yt.publish(b"x", "t", "d", [], synthetic=True)
check("YouTube marca contenido sintético", sent.get("status", {}).get("containsSyntheticMedia") is True)
sent.clear()
publisher_yt.publish(b"x", "t", "d", [])
check("sin IA no se marca", "containsSyntheticMedia" not in sent.get("status", {}))
# 4) Animación 3D (pixar)
import json, hyperframes
plan = cine_ia._parse(json.dumps({"title": "El robot de estrellas", "style": "", "character": "a small round rusty robot with huge blue eyes and a red scarf",
    "scenes": [{"narra": "Cada noche un robot recogia la basura de una ciudad dormida.", "visual": "the robot pushes a cart down a neon alley, steam rising"},
               {"narra": "Su sueno era ver las estrellas desde el techo mas alto.", "visual": "the robot climbs a ladder and gasps at the sky"}]}))
check("el plan guarda el personaje fijo", "rusty robot" in plan["character"])
v = cine_ia._visual(plan, plan["scenes"][0], 0, "pixar")
check("prompt pixar: personaje + look 3D, sin 35mm", "rusty robot" in v and "3D animated" in v and "35mm" not in v)
v2 = cine_ia._visual(plan, plan["scenes"][0], 0, "cine")
check("prompt cine sigue con look de película", "35mm" in v2)
check("pixar usa semilla fija y cortes más largos", cine_ia.style_of("pixar")["fixed_seed"] and cine_ia.style_of("pixar")["cut"] > cine_ia.style_of("cine")["cut"])
check("pixar sin temblor de cámara", "sin" not in cine_ia._vf(3, True, 0.5, cine_ia.STYLES["pixar"]["grade"]) and "sin(t" not in cine_ia._vf(3, True, 0.5, cine_ia.STYLES["pixar"]["grade"]))
check("cine conserva el temblor", "sin(t" in cine_ia._vf(3, True, 0.5))
check("tema de tarjetas pixar existe", "pixar" in hyperframes.THEMES and hyperframes.THEMES["pixar"]["look"] in hyperframes.LOOKS)
check("el prompt del plan incluye reglas pixar", "Pixar" in cine_ia._PLAN_PROMPT.format(seconds=45, tema="x", guion="", n=6, n2=5, visual_rules=cine_ia.style_of("pixar")["rules"]))
# 5) Stable Diffusion local (gratis en tu PC): servidor falso con la API de A1111
import base64, io, threading, tempfile, pathlib, http.server, localimg
from PIL import Image
buf = io.BytesIO(); Image.new("RGB", (512, 896), (200, 120, 60)).save(buf, "PNG"); PNG = buf.getvalue()
seen = {}
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        seen["path"] = self.path
        seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = json.dumps({"images": [base64.b64encode(PNG).decode()]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["LOCAL_SD_URL"] = f"http://127.0.0.1:{srv.server_port}"
check("localimg detecta la URL", localimg.configured())
tmp = pathlib.Path(tempfile.mkdtemp())
cine_ia._make_image(plan, plan["scenes"][0], 0, "pixar", tmp / "a.jpg")
check("imagen local guardada y pedida a /sdapi/v1/txt2img", (tmp / "a.jpg").stat().st_size > 2000 and seen["path"] == "/sdapi/v1/txt2img")
check("el prompt lleva personaje + look pixar, negativo sin marcas", "rusty robot" in seen["body"]["prompt"] and "Pixar" in seen["body"]["prompt"] and "watermark" in seen["body"]["negative_prompt"])
check("pixar: misma semilla en todas las escenas", seen["body"]["seed"] == 777)
parts = cine_ia._photo_shots(tmp / "a.jpg", tmp, "seg", 3.0, 2, grade=cine_ia.STYLES["pixar"]["grade"])
check("la imagen se anima en planos de video", all(p.exists() and p.stat().st_size > 5000 for p in parts))
os.environ["LOCAL_SD_URL"] = "http://127.0.0.1:1"
try:
    localimg.create_image("x"); ok = False
except localimg.LocalImgError as e:
    ok = "--api" in str(e)
check("si el generador está apagado el mensaje dice qué hacer", ok)
os.environ["LOCAL_SD_URL"] = ""
check("sin LOCAL_SD_URL queda apagado", not localimg.configured())
print("RESULTADO:", "OK" if not fails else f"{fails} fallos")
sys.exit(1 if fails else 0)
