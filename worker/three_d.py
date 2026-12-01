"""Escenas 3D animadas sin GPU ni navegador.

Motor propio: mallas (esferas, toros, cilindros, superelipsoides) -> cámara en órbita ->
sombreado con 3 luces + rim de color + niebla -> rasterizado con OpenCV y ffmpeg.
Cada escena sale como MP4 silencioso 1080x1920 que luego se monta con la voz y los
subtítulos del resto del pipeline. Todo local: sin Node, sin Chrome, sin APIs de pago.
"""
import math
import re
import subprocess

import cv2
import numpy as np

W, H = 1080, 1920
CW, CH = W, H              # lienzo interno (supersampling)
FPS = 30
ORBIT_SPEED = 0.78         # rad/s que gira la cámara (movimiento continuo entre escenas)
FLOOR_Y = -1.05
FOV = 42.0

PALETTES = {
    "misterio": {"bg": ((0.030, 0.045, 0.070), (0.003, 0.005, 0.010)),
                 "obj": (0.55, 0.62, 0.74), "accent": (1.00, 0.84, 0.25), "floor": (0.05, 0.07, 0.10)},
    "historia": {"bg": ((0.085, 0.065, 0.040), (0.008, 0.006, 0.004)),
                 "obj": (0.82, 0.62, 0.34), "accent": (0.92, 0.71, 0.34), "floor": (0.09, 0.07, 0.045)},
    "ciencia": {"bg": ((0.018, 0.055, 0.120), (0.002, 0.007, 0.018)),
                "obj": (0.60, 0.90, 1.00), "accent": (0.20, 0.90, 1.00), "floor": (0.03, 0.075, 0.12)},
    "dinero": {"bg": ((0.065, 0.050, 0.022), (0.007, 0.005, 0.002)),
               "obj": (1.00, 0.80, 0.32), "accent": (1.00, 0.82, 0.36), "floor": (0.075, 0.055, 0.028)},
    "3d": {"bg": ((0.040, 0.022, 0.080), (0.003, 0.002, 0.009)),
           "obj": (0.88, 0.92, 1.00), "accent": (0.62, 0.42, 1.00), "floor": (0.045, 0.030, 0.085)},
}

_KEYS = [
    ("coin", ("dinero", "rico", "millon", "millonario", "oro", "banco", "precio", "cuesta", "pago",
              "fortuna", "quiebra", "quebro", "bancarrota", "deuda", "dolar", "euro", "sueldo",
              "inversion", "invertir", "acciones", "bolsa", "bitcoin", "cripto", "billetera", "salario")),
    ("brain", ("cerebro", "mente", "dormir", "sueno", "recuerdo", "memoria", "neurona", "piensa")),
    ("atom", ("atomo", "ciencia", "cuerpo", "celula", "adn", "virus", "energia", "experimento", "molecula")),
    ("planet", ("planeta", "tierra", "espacio", "luna", "sol", "universo", "gravedad", "nasa", "orbita")),
    ("phone", ("telefono", "celular", "movil", "app", "redes", "internet", "pantalla", "whatsapp", "mensaje")),
    ("headphone", ("musica", "audio", "auricular", "sonido", "ruido", "cancion", "voz")),
]


def _fold(s):
    s = str(s).lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        s = s.replace(a, b)
    return s


def pick_object(*texts):
    """Elige el preset 3D por palabras completas, pesando cuántas veces aparece cada tema."""
    blob = _fold(" ".join(str(t) for t in texts))
    words = re.findall(r"[a-z0-9]+", blob)
    best, best_score = "gyro", 0
    for name, keys in _KEYS:
        score = 0
        for k in keys:
            score += words.count(k) + words.count(k + "s") + words.count(k + "es")
        if score > best_score:
            best, best_score = name, score
    return best


# --------------------------------------------------------------------------- mallas
def _norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)


