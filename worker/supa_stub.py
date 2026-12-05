"""Cliente Supabase falso para las pruebas: sin red, sin llaves y sin depender de la versión instalada.

Uso (antes de `import db`):
    import supa_stub
    supa_stub.install(lambda *a, **k: MiFake())
"""
import sys
import types


def install(create_client=None):
    create_client = create_client or (lambda *a, **k: object())
    root = types.ModuleType("supabase")
    root.__path__ = []  # se comporta como paquete para permitir supabase.lib.*
    root.create_client = create_client
    lib = types.ModuleType("supabase.lib")
    lib.__path__ = []
    opts = types.ModuleType("supabase.lib.client_options")

    class SyncClientOptions:
        def __init__(self, *a, **k):
            self.kwargs = k

    opts.SyncClientOptions = SyncClientOptions
    root.lib = lib
    lib.client_options = opts
    sys.modules["supabase"] = root
    sys.modules["supabase.lib"] = lib
    sys.modules["supabase.lib.client_options"] = opts
    return root
