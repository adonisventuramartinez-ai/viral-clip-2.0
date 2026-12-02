"""Agnes AI: video e imágenes con IA gratis, repartido entre varias cuentas.

La API es compatible con OpenAI y el modelo `agnes-video-2.5-flash` está a $0
(promo). El tope real es de ~1 video por minuto **por cuenta**, así que aquí se
reparte el trabajo entre todas las llaves de `worker/agnes_keys.txt` o de las
variables AGNES_KEYS / AGNES_API_KEY / AGNES_API_KEY_2..99 (ver config.agnes_keys).

Nada de esto imprime llaves: los mensajes solo dicen el número de cuenta (#1, #2…).
"""
import json
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import config

ROOT = (os.environ.get("AGNES_API_ROOT") or "https://apihub.agnes-ai.com").rstrip("/")
BASE = (os.environ.get("AGNES_BASE_URL") or ROOT + "/v1").rstrip("/")
VIDEO_MODEL = (os.environ.get("AGNES_VIDEO_MODEL") or "agnes-video-2.5-flash").strip()
IMAGE_MODEL = (os.environ.get("AGNES_IMAGE_MODEL") or "agnes-image-2.5-flash").strip()
CHAT_MODEL = (os.environ.get("AGNES_CHAT_MODEL") or "agnes-3.0-flash").strip()


def _num(name, default):
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        return float(default)


# 1 petición de video por minuto y cuenta: se deja un margen para no comer 429.
VIDEO_GAP = _num("AGNES_VIDEO_GAP", 62)
IMAGE_GAP = _num("AGNES_IMAGE_GAP", 3)
VIDEO_TIMEOUT = _num("AGNES_VIDEO_TIMEOUT", 900)
POLL_EVERY = _num("AGNES_POLL_EVERY", 5)
# Cuánto aguantar con la cola de video llena antes de rendirse con ese clip.
BUSY_WAIT = _num("AGNES_BUSY_WAIT", 1200)

_LOCK = threading.Lock()
_cool = {}      # llave -> epoch hasta el que está castigada
_last = {}      # llave -> epoch de la última petición que consume cupo
_next = {}      # llave -> epoch del próximo hueco libre (turnos para varios hilos)
_reason = {}    # llave -> motivo del castigo (para el resumen)


def _log(*a, **k):
    """print con flush: el avance se ve al instante en docker logs."""
    k.setdefault("flush", True)
    print(*a, **k)


class AgnesError(RuntimeError):
    """La petición no se pudo completar (prompt inválido, tarea fallida…)."""


class NoKeys(AgnesError):
    """No hay ninguna cuenta configurada."""


class AllBusy(AgnesError):
    """Todas las cuentas están en castigo ahora mismo."""


def keys():
    return config.agnes_keys()


def accounts():
    """Cuántas cuentas hay y cuántas están libres (nunca muestra la llave)."""
    ks = keys()
    now = time.time()
    return {
        "total": len(ks),
        "ready": sum(1 for k in ks if _cool.get(k, 0) <= now),
        "cooling": [{"cuenta": i + 1, "motivo": _reason.get(k, ""),
                     "espera_s": max(0, round(_cool.get(k, 0) - now))}
                    for i, k in enumerate(ks) if _cool.get(k, 0) > now],
    }


def configured():
    return bool(keys())


def _cool_down(key, secs, why):
    _cool[key] = time.time() + max(5, secs)
    _reason[key] = why


def _http(url, key, payload=None, method="GET", timeout=120):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
               "User-Agent": "ClipForge/1.0"}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, dict(r.headers), raw
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def _json(raw, where):
    try:
        return json.loads(raw.decode("utf-8", "replace") or "{}")
    except ValueError:
        raise AgnesError(f"respuesta ilegible de Agnes ({where}): {raw[:160]!r}") from None


def _classify(status, headers, raw, what):
    """Convierte un HTTP de Agnes en castigo de la cuenta o error definitivo."""
    txt = raw.decode("utf-8", "replace")
    low = txt.lower()
    if status in (401, 403):
        return "auth", f"llave rechazada ({status})", 3600
    if status == 402:
        return "quota", "sin saldo/cupo en esta cuenta", 6 * 3600
    if status == 429:
        try:
            wait = float((headers or {}).get("retry-after") or 0)
        except (TypeError, ValueError):
            wait = 0
        return "quota", "límite por minuto", min(max(wait or 60, 30), 900)
    if status in (400, 404, 422):
        detail = txt[:200]
        try:
            js = json.loads(txt)
            detail = str(js.get("detail") or js.get("error") or detail)[:200]
        except ValueError:
            pass
        raise AgnesError(f"{what} rechazado ({status}): {detail}")
    if status >= 500:
        if "queue" in low or "full" in low:
            return "busy", "cola de video llena", 25
        return "busy", f"servidor ocupado ({status})", 20
    if "insufficient" in low or "balance" in low:
        return "quota", "sin saldo en esta cuenta", 6 * 3600
    return "transient", f"error {status}: {txt[:120]}", 30