def uv_sphere(r=1.0, nu=32, nv=16):
    verts, faces = [], []
    for j in range(nv + 1):
        v = math.pi * j / nv
        for i in range(nu):
            u = 2 * math.pi * i / nu
            verts.append([r * math.sin(v) * math.cos(u), r * math.cos(v), r * math.sin(v) * math.sin(u)])
    for j in range(nv):
        for i in range(nu):
            a = j * nu + i
            b = j * nu + (i + 1) % nu
            c = (j + 1) * nu + (i + 1) % nu
            d = (j + 1) * nu + i
            faces.append([a, b, c])
            faces.append([a, c, d])
    return np.array(verts, np.float32), np.array(faces, np.int32)


def torus_mesh(R=1.0, r=0.2, nu=32, nv=10):
    verts, faces = [], []
    for i in range(nu):
        u = 2 * math.pi * i / nu
        cu, su = math.cos(u), math.sin(u)
        for j in range(nv):
            v = 2 * math.pi * j / nv
            cv, sv = math.cos(v), math.sin(v)
            verts.append([(R + r * cv) * cu, r * sv, (R + r * cv) * su])
    for i in range(nu):
        for j in range(nv):
            a = i * nv + j
            b = ((i + 1) % nu) * nv + j
            c = ((i + 1) % nu) * nv + (j + 1) % nv
            d = i * nv + (j + 1) % nv
            faces.append([a, b, c])
            faces.append([a, c, d])
    return np.array(verts, np.float32), np.array(faces, np.int32)


def cyl_mesh(r=0.6, h=0.05, n=32):
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        verts += [[r * math.cos(a), -h, r * math.sin(a)], [r * math.cos(a), h, r * math.sin(a)]]
    top = len(verts)
    verts.append([0.0, h, 0.0])
    bot = len(verts)
    verts.append([0.0, -h, 0.0])
    for i in range(n):
        a0, a1 = 2 * i, 2 * ((i + 1) % n)
        b0, b1 = a0 + 1, a1 + 1
        faces += [[a0, a1, b1], [a0, b1, b0], [b0, b1, top], [a1, a0, bot]]
    # tapas (abanico)
    for i in range(n):
        a1 = 2 * ((i + 1) % n)
        faces += [[2 * i, top, a1], [2 * i, 2 * ((i + 1) % n) + 1, bot]]
    return np.array(verts, np.float32), np.array(faces, np.int32)


def superbox(a=0.55, b=1.05, c=0.06, e=0.35, nu=36, nv=18):
    """Caja redondeada tipo teléfono (superelipsoide)."""
    verts, faces = [], []
    for j in range(nv + 1):
        v = -math.pi / 2 + math.pi * j / nv
        cv, sv = math.cos(v), math.sin(v)
        for i in range(nu):
            u = -math.pi + 2 * math.pi * i / nu
            cu, su = math.cos(u), math.sin(u)
            x = a * math.copysign(abs(cv) ** e, cv) * math.copysign(abs(cu) ** e, cu)
            y = b * math.copysign(abs(sv) ** e, sv)
            z = c * math.copysign(abs(cv) ** e, cv) * math.copysign(abs(su) ** e, su)
            verts.append([x, y, z])
    for j in range(nv):
        for i in range(nu):
            p = j * nu + i
            q = j * nu + (i + 1) % nu
            r = (j + 1) * nu + (i + 1) % nu
            s = (j + 1) * nu + i
            faces += [[p, q, r], [p, r, s]]
    return np.array(verts, np.float32), np.array(faces, np.int32)


def quad_mesh(a, b, z=0.0):
    verts = np.array([[-a, -b, z], [a, -b, z], [a, b, z], [-a, b, z]], np.float32)
    return verts, np.array([[0, 1, 2], [0, 2, 3]], np.int32)


def rot3(ax=0.0, ay=0.0, az=0.0):
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float32)
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float32)
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float32)
    return my @ mx @ mz


class Part:
    __slots__ = ("verts", "faces", "color", "spec", "emit", "nfn", "xf", "prio")

    def __init__(self, verts, faces, color, spec=0.4, emit=0.0, nfn=None, xf=None, prio=0):
        self.verts = verts
        self.faces = faces
        self.color = np.array(color, np.float32)
        self.spec = spec
        self.emit = emit
        self.nfn = nfn
        self.prio = prio
        self.xf = xf or (lambda t: (np.eye(3, dtype=np.float32), np.zeros(3, np.float32)))


