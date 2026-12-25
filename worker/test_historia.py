"""Historias animadas: validación del guion y un trabajo completo con base de datos simulada.
Uso: python test_historia.py   (dentro del contenedor o con las dependencias del worker)."""
import json
import sys
import tempfile
import types
from pathlib import Path

log = {"status": [], "uploads": [], "clips": [], "finish": []}
db = types.ModuleType("db")
db.get_source = lambda sid: {"id": sid, "title": "x", "user_id": None}
db.set_source = lambda sid, **f: log["status"].append(f.get("status"))
db.source_exists = lambda sid: True
db.reset_source_outputs = lambda sid: 0
db.upload_clip = lambda path, f: log["uploads"].append((path, Path(f).stat().st_size))
db.save_clip = lambda *a: log["clips"].append(a) or "clip-1"
db.finish_job = lambda jid, ok, error=None: log["finish"].append(ok)
db.retry_job = lambda *a, **k: log["finish"].append(False)
sys.modules["db"] = db

import config  # noqa: E402
import historia_animada as h  # noqa: E402

fails = 0


def check(name, cond):
    global fails
    fails += not cond
    print(("ok   " if cond else "FALLA"), name)


bad = {"title": "t", "scenes": [{"narracion": "a b c", "fondo": "luna", "emocion": "Enojado", "objeto": "pistola"}] * 3}
sc = h.validate_plan(bad)["scenes"][0]
check("asset no permitido se reemplaza", (sc["fondo"], sc["objeto"], sc["emocion"]) == ("calle_noche", "nada", "enojado"))
check("guion sin escenas se rechaza", h.validate_plan({"scenes": []}) is None)
check("texto plano se parte en escenas",
      len(h.plan_from_text("Firmó un contrato una noche oscura. Después tuvo mucho miedo de todo.")["scenes"]) == 2)
check("guion JSON de 1 escena vale", len(h.plan_from_text(json.dumps({"scenes": [{"narracion": "hola"}]}))["scenes"]) == 1)
llm = types.ModuleType("llm")
llm.ask = lambda prompt, check: check("```json\n" + json.dumps(h.DEMO_PLAN) + "\n```")
sys.modules["llm"] = llm
check("respuesta de la IA se valida", len(h.plan_from_ai("tema", 30)["scenes"]) == 4)

config.WORK_DIR = tempfile.mkdtemp()
h.process({"id": "j1", "source_id": "abcdef12-0000", "attempts": 1, "payload": {"demo": True, "voice": "mujer", "cta": "Sígueme"}})
check("el trabajo termina en done", log["status"][-1:] == ["done"] and log["finish"] == [True])
check("sube el clip", len(log["uploads"]) == 1 and log["uploads"][0][1] > 100_000 and len(log["clips"]) == 1)
print("fallos:", fails)
sys.exit(1 if fails else 0)