def _rotate(fn, gap=0.0, log=_log):
    """Ejecuta fn(llave, índice) probando cuentas en orden de menos usada.

    fn debe devolver el resultado o lanzar; si lanza AgnesError de tipo auth/quota
    el que llama ya castigó la cuenta y se sigue con la siguiente.
    """
    ks = keys()
    if not ks:
        raise NoKeys(
            "Agnes AI no está configurado: agrega cuentas en worker/agnes_keys.txt "
            "(una por línea) o en AGNES_KEYS. Son gratis en platform.agnes-ai.com.")
    last = None
    tries = 0
    rounds = 0
    busy_until = None
    retry = False
    while tries < len(ks) * 3 and rounds < 60:
        now = time.time()
        with _LOCK:
            ready = [k for k in ks if _cool.get(k, 0) <= now]
            if not ready:
                waits = [max(0.0, _cool[k] - now) for k in ks]
                wait = min(waits) + 1
                if wait > 180:
                    raise AllBusy("todas las cuentas de Agnes están en castigo: "
                                  + ", ".join(f"#{i + 1} {_reason.get(k, '')} "
                                              f"({round(_cool[k] - now)}s)"
                                              for i, k in enumerate(ks) if _cool.get(k, 0) > now))
                log(f"    Agnes: todas ocupadas, espero {wait:.0f}s…")
            else:
                wait = 0
        if wait:
            time.sleep(wait)
            rounds += 1
            continue

        key = min(ready, key=lambda k: _last.get(k, 0.0))
        idx = ks.index(key) + 1
        if gap and not retry:
            # Reserva un turno por cuenta: si varios hilos piden a la vez, cada uno
            # se lleva su hueco (1/min) en vez de disparar todos juntos.
            with _LOCK:
                slot = max(time.time(), _next.get(key, 0.0))
                _next[key] = slot + gap
                _last[key] = slot
            wait_gap = slot - time.time()
            if wait_gap > 1:
                log(f"    Agnes: cuenta #{idx} ocupada, mi turno en {wait_gap:.0f}s…")
                time.sleep(wait_gap)
        else:
            # Un reintento tras "cola llena" no gastó cupo: entra de una.
            retry = False
            with _LOCK:
                _last[key] = time.time()
        try:
            return fn(key, idx)
        except _Busy as e:
            # La cola de Agnes está llena: no se castiga la cuenta, se espera.
            if busy_until is None:
                busy_until = time.time() + BUSY_WAIT
            if time.time() > busy_until:
                raise AgnesError(
                    f"Agnes tiene la cola de video llena desde hace {int(BUSY_WAIT / 60)} min. "
                    "No es tu cuenta: es el servidor gratis. Reintenta en un rato o usa el "
                    "formato 3D mientras tanto.") from None
            log(f"    Agnes: {e.why} · reintento en {e.secs:.0f}s…")
            time.sleep(e.secs + random.uniform(0, 8))
            retry = True
        except _Cooldown as e:
            _cool_down(key, e.secs, e.why)
            last = AgnesError(f"cuenta #{idx}: {e.why}")
            log(f"    Agnes: cuenta #{idx} descansando {e.secs}s ({e.why})")
            tries += 1
    raise last or AllBusy("Agnes no respondió con ninguna cuenta")


class _Cooldown(Exception):
    def __init__(self, secs, why):
        super().__init__(why)
        self.secs, self.why = secs, why


class _Busy(Exception):
    """La cola global de Agnes está llena: no es culpa de la cuenta, solo hay que esperar."""
    def __init__(self, secs, why):
        super().__init__(why)
        self.secs, self.why = secs, why


def _request(path, key, payload=None, method="POST", timeout=120, what="petición"):
    status, headers, raw = _http(path, key, payload, method, timeout)
    if status >= 400:
        kind, why, secs = _classify(status, headers, raw, what)
        if kind == "busy":
            raise _Busy(secs, why)
        if kind in ("auth", "quota", "transient"):
            raise _Cooldown(secs, why)
    return status, headers, raw