def _xf(rx=0.0, ry=0.0, rz=0.0, tx=0.0, ty=0.0, tz=0.0, spin=0.0, axis="y"):
    def f(t):
        ax, ay, az = rx, ry, rz
        if spin:
            if axis == "y":
                ay += spin * t
            elif axis == "x":
                ax += spin * t
            else:
                az += spin * t
        return rot3(ax, ay, az), np.array([tx, ty, tz], np.float32)
    return f


# --------------------------------------------------------------------------- objetos
def _sphere_part(r, color, spec=0.4, emit=0.0, center=(0, 0, 0), **xf):
    v, f = uv_sphere(r)
    c = np.array(center, np.float32)
    part = Part(v, f, color, spec, emit, nfn=lambda p, c=c: _norm(p - c), xf=_xf(**xf))
    return part


def _obj_coins(t):
    parts = []
    for i, (y, r) in enumerate(((-0.95, 0.60), (-0.86, 0.58), (-0.77, 0.56))):
        v, f = cyl_mesh(r, 0.042, 40)
        parts.append(Part(v, f, (1.0, 0.79, 0.30), 0.75, 0.03,
                          xf=_xf(rx=0.04 * i, rz=0.12 * i, ty=y, spin=0.55, axis="y")))
    v, f = cyl_mesh(0.44, 0.048, 40)
    parts.append(Part(v, f, (1.0, 0.86, 0.44), 0.9, 0.05,
                      xf=_xf(rx=1.30, tx=0.02, ty=0.05, spin=1.1, axis="y")))
    parts.append(_sphere_part(0.12, (0.55, 0.40, 0.12), 0.3, 0.0, (0.0, 0.0, 0.0),
                              rx=1.30, tx=0.02, ty=0.05, spin=1.1, axis="y"))
    return parts


def _obj_brain(t):
    parts = []
    base = (0.95, 0.60, 0.68)
    specs = [(0.0, 0.10, 0.0, 0.60), (0.44, 0.22, 0.05, 0.34), (-0.46, 0.24, 0.0, 0.33),
             (0.16, 0.50, 0.10, 0.31), (-0.18, 0.46, -0.10, 0.30), (0.0, -0.24, 0.16, 0.33)]
    for i, (x, y, z, r) in enumerate(specs):
        parts.append(_sphere_part(r, base, 0.35, 0.02, (x, y, z), spin=0.55, axis="y"))
    v, f = cyl_mesh(0.13, 0.20, 24)
    parts.append(Part(v, f, (0.85, 0.50, 0.58), 0.3, 0.0, xf=_xf(tx=0.0, ty=-0.66)))
    return parts


def _obj_atom(t):
    parts = [_sphere_part(0.40, (0.62, 0.90, 1.0), 0.6, 0.16)]
    for i, (rx, rz) in enumerate(((0.0, 0.0), (1.05, 0.45), (-1.05, -0.45))):
        v, f = torus_mesh(0.90, 0.022, 44, 10)
        parts.append(Part(v, f, (0.35, 0.88, 1.0), 0.7, 0.28,
                          xf=_xf(rx=rx, rz=rz, spin=0.70, axis="y")))
    for i in range(3):
        a = i * 2.094
        parts.append(_sphere_part(0.075, (1.0, 0.96, 0.78), 0.4, 0.9,
                                  (math.cos(a) * 0.90, 0.0, math.sin(a) * 0.90),
                                  spin=0.70, axis="y"))
    return parts


def _obj_planet(t):
    parts = [_sphere_part(0.72, (0.24, 0.52, 0.92), 0.35, 0.02, spin=0.45, axis="y")]
    v, f = torus_mesh(1.14, 0.022, 48, 10)
    parts.append(Part(v, f, (0.70, 0.82, 1.0), 0.5, 0.25, xf=_xf(rx=1.18, rz=0.18)))
    parts.append(_sphere_part(0.10, (0.92, 0.92, 0.96), 0.4, 0.15, (1.30, 0.55, 0.30)))
    return parts


