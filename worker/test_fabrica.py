"""Parte 5: modo fábrica (fabrica.py). Ejecuta: python test_fabrica.py"""
from datetime import datetime, timezone

import fabrica as f

ok = 0


def check(name, cond):
    global ok
    assert cond, name
    ok += 1


def clip(score=85, secs=40, risks=None, title="Le dijo la verdad", tags=None, **kw):
    c = {"id": "c1", "title": title, "start_sec": 10, "end_sec": 10 + secs, "viral_score": score,
         "viral": {"score": score, "risks": risks or []}, "hashtags": tags or [], "viral_status": "review", "storage_path": "x.mp4"}
    c.update(kw)
    return c


R = f.normalize_rules({})

# --- reglas: entradas basura no revientan y se recortan
check("vacío usa defectos", R["min_score"] == 80 and R["auto_reject"] is False and R["networks"] == list(f.NETWORKS))
check("None/lista/texto", f.normalize_rules(None)["min_score"] == 80 and f.normalize_rules([1])["min_score"] == 80 and f.normalize_rules("x")["max_sec"] == 90)
check("recorta absurdos", f.normalize_rules({"min_score": 500})["min_score"] == 100 and f.normalize_rules({"min_score": -5})["min_score"] == 0)
check("NaN y texto", f.normalize_rules({"min_score": float("nan")})["min_score"] == 80 and f.normalize_rules({"min_score": "abc"})["min_score"] == 80)
check("min>max vuelve a defectos", (lambda r: (r["min_sec"], r["max_sec"]))(f.normalize_rules({"min_sec": 100, "max_sec": 20})) == (15, 90))
check("auto_reject solo con True exacto", f.normalize_rules({"auto_reject": "false"})["auto_reject"] is False and f.normalize_rules({"auto_reject": 1})["auto_reject"] is False and f.normalize_rules({"auto_reject": True})["auto_reject"] is True)
check("palabras: limpia y minúsculas", f.normalize_rules({"banned_words": [" Gratis ", "", 5, None, "ESTAFA"]})["banned_words"] == ["gratis", "estafa"])
check("redes desconocidas se ignoran", f.normalize_rules({"networks": ["tiktok", "youtube", "youtube"]})["networks"] == ["youtube"])
check("redes vacías = todas", f.normalize_rules({"networks": ["tiktok"]})["networks"] == list(f.NETWORKS))
check("min_networks no pasa del nº de redes", f.normalize_rules({"networks": ["youtube"], "min_networks": 3})["min_networks"] == 1)
check("preset ajustable", f.normalize_rules({"presets": {"youtube": {"max_sec": 120}}})["presets"]["youtube"]["max_sec"] == 120)
check("preset incoherente vuelve al base", f.normalize_rules({"presets": {"youtube": {"min_sec": 50, "max_sec": 10}}})["presets"]["youtube"] == f.PRESETS["youtube"])
check("hash cambia con las reglas", f.rules_hash(R) != f.rules_hash(f.normalize_rules({"min_score": 90})) and f.rules_hash(R) == f.rules_hash(f.normalize_rules({})))
check("normalizar es idempotente", f.normalize_rules(R) == R)

# --- evaluar
e = f.evaluate(clip(), R)
check("clip bueno se aprueba", e["decision"] == "approve" and e["reasons"] == [] and e["networks_ok"] == list(f.NETWORKS))
e = f.evaluate(clip(score=79), R)
check("justo bajo el mínimo: bandeja con motivo", e["decision"] == "review" and "79" in e["reasons"][0])
check("justo en el mínimo: aprueba", f.evaluate(clip(score=80), R)["decision"] == "approve")
check("riesgos: bandeja", f.evaluate(clip(risks=["violencia"]), R)["decision"] == "review")
check("riesgos tolerados si lo subes", f.evaluate(clip(risks=["a"]), f.normalize_rules({"max_risks": 1}))["decision"] == "approve")
check("muy corto", f.evaluate(clip(secs=8), R)["decision"] == "review")
check("muy largo", f.evaluate(clip(secs=120), R)["decision"] == "review")
check("sin puntaje: bandeja, nunca aprueba", f.evaluate({"title": "x", "start_sec": 0, "end_sec": 30, "viral": None, "viral_score": None}, R)["decision"] == "review")
check("puntaje basura", f.evaluate(clip(viral_score="abc", viral={"score": "zzz"}), R)["decision"] == "review")
check("duración rara (fin<inicio)", f.evaluate(clip(start_sec=50, end_sec=20), R)["decision"] == "review")
check("duración None", f.evaluate(clip(start_sec=None), R)["decision"] == "review")
check("viral no es dict", f.evaluate(clip(viral="mal", viral_score=90), R)["decision"] == "approve")
check("palabra prohibida en título", f.evaluate(clip(title="Gana dinero GRATIS ya"), f.normalize_rules({"banned_words": ["gratis"]}))["decision"] == "review")
check("palabra prohibida en el gancho", f.evaluate(clip(viral={"score": 90, "risks": [], "thumb_text": "Estafa total"}), f.normalize_rules({"banned_words": ["estafa"]}))["decision"] == "review")
check("palabra completa, no trozo", f.evaluate(clip(title="Gratitud eterna"), f.normalize_rules({"banned_words": ["grat"]}))["decision"] == "approve")
check("caracteres de regex no rompen", f.evaluate(clip(title="a+b"), f.normalize_rules({"banned_words": ["a+b", "(", "["]}))["decision"] == "review")

