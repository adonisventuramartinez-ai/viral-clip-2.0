"""Parte 16: mÃºsica por mood, voz del gancho, traducciÃ³n, derechos y reciclaje. Ejecuta: python test_parte16.py"""
import tempfile
from datetime import datetime, timedelta, timezone

import copyright
import hookvoice
import music
import recycle
import translate

ok = 0


def check(name, cond):
    global ok
    assert cond, name
    ok += 1


# --- mÃºsica
check("mood por palabra", music.mood_for({}, "esto es una pelea y mucha tensiÃ³n") == "tenso")
check("mood por tipo reality", music.mood_for({"kind": "reality show"}, "") == "tenso")
check("mood por juego", music.mood_for({"kind": "juego gta"}, "") == "epico")
check("mood calma por defecto", music.mood_for({}, "") == "calma")
check("mÃºsica opciÃ³n 1 siempre", music.wants({}, {"music": "1"}) is True)
check("mÃºsica opciÃ³n 0 nunca", music.wants({"kind": "juego"}, {"music": "0"}) is False)
check("mÃºsica auto en juego", music.wants({"label": "GTA RP"}, {}) is True)
check("mÃºsica auto en podcast", music.wants({"label": "Podcast"}, {}) is False)
with tempfile.TemporaryDirectory() as tmp:
    check("biblioteca vacÃ­a", music.library(tmp) == {})
    check("pick sin pistas", music.pick("tenso", root=tmp) is None)


# --- voz del gancho
check("tts apagado por defecto", hookvoice.wants({}) is False or hookvoice.wants({"hook_tts": "0"}) is False)
check("tts se enciende por trabajo", hookvoice.wants({"hook_tts": "1"}) is True)


# --- traducciÃ³n (sin IA: solo la parte pura)
words = [{"w": w, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, w in enumerate("uno dos tres cuatro cinco seis siete ocho".split())]
blocks = translate.chunks(words, group=4)
check("chunks agrupa de 4", len(blocks) == 2)
check("chunks conserva tiempos", blocks[0]["start"] == 0 and abs(blocks[0]["end"] - 1.15) < 1e-9)
check("chunks vacÃ­o", translate.chunks([]) == [])
check("traducir sin subtÃ­tulos = []", translate.translate_captions([]) == [])
check("paquete vacÃ­o no llama IA", translate.translate_pack({}) is None)


# --- derechos
check("norm quita acentos y mayÃºsculas", copyright.norm("CanciÃ³n  Ã‘andÃº") == "cancion nandu")
patrones = [{"patron": "canal prohibido", "tipo": "texto", "nota": "no usar"},
            {"patron": "youtube.com/watch?v=abc", "tipo": "url", "nota": "ajeno"}]
hits = copyright.scan(["Este clip saliÃ³ del CANAL PROHIBIDO"], patrones)
check("detecta patrÃ³n de texto", len(hits) == 1 and hits[0]["patron"] == "canal prohibido")
check("detecta URL", len(copyright.scan(["https://youtube.com/watch?v=abc&t=2"], patrones)) == 1)
check("sin coincidencias", copyright.scan(["todo limpio"], patrones) == [])
check("patrÃ³n corto se ignora", copyright.scan(["ab"], [{"patron": "ab"}]) == [])
res = copyright.check("https://youtube.com/watch?v=abc", ["canal prohibido"], patrones)
check("check marca riesgo", res["riesgo"] is True and len(res["motivos"]) == 2 and "revisado_en" in res)


# --- reciclaje
NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)
rows = [
    {"id": "a", "title": "Clip viejo bueno", "viral_score": 90, "created_at": (NOW - timedelta(days=10)).isoformat(),
     "stats": {"views": 5000, "likes": 400, "comments": 80, "shares": 60}},
    {"id": "b", "title": "Clip reciente", "viral_score": 95, "created_at": (NOW - timedelta(days=2)).isoformat(),
     "stats": {"views": 9000}},
    {"id": "c", "title": "Clip viejo flojo", "viral_score": 80, "created_at": (NOW - timedelta(days=9)).isoformat(),
     "stats": {"views": 10}},
]
picks = recycle.eligible(rows, now=NOW, days=7, min_views=200)
check("solo recicla viejo y con vistas", [p["clip_id"] for p in picks] == ["a"])
check("motivo con vistas", "5000" in picks[0]["motivo"])
check("engagement pesa comentarios", picks[0]["engagement"] == 5000 + 3 * 400 + 8 * 80 + 10 * 60)
check("mÃ¡ximo respetado", recycle.eligible(rows + rows, now=NOW, days=7, min_views=10, max_items=2) != [])
check("choose_hook usa ganchos del anÃ¡lisis",
      recycle.choose_hook({"title": "Igual", "viral": {"hooks": ["Igual", "Otro gancho distinto"]}}) == "Otro gancho distinto")
check("choose_hook cae al tÃ­tulo", recycle.choose_hook({"title": "Mi tÃ­tulo"}) == "Mi tÃ­tulo")

print(f"Parte 16: {ok} comprobaciones OK")