def _panel(w, h, x, y, z, color, spec=0.4, emit=0.35, xf=None):
    """Rectángulo plano colocado en la cara frontal del teléfono (pantalla, iconos...)."""
    v, f = quad_mesh(w, h, 0.0)
    v = v + np.array([x, y, z], np.float32)
    # capa fija por altura: la pantalla siempre encima del marco, los iconos encima de todo
    return Part(v, f, color, spec, emit, xf=xf, prio=1000 + int(round(z * 10000)))


def _obj_phone(t):
    # gira sobre sí mismo para que se vea el canto y la cámara trasera (3D de verdad)
    base = _CAM_AZ
    ry = base + 0.62 * math.sin(t * 0.60)

    def wobble(tt):
        return (rot3(0.08 * math.sin(tt * 1.1) + 0.05, ry + 0.06 * math.sin(tt * 1.6),
                     0.04 * math.sin(tt * 1.7)),
                np.array([0.0, 0.06 * math.sin(tt * 1.3), 0.0], np.float32))

    def at(local, extra=None):
        """Coloca una pieza en coordenadas del teléfono respetando su rotación."""
        def f(tt):
            rot, trans = wobble(tt)
            r = rot if extra is None else rot @ extra
            return r, trans + rot @ np.array(local, np.float32)
        return f

    parts = []
    v, f = superbox(0.52, 1.02, 0.075)
    parts.append(Part(v, f, (0.30, 0.34, 0.44), 0.95, 0.0, xf=wobble))
    # marco negro + pantalla
    parts.append(_panel(0.475, 0.965, 0, 0, 0.080, (0.05, 0.06, 0.09), 0.5, 0.0, xf=wobble))
    parts.append(_panel(0.440, 0.930, 0, 0, 0.086, (0.22, 0.62, 1.0), 0.35, 0.60, xf=wobble))
    # interfaz: barra de estado, buscador, 9 iconos y dock
    parts.append(_panel(0.400, 0.040, 0, 0.840, 0.092, (0.06, 0.10, 0.22), 0.3, 0.25, xf=wobble))
    parts.append(_panel(0.340, 0.075, 0, 0.720, 0.092, (0.10, 0.16, 0.32), 0.3, 0.30, xf=wobble))
    icols = [(1.0, 0.42, 0.35), (1.0, 0.78, 0.30), (0.35, 0.92, 0.55),
             (0.35, 0.80, 1.0), (0.72, 0.45, 1.0), (1.0, 0.45, 0.80),
             (0.40, 0.95, 0.90), (0.95, 0.95, 0.95), (0.60, 0.85, 0.45)]
    for k, col in enumerate(icols):
        cx = -0.26 + (k % 3) * 0.26
        cy = 0.50 - (k // 3) * 0.24
        parts.append(_panel(0.155, 0.155, cx, cy, 0.092, col, 0.4, 0.55, xf=wobble))
    parts.append(_panel(0.380, 0.100, 0, -0.700, 0.092, (0.10, 0.15, 0.30), 0.3, 0.25, xf=wobble))
    # cámara trasera (se ve cuando el teléfono gira)
    v, f = cyl_mesh(0.17, 0.028, 28)
    parts.append(Part(v, f, (0.16, 0.18, 0.24), 0.9, 0.0,
                      xf=at((0.18, 0.62, -0.085), rot3(math.pi / 2, 0.0, 0.0))))
    for dx, dy in ((-0.06, 0.04), (0.06, -0.04)):
        v, f = uv_sphere(0.055)
        parts.append(Part(v, f, (0.08, 0.10, 0.16), 1.0, 0.0,
                          nfn=lambda p: _norm(p), xf=at((0.18 + dx, 0.62 + dy, -0.115))))
    # botones laterales
    v, f = superbox(0.012, 0.16, 0.030)
    parts.append(Part(v, f, (0.55, 0.58, 0.70), 0.8, 0.0, xf=at((0.52, 0.35, 0.0))))
    v, f = superbox(0.012, 0.10, 0.030)
    parts.append(Part(v, f, (0.55, 0.58, 0.70), 0.8, 0.0, xf=at((0.52, 0.05, 0.0))))
    return parts


def _obj_headphone(t):
    parts = []
    v, f = torus_mesh(0.86, 0.055, 48, 12)
    keep = []
    for tri in f:
        z = v[tri][:, 1].mean()
        if z > -0.15:
            keep.append(tri)
    parts.append(Part(v, np.array(keep, np.int32), (0.55, 0.58, 0.66), 0.8, 0.0,
                      xf=_xf(spin=0.55, axis="y")))
    for sign, col in ((-1, (0.95, 0.35, 0.55)), (1, (0.30, 0.75, 0.95))):
        v, f = cyl_mesh(0.28, 0.14, 28)
        parts.append(Part(v, f, col, 0.45, 0.05,
                          xf=_xf(rz=math.pi / 2, tx=0.78 * sign, ty=-0.18, spin=0.55, axis="y")))
        parts.append(_sphere_part(0.29, col, 0.45, 0.03, (0.78 * sign, -0.18, 0.0),
                                  spin=0.35, axis="y"))
    return parts


def _obj_gyro(t):
    parts = [_sphere_part(0.40, (0.82, 0.88, 0.98), 0.95, 0.05)]
    cols = [(0.70, 0.45, 1.0), (0.25, 0.85, 1.0), (0.95, 0.45, 0.85)]
    for i, (rx, rz) in enumerate(((0.0, 0.0), (1.10, 0.50), (-0.95, -0.60))):
        v, f = torus_mesh(0.82, 0.030, 48, 10)
        parts.append(Part(v, f, cols[i], 0.8, 0.30,
                          xf=_xf(rx=rx, rz=rz, spin=0.60 * (1 if i % 2 else -1), axis="y")))
    return parts


_OBJS = {"coin": _obj_coins, "brain": _obj_brain, "atom": _obj_atom, "planet": _obj_planet,
         "phone": _obj_phone, "headphone": _obj_headphone, "gyro": _obj_gyro}

_CAM_AZ = 0.0      # acimut de la cámara en el cuadro actual (para orientar objetos planos)


# --------------------------------------------------------------------------- render
class Camera:
    def __init__(self, origin, target):
        self.origin = np.asarray(origin, np.float32)
        fwd = target - self.origin
        self.fwd = fwd / np.linalg.norm(fwd)
        right = np.cross(self.fwd, np.array([0, 1, 0], np.float32))
        self.right = right / np.linalg.norm(right)
        self.up = np.cross(self.right, self.fwd)
        self.f = (CH / 2) / math.tan(math.radians(FOV / 2))

    def project(self, pts):
        rel = pts - self.origin
        x = rel @ self.right
        y = rel @ self.up
        z = rel @ self.fwd
        zz = np.maximum(z, 1e-4)
        sx = CW / 2 + self.f * x / zz
        sy = CH / 2 - self.f * y / zz
        return np.stack([sx, sy], axis=1), z


_BG_CACHE = {}


def _background(pal, key=None):
    key = key or id(pal)
    cached = _BG_CACHE.get((key, CW, CH))
    if cached is not None:
        return cached
    top = np.array(pal["bg"][0], np.float32)
    bot = np.array(pal["bg"][1], np.float32)
    k = np.linspace(0, 1, CH, dtype=np.float32)[:, None, None]
    img = np.repeat(top[None, None, :] * (1 - k) + bot[None, None, :] * k, CW, axis=1)
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    nx = (xx - CW / 2) / CH
    ny = (yy - CH * 0.52) / CH
    glow = np.exp(-(nx * nx * 7.0 + ny * ny * 5.0)).astype(np.float32)
    img += np.array(pal["accent"], np.float32) * (glow * 0.16)[:, :, None]
    r2 = nx * nx + ny * ny
    vig = np.clip(1.0 - 0.85 * np.clip(r2 - 0.10, 0, None), 0.25, 1.0).astype(np.float32)
    img *= vig[:, :, None]
    _BG_CACHE[(key, CW, CH)] = img
    return img


def _draw_floor(img, cam, pal):
    accent = np.array(pal["accent"], np.float32)
    base = np.array(pal["floor"], np.float32)
    for i in range(-9, 10):
        v = i * 0.62
        for pts in (np.array([[-5.5, FLOOR_Y, v], [5.5, FLOOR_Y, v]], np.float32),
                    np.array([[v, FLOOR_Y, -5.5], [v, FLOOR_Y, 5.5]], np.float32)):
            proj, z = cam.project(pts)
            if (z < 0.08).any():
                continue
            p1 = tuple(np.round(proj[0]).astype(int))
            p2 = tuple(np.round(proj[1]).astype(int))
            if max(abs(p1[0] - p2[0]), abs(p1[1] - p2[1])) > 4000:
                continue
            fade = math.exp(-(v * v) / 16.0)
            col = tuple((base * 1.7 + accent * 0.10 * fade).tolist())
            cv2.line(img, p1, p2, col, 2, cv2.LINE_8, shift=0)


def _draw_particles(img, cam, pal, t, index):
    rng = np.random.default_rng(1000 + index)
    n = 26
    base = rng.uniform(-2.4, 2.4, (n, 3)).astype(np.float32)
    base[:, 1] = rng.uniform(-0.7, 1.4, n)
    base[:, 2] = rng.uniform(-2.0, 1.4, n)
    i = np.arange(n, dtype=np.float32)
    # deriva continua: suben, se mecen y dan vueltas alrededor del objeto
    base[:, 1] += 0.45 * np.sin(t * 0.55 + i * 1.7)
    base[:, 0] += 0.20 * np.sin(t * 0.35 + i * 0.9)
    base[:, 2] += 0.20 * np.cos(t * 0.42 + i * 1.3)
    proj, z = cam.project(base)
    accent = np.array(pal["accent"], np.float32)
    for (x, y), zz in zip(proj, z):
        if zz < 0.2:
            continue
        r = max(1, int(3.2 / zz))
        a = float(np.clip(0.55 / zz, 0.05, 0.5))
        cv2.circle(img, (int(x), int(y)), r, tuple((accent * a).tolist()), -1, cv2.LINE_8)


def _shade_faces(cam, pts, faces, nrm, color, spec, emit, pal, t=0.0):
    tri = pts[faces]                       # (n,3,3)
    cen = tri.mean(axis=1)
    rel = cen - cam.origin
    dist = np.linalg.norm(rel, axis=1)
    view = _norm(rel)
    facing = np.abs(np.einsum("ij,ij->i", nrm, view))

    # luces que se mueven: el brillo recorre el objeto y se nota el 3D aunque la cámara vaya lenta
    a1 = t * 0.85
    L1 = _norm(np.array([[-0.55 + 0.85 * math.sin(a1), 0.80 + 0.18 * math.sin(a1 * 1.7),
                          0.55 + 0.85 * math.cos(a1 * 0.8)]], np.float32))[0]
    L2 = _norm(np.array([[0.85 * math.cos(t * 0.55), 0.30, -0.20 - 0.55 * math.sin(t * 0.55)]],
                        np.float32))[0]
    L3 = _norm(np.array([[0.10, -0.45, 0.95]], np.float32))[0]

    d1 = np.clip(nrm @ L1, 0, 1)
    d2 = np.clip(nrm @ L2, 0, 1)
    d3 = np.clip(nrm @ L3, 0, 1)
    half1 = _norm(view + L1[None, :])
    s1 = np.clip(np.einsum("ij,ij->i", nrm, half1), 0, 1) ** 56
    rim = (1.0 - facing) ** 3
    acc = np.array(pal["accent"], np.float32)

    # detalle de paneles: variación fina por celda para que el giro se lea
    cell = np.floor(cen * 2.6).sum(axis=1)
    panel = 1.0 + 0.055 * np.where(np.mod(cell, 2.0) < 1.0, 1.0, -1.0)

    col = color[None, :] * ((0.17 + 0.95 * d1 + 0.42 * d2 + 0.22 * d3)[:, None] * panel[:, None])
    col += (s1 * spec * 1.6)[:, None] * (0.85 + 0.15 * acc)
    col += (rim * 0.75 * (0.65 + 0.35 * math.sin(t * 1.15)))[:, None] * (acc * 0.85 + color[None, :] * 0.15)
    col += emit * color[None, :] * 1.9
    fog = np.clip(1.0 - np.exp(-np.maximum(dist - 2.0, 0) * 0.10), 0, 0.65)
    col = col * (1 - fog[:, None]) + np.array(pal["bg"][1], np.float32) * fog[:, None]
    return col, dist


def _canvas(ss=0.85):
    """Resolución interna de render (se escala a 1080x1920 en ffmpeg)."""
    global CW, CH
    CW, CH = int(round(W * ss)), int(round(H * ss))


def _bright(path, samples=4):
    """Fracción media de píxeles claros; sirve para detectar escenas vacías."""
    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    vals = []
    for i in range(samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (i + 0.5) / samples))
        ok, fr = cap.read()
        if ok:
            g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
            vals.append(float(np.mean(g > 90)))
    cap.release()
    return float(np.mean(vals)) if vals else 1.0