# --- presets por red
check("65 s no cabe en YouTube pero sí en FB e IG", f.networks_that_fit(clip(secs=65), R) == ["facebook", "instagram"])
check("45 s cabe en todas", f.networks_that_fit(clip(secs=45), R) == list(f.NETWORKS))
r2 = f.normalize_rules({"networks": ["youtube"], "max_sec": 120})
check("solo YouTube y 65 s: bandeja por red", (lambda e: e["decision"] == "review" and "red" in " ".join(e["reasons"]))(f.evaluate(clip(secs=65), r2)))
check("min_networks=3 exige las tres", f.evaluate(clip(secs=65), f.normalize_rules({"min_networks": 3}))["decision"] == "review")

# --- rechazo automático: solo si se activa
low = clip(score=20)
check("bajo y auto_reject apagado: bandeja, no rechaza", f.evaluate(low, R)["decision"] == "review")
check("bajo y auto_reject encendido: rechaza", f.evaluate(low, f.normalize_rules({"auto_reject": True}))["decision"] == "reject")
check("sin puntaje nunca se rechaza", f.evaluate({"viral": None, "viral_score": None}, f.normalize_rules({"auto_reject": True}))["decision"] == "review")


# --- una vuelta con base falsa
class Q:
    def __init__(s, t, name): s.t, s.name, s.f, s.upd, s.op = t, name, [], None, "select"
    def select(s, *_): return s
    def update(s, v): s.op, s.upd = "update", v; return s
    def eq(s, k, v): s.f.append(("eq", k, v)); return s
    def in_(s, k, v): s.f.append(("in", k, v)); return s
    def gte(s, *_): return s
    def order(s, *_, **__): return s
    def limit(s, *_): return s
    @property
    def not_(s): return s
    def is_(s, *_): return s
    def execute(s):
        class Res: pass
        r = Res()
        if s.name == "fabrica":
            r.data = s.t.cfg
        elif s.op == "select":
            r.data = [dict(c) for c in s.t.clips if c["viral_status"] in dict((k, v) for _, k, v in s.f).get("viral_status", f.STATUSES)]
        else:
            cid = dict((k, v) for t, k, v in s.f if t == "eq")["id"]
            allowed = dict((k, v) for t, k, v in s.f if t == "in").get("viral_status")
            tgt = [c for c in s.t.clips if c["id"] == cid and (allowed is None or c["viral_status"] in allowed)]
            for c in tgt:
                c.update(s.upd)
            s.t.writes.append((cid, s.upd))
            r.data = [dict(c) for c in tgt]
        return r


class FakeSB:
    def __init__(s, clips, cfg): s.clips, s.cfg, s.writes = clips, cfg, []
    def table(s, name): return Q(s, name)


class FakeDB:
    def __init__(s, clips, cfg): s.sb = FakeSB(clips, cfg)


NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)
mk = lambda i, **k: clip(id=f"c{i}", **k)
clips = [mk(1, score=90), mk(2, score=60), mk(3, score=95, risks=["x"]), mk(4, score=88, viral_status="approved"), mk(5, score=20)]
db = FakeDB(clips, [{"enabled": False, "reglas": {}}])
check("apagado: no toca nada", f.run_once(db, NOW) == {"approved": 0, "rejected": 0, "left": 0} and not db.sb.writes)

db = FakeDB(clips, [{"enabled": True, "reglas": {}}])
res = f.run_once(db, NOW)
st = {c["id"]: c["viral_status"] for c in clips}
check("aprueba solo al bueno", res["approved"] == 1 and st["c1"] == "approved")
check("dudosos se quedan en revisión con motivo", st["c2"] == "review" and st["c3"] == "review" and clips[1]["fabrica"]["reasons"])
check("sin auto_reject, el malo no se rechaza", st["c5"] == "review" and res["rejected"] == 0)
check("lo que ya aprobaste tú no se toca", not any(w[0] == "c4" for w in db.sb.writes))
n = len(db.sb.writes)
f.run_once(db, NOW)
check("misma regla: no reevalúa", len(db.sb.writes) == n)
db.sb.cfg = [{"enabled": True, "reglas": {"min_score": 50, "auto_reject": True}}]
res = f.run_once(db, NOW)
st = {c["id"]: c["viral_status"] for c in clips}
check("regla nueva reevalúa los de la bandeja", st["c2"] == "approved" and st["c5"] == "rejected" and res["rejected"] == 1)
check("riesgo sigue en bandeja", st["c3"] == "review")

# tope por vuelta
many = [mk(i, score=90) for i in range(10, 16)]
db = FakeDB(many, [{"enabled": True, "reglas": {"max_per_run": 2}}])
res = f.run_once(db, NOW)
check("respeta max_per_run", res["approved"] == 2 and res["left"] == 4 and sum(c["viral_status"] == "approved" for c in many) == 2)
res = f.run_once(db, NOW)
check("el resto sigue en la siguiente vuelta", res["approved"] == 2)

# carrera: lo cambiaste a mano justo antes de que se escribiera
class RaceSB(FakeSB):
    def table(s, name):
        q = Q(s, name)
        orig = q.execute
        def ex():
            if q.op == "update":
                for c in s.clips:
                    c["viral_status"] = "rejected"      # tú lo descartaste mientras tanto
            return orig()
        q.execute = ex
        return q
one = [mk(30, score=95)]
dbr = FakeDB(one, [{"enabled": True, "reglas": {}}]); dbr.sb = RaceSB(one, [{"enabled": True, "reglas": {}}])
res = f.run_once(dbr, NOW)
check("no pisa tu decisión manual", one[0]["viral_status"] == "rejected" and res["approved"] == 0)

# sin migración / sin red
class BrokenDB:
    class sb:
        @staticmethod
        def table(*_): raise RuntimeError("no existe la tabla")
check("sin migración 0028: apagado, sin error", f.run_once(BrokenDB, NOW) == {"approved": 0, "rejected": 0, "left": 0})

print(f"OK: {ok} comprobaciones de fabrica.py")
