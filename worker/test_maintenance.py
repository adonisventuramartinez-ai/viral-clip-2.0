"""Pruebas de la limpieza conservadora (maintenance.py). No toca work/ real."""

import os
import tempfile
import time
from pathlib import Path

import maintenance


def _viejo(p: Path, horas=72):
    t = time.time() - horas * 3600
    os.utime(p, (t, t))


def main() -> int:
    ok = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # Archivo viejo normal: debe borrarse.
        viejo = root / "viejo.mp4"
        viejo.write_bytes(b"x" * 2048)
        _viejo(viejo)

        # Archivo nuevo: debe quedarse.
        nuevo = root / "nuevo.mp4"
        nuevo.write_bytes(b"y" * 1024)

        # Carpeta protegida (directo en curso): no se toca aunque sea vieja.
        live = root / "live_abc"
        live.mkdir()
        seg = live / "segmento.mp4"
        seg.write_bytes(b"z" * 1024)
        _viejo(seg)
        _viejo(live)

        # Carpeta vacía vieja: se reporta y se borra con apply.
        vacia = root / "vacia"
        vacia.mkdir()
        _viejo(vacia)

        r = maintenance.scan(root, 48)
        assert r["archivos"] == 1, r
        assert r["bytes"] == 2048, r
        assert r["protegidos"] >= 1, r
        ok += 3

        # Sin --apply no borra nada.
        r2 = maintenance.cleanup(root, 48, apply=False)
        assert viejo.exists(), "sin apply no debe borrar"
        ok += 1

        # Con apply borra el viejo y la carpeta vacía, respeta el nuevo y el directo.
        r3 = maintenance.cleanup(root, 48, apply=True)
        assert not viejo.exists(), "debe borrar el archivo viejo"
        assert nuevo.exists(), "no debe borrar el archivo nuevo"
        assert seg.exists(), "no debe tocar grabaciones protegidas"
        assert not vacia.exists(), "debe quitar la carpeta vacía"
        assert r3["borrados"] >= 1
        ok += 5

        # rotate_logs solo actúa por encima del umbral.
        logs = root / "logs"
        logs.mkdir()
        log = logs / "worker.log"
        log.write_bytes(b"a" * 2048)
        assert maintenance.rotate_logs(logs, max_mb=1) == []
        mantenido = maintenance.rotate_logs(logs, max_mb=0)
        assert mantenido and not log.exists() and (logs / "worker.log.1").exists()
        ok += 3

    print(f"maintenance: {ok} comprobaciones OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