def render_segment(out_path, seconds, kind="gyro", fmt="3d", index=0, total=6, tries=3,
                   start_ang=0.0, spin_phase=0.0):
    """Genera una escena 3D animada en out_path (silenciosa, 1080x1920).

    `start_ang` y `spin_phase` dejan la cámara y el giro del objeto donde quedaron
    en la escena anterior, así todo el short se ve como un plano continuo.
    Si la escena sale casi vacía se vuelve a renderizar desde otro ángulo.
    """
    for attempt in range(max(1, tries)):
        _render_once(out_path, seconds, kind, fmt, start_ang + attempt * 1.4,
                     spin_phase + attempt * 2.0, shot=index + attempt)
        score = _bright(out_path)
        if score >= 0.05:
            return out_path
        print(f"    escena 3D casi vacía ({score:.3f}), reintento desde otro ángulo", flush=True)
    return out_path


# cada escena cambia de plano (distancia/altura) pero la órbita sigue de largo
_SHOTS = ((3.15, 0.55), (3.75, 0.95), (3.30, 0.30), (4.00, 1.15), (3.00, 0.70), (3.60, 0.15))


def _render_once(out_path, seconds, kind, fmt, start_ang=0.0, spin_phase=0.0, shot=0):
    rad0, oy0 = _SHOTS[shot % len(_SHOTS)]
    global _CAM_AZ
    frames = max(2, int(round(seconds * FPS)))
    pal = PALETTES.get(fmt, PALETTES["3d"])
    obj = _OBJS.get(kind, _OBJS["gyro"])
    _canvas()
    bg = _background(pal)

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{CW}x{CH}", "-r", str(FPS), "-i", "-",
           "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.35:5:5:0.0,setsar=1",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for f in range(frames):
            t = f / FPS
            tg = spin_phase + t                      # tiempo global (continuo entre escenas)
            k = min(1.0, t / max(seconds, 0.1))
            ease = k * k * (3 - 2 * k)
            ang = start_ang + ORBIT_SPEED * t
            # dolly-in de cada plano + respiración suave de la cámara
            rad = rad0 - 0.40 * ease + 0.16 * math.sin(ang * 1.7)
            oy = oy0 + 0.18 * ease + 0.09 * math.sin(ang * 1.1 + 1.1)
            # micro-shake para que nunca se sienta congelado
            ang += 0.012 * math.sin(tg * 9.7) + 0.007 * math.sin(tg * 6.3 + 1.7)
            oy += 0.024 * math.sin(tg * 8.1 + 0.4) + 0.013 * math.sin(tg * 12.9)
            cam = Camera((math.sin(ang) * rad, oy, math.cos(ang) * rad),
                         np.array([0.0, 0.0, 0.0], np.float32))
            img = bg.copy()
            _draw_floor(img, cam, pal)
            _draw_particles(img, cam, pal, tg, 0)
            _CAM_AZ = ang
            _draw_scene(img, cam, obj(tg), pal, t)
            frame = _post(img, pal, f)
            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:  # noqa: BLE001
            pass
        err = proc.stderr.read().decode("utf-8", "ignore")[-400:]
        code = proc.wait()
    if code != 0:
        raise RuntimeError("ffmpeg no pudo armar la escena 3D: " + err)
    return out_path