def _download(url, dest=None, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": "ClipForge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    if dest:
        Path(dest).write_bytes(data)
    return data


# ------------------------------------------------------------------ video

def create_video(prompt, seconds=5, aspect="9:16", seed=None, log=_log):
    """Crea una tarea de video y devuelve (bytes_mp4, cuenta).

    `seconds` se ajusta al rango que acepta el modelo (4–12 s).
    """
    secs = str(max(4, min(12, int(round(float(seconds))))))
    body = {"model": VIDEO_MODEL, "prompt": prompt, "seconds": secs,
            "mode": "text", "size": "720P", "aspect_ratio": aspect}

    def once(key, idx):
        if seed is not None:
            body["seed"] = int(seed)
        _s, _h, raw = _request(f"{BASE}/videos", key, body, what="video")
        js = _json(raw, "crear video")
        vid = js.get("video_id") or js.get("id") or js.get("task_id")
        if not vid:
            raise AgnesError(f"Agnes no devolvió el id del video: {str(js)[:200]}")
        log(f"    Agnes #{idx}: tarea {str(vid)[:18]}… ({secs}s, {aspect})")
        url = _wait_video(vid, key, idx, log=log)
        return _download(url), idx

    return _rotate(once, gap=VIDEO_GAP, log=log)


def _wait_video(video_id, key, idx, log=_log):
    q = urllib.parse.urlencode({"video_id": video_id, "model_name": VIDEO_MODEL})
    url = f"{ROOT}/agnesapi?{q}"
    t0 = time.time()
    delay = POLL_EVERY
    while time.time() - t0 < VIDEO_TIMEOUT:
        time.sleep(delay)
        status, _h, raw = _http(url, key, timeout=60)
        if status >= 400:
            kind, why, secs = _classify(status, {}, raw, "consultar video")
            if kind == "busy":
                raise _Busy(secs, why)
            if kind in ("auth", "quota", "transient"):
                raise _Cooldown(secs, why)
        js = _json(raw, "consultar video")
        state = str(js.get("status") or "").lower()
        pct = js.get("progress")
        if state in ("completed", "succeeded", "success", "done"):
            link = js.get("url") or (js.get("data") or {}).get("url")
            if not link:
                raise AgnesError(f"video completado sin enlace: {str(js)[:200]}")
            return link
        if state in ("failed", "error", "cancelled", "canceled"):
            raise AgnesError(f"Agnes falló el video: {str(js.get('error') or js)[:240]}")
        log(f"    Agnes #{idx}: {state or 'procesando'} {pct if pct is not None else ''}% "
            f"({time.time() - t0:.0f}s)")
        delay = min(delay + 2, 12)
    raise AgnesError(f"Agnes tardó más de {int(VIDEO_TIMEOUT)}s en el video {video_id}")


# ------------------------------------------------------------------ imágenes

def create_image(prompt, size="1K", ratio="9:16", seed=None, log=_log):
    """Imagen 9:16 (por defecto). Devuelve (bytes, cuenta)."""
    body = {"model": IMAGE_MODEL, "prompt": prompt, "size": size, "ratio": ratio,
            "extra_body": {"response_format": "url"}}
    if seed is not None:
        body["seed"] = int(seed)

    def once(key, idx):
        _s, _h, raw = _request(f"{BASE}/images/generations", key, body, timeout=360,
                               what="imagen")
        js = _json(raw, "crear imagen")
        item = (js.get("data") or [{}])[0]
        if item.get("b64_json"):
            import base64
            data = base64.b64decode(item["b64_json"])
        elif item.get("url"):
            data = _download(item["url"], timeout=180)
        else:
            raise AgnesError(f"Agnes no devolvió la imagen: {str(js)[:200]}")
        log(f"    Agnes #{idx}: imagen {len(data) // 1024} KB")
        return data, idx

    return _rotate(once, gap=IMAGE_GAP, log=log)


# ------------------------------------------------------------------ texto/visión

def ask(prompt, images=None, max_tokens=1200, timeout=180):
    """Texto (y visión, si se pasan imágenes) con la misma rotación de cuentas."""
    content = prompt
    if images:
        content = [{"type": "text", "text": prompt}]
        for img in images:
            if isinstance(img, (bytes, bytearray)):
                import base64
                info = _sniff(img)
                uri = f"data:{info};base64," + base64.b64encode(bytes(img)).decode()
            else:
                uri = str(img)
            content.append({"type": "image_url", "image_url": {"url": uri}})
    body = {"model": CHAT_MODEL, "messages": [{"role": "user", "content": content}],
            "max_tokens": max_tokens}

    def once(key, idx):
        _s, _h, raw = _request(f"{BASE}/chat/completions", key, body, timeout=timeout,
                               what="consulta de texto")
        js = _json(raw, "texto")
        try:
            return js["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AgnesError(f"respuesta rara de Agnes: {str(js)[:200]}")

    return _rotate(once, gap=0.0)


def _sniff(data):
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    return "image/jpeg"


def status():
    acc = accounts()
    return {"modelo": VIDEO_MODEL, **acc}
