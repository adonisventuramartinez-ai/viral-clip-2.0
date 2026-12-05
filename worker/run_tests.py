"""Ejecuta todos los test_*.py del worker, uno por proceso, y resume.

Uso: python run_tests.py            (todos)
     python run_tests.py buscador   (solo los que contengan ese texto)
"""
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).parent
filtro = sys.argv[1] if len(sys.argv) > 1 else ""
fallos = []
tests = sorted(p for p in here.glob("test_*.py") if filtro in p.name)
for p in tests:
    t0 = time.time()
    r = subprocess.run([sys.executable, p.name], cwd=here, capture_output=True, text=True, timeout=300)
    ok = r.returncode == 0
    print(f"{'OK  ' if ok else 'FAIL'} {p.name} ({time.time() - t0:.1f}s)", flush=True)
    if not ok:
        fallos.append(p.name)
        print((r.stdout + r.stderr)[-1500:])
print(f"\n{len(tests) - len(fallos)}/{len(tests)} archivos de prueba OK")
sys.exit(1 if fallos else 0)