def _draw_scene(img, cam, parts, pal, t):
    tris = []   # (z, polígono 3x2, color)
    for part in parts:
        rot, trans = part.xf(t)
        pts = part.verts @ rot.T + trans
        proj, z = cam.project(pts)
        faces = part.faces
        tri_z = z[faces].min(axis=1)
        faces = faces[tri_z > 0.12]
        if len(faces) == 0:
            continue
        cen = pts[faces].mean(axis=1)
        view = _norm(cen - cam.origin)
        if part.nfn is not None:
            nrm = _norm(part.nfn((cen - trans) @ rot) @ rot)
        else:
            tri = pts[faces]
            nrm = _norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
        vis = np.einsum("ij,ij->i", nrm, view) < 0.01
        faces = faces[vis]
        if len(faces) == 0:
            continue
        col, dist = _shade_faces(cam, pts, faces, nrm[vis], part.color, part.spec, part.emit, pal, t)
        polys = proj[faces].astype(np.float32)
        tris.append((part.prio, dist, polys, col))
    if not tris:
        return
    prios = np.concatenate([np.full(len(t[1]), t[0], np.int32) for t in tris])
    zs = np.concatenate([t[1] for t in tris])
    polys = np.concatenate([t[2] for t in tris])
    cols = np.concatenate([t[3] for t in tris])
    # capa primero (pantalla sobre el cuerpo) y dentro de cada capa, lo lejano primero
    order = np.lexsort((-zs, prios))
    for i in order:
        cv2.fillPoly(img, [np.round(polys[i]).astype(np.int32)], tuple(float(v) for v in cols[i]), cv2.LINE_8, shift=0)


