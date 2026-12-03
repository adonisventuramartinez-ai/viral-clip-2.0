"""Limpieza de archivos viejos del worker.

No se ejecuta solo: es una herramienta manual y conservadora.
Por defecto solo *muestra* lo que borraría; hay que pasar --apply para borrar.

Reglas de seguridad:
  * Solo toca WORK_DIR y LOG_DIR.
  * Nunca borra nada modificado en las últimas N horas (por defecto 48).
  * Protege carpetas cuyo nombre empiece por "live", "rec" o "directo",
    donde viven segmentos de grabaciones que pueden seguir activas.
  * Nunca borra la carpeta raíz.

Uso:
    python maintenance.py                 # informe
    python maintenance.py --hours 24      # informe con otro umbral
    python maintenance.py --apply         # borra de verdad
    python maintenance.py --apply --logs  # además rota/apunta logs viejos
"""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import config

PROTEGIDOS = ("live", "rec", "directo", "grabacion", "grabación")


def human(n: float) -> str:
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _protegido(p: Path) -> bool:
    return any(part.lower().startswith(PROTEGIDOS) for part in p.parts)


def scan(root: Path, hours: float = 48) -> dict:
    """Cuenta y suma lo que se podría borrar, sin tocar nada."""
    root = Path(root)
    out = {"root": str(root), "existe": root.exists(), "archivos": 0, "bytes": 0,
           "carpetas": 0, "protegidos": 0, "ejemplos": []}
    if not root.exists():
        return out
    limite = time.time() - max(1.0, hours) * 3600
    for p in root.rglob("*"):
        try:
            if _protegido(p):
                out["protegidos"] += 1
                continue
            st = p.stat()
            if st.st_mtime >= limite:
                continue
            if p.is_file():
                out["archivos"] += 1
                out["bytes"] += st.st_size
                if len(out["ejemplos"]) < 8:
                    out["ejemplos"].append(f"{p.relative_to(root)} ({human(st.st_size)})")
            elif p.is_dir() and not any(p.iterdir()):
                out["carpetas"] += 1
        except OSError:
            continue
    return out


def cleanup(root: Path, hours: float = 48, apply: bool = False) -> dict:
    """Borra archivos viejos (y carpetas vacías) respetando las protecciones."""
    root = Path(root).resolve()
    res = scan(root, hours)
    res["borrados"] = 0
    res["liberado"] = 0
    res["aplicado"] = bool(apply)
    if not res["existe"] or not apply:
        return res

    limite = time.time() - max(1.0, hours) * 3600
    for p in sorted(root.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        try:
            if _protegido(p) or p.resolve() == root:
                continue
            st = p.stat()
            if st.st_mtime >= limite:
                continue
            if p.is_file():
                size = st.st_size
                p.unlink()
                res["borrados"] += 1
                res["liberado"] += size
            elif p.is_dir():
                p.rmdir()  # solo funciona si quedó vacía: así no borra nada en uso
        except OSError:
            continue
    return res


def rotate_logs(log_dir: Path, max_mb: int = 20) -> list:
    """Renombra worker.log a worker.log.1 si supera max_mb (los .1 viejos se pisan)."""
    log_dir = Path(log_dir)
    hecho = []
    if not log_dir.exists():
        return hecho
    for log in log_dir.glob("*.log"):
        try:
            if log.stat().st_size > max_mb * 1024 * 1024:
                destino = log.with_suffix(log.suffix + ".1")
                if destino.exists():
                    destino.unlink()
                shutil.move(str(log), str(destino))
                hecho.append(f"{log.name} → {destino.name} ({human(max_mb * 1024 * 1024)}+)")
        except OSError:
            continue
    return hecho


def informe(horas: float = 48) -> str:
    work = scan(config.WORK_DIR, horas)
    logs = scan(config.LOG_DIR, horas)
    lineas = [
        "== Mantenimiento ClipForge ==",
        f"WORK_DIR: {work['root']}",
        f"  viejos: {work['archivos']} archivo(s), {human(work['bytes'])}, {work['carpetas']} carpeta(s) vacía(s)",
        f"  protegidos: {work['protegidos']}",
        f"LOG_DIR:  {logs['root']}",
        f"  viejos: {logs['archivos']} archivo(s), {human(logs['bytes'])}",
        f"umbral: {horas} h · modo: solo informe (usa --apply para borrar)",
    ]
    for e in work["ejemplos"]:
        lineas.append(f"  · {e}")
    return "\n".join(lineas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Limpieza conservadora de work/ y logs/")
    ap.add_argument("--hours", type=float, default=48, help="antigüedad mínima en horas (por defecto 48)")
    ap.add_argument("--apply", action="store_true", help="borrar de verdad")
    ap.add_argument("--logs", action="store_true", help="rotar logs grandes antes de limpiar")
    args = ap.parse_args(argv)

    print(informe(args.hours), flush=True)
    if args.logs:
        for h in rotate_logs(config.LOG_DIR, getattr(config, "LOG_MAX_MB", 20)):
            print(f"log rotado: {h}", flush=True)
    if args.apply:
        for nombre, root in (("work", config.WORK_DIR), ("logs", config.LOG_DIR)):
            r = cleanup(root, args.hours, apply=True)
            print(f"{nombre}: {r['borrados']} archivo(s), {human(r['liberado'])} liberados", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