_GRAIN = {}


def _grain(key):
    """Capa de grano uint8 centrada en 128, cacheada (se mezcla con addWeighted)."""
    arr = _GRAIN.get(key)
    if arr is None:
        rng = np.random.default_rng(31 + key)
        arr = rng.integers(100, 156, (CH, CW, 3), dtype=np.uint8)
        _GRAIN[key] = arr
    return arr


def _post(img, pal, frame_no):
    """Bloom + grano, todo con OpenCV sobre uint8 (rápido)."""
    out = cv2.convertScaleAbs(img, alpha=255.0, beta=0.0)
    lum = cv2.cvtColor(out, cv2.COLOR_RGB2GRAY)
    glow = cv2.subtract(lum, 150)
    if cv2.countNonZero(glow):
        qw, qh = max(1, CW // 4), max(1, CH // 4)
        small = cv2.resize(glow, (qw, qh), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), 3.2)
        small3 = cv2.merge([small, small, small])
        acc = np.array(pal["accent"], np.float32) * 0.55 + 0.22
        tint = np.clip(acc, 1, 255).astype(np.uint8).reshape(1, 1, 3)
        small3 = cv2.multiply(small3, tint, scale=1.0 / 255.0)
        big3 = cv2.resize(small3, (CW, CH), interpolation=cv2.INTER_LINEAR)
        cv2.add(out, big3, out)
    cv2.addWeighted(out, 1.0, _grain(frame_no % 4), 0.05, -6.4, out)
    return out


def still(out_path, kind="gyro", fmt="3d", seconds=6.0, at=2.5):
    """Un fotograma en JPG para revisar el estilo."""
    from PIL import Image
    pal = PALETTES.get(fmt, PALETTES["3d"])
    obj = _OBJS.get(kind, _OBJS["gyro"])
    _canvas()
    t = at
    k = min(1.0, t / max(seconds, 0.1))
    ease = k * k * (3 - 2 * k)
    ang = 0.5 + 0.9 * ease
    rad = 4.55 - 0.75 * ease
    cam = Camera((math.sin(ang) * rad, 0.70, math.cos(ang) * rad), np.array([0.0, 0.02, 0.0], np.float32))
    img = _background(pal).copy()
    _draw_floor(img, cam, pal)
    _draw_particles(img, cam, pal, t, 0)
    _draw_scene(img, cam, obj(t), pal, t)
    frame = cv2.resize(_post(img, pal, 11), (W, H), interpolation=cv2.INTER_LANCZOS4)
    Image.fromarray(frame).save(out_path, quality=94)
    return out_path
