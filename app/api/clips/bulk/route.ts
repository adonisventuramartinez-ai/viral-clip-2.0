import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { removeClipFiles } from "@/lib/storage";

export const dynamic = "force-dynamic";

type Accion = "publish" | "unpublish" | "schedule" | "unschedule" | "delete";

// Acciones en lote sobre la biblioteca. Máximo 200 clips por llamada.
export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ error: "Supabase no está conectado" }, { status: 503 });

  const b = await req.json().catch(() => ({}));
  const action = String(b?.action ?? "") as Accion;
  const ids: string[] = Array.isArray(b?.ids) ? b.ids.map(String).filter(Boolean).slice(0, 200) : [];

  if (!["publish", "unpublish", "schedule", "unschedule", "delete"].includes(action)) {
    return NextResponse.json({ error: "Acción no válida" }, { status: 400 });
  }
  if (ids.length === 0) return NextResponse.json({ error: "Elige al menos un clip" }, { status: 400 });

  try {
    if (action === "delete") {
      const { data: rows, error } = await db.from("clips").select("id,storage_path").in("id", ids);
      if (error) throw error;
      const paths = (rows ?? []).map((r) => r.storage_path).filter((p): p is string => !!p);
      if (paths.length) {
        const { error: rmErr } = await removeClipFiles(paths, db);
        if (rmErr) console.error("No se pudieron borrar algunos archivos:", rmErr);
      }
      const { error: delErr } = await db.from("clips").delete().in("id", ids);
      if (delErr) throw delErr;
      return NextResponse.json({ ok: true, cambiados: rows?.length ?? 0 });
    }

    const upd: Record<string, unknown> = {};
    if (action === "publish") upd.is_public = true;
    if (action === "unpublish") upd.is_public = false;
    if (action === "unschedule") { upd.scheduled_at = null; upd.publish_status = null; upd.publish_error = null; }
    if (action === "schedule") {
      const t = Date.parse(String(b?.at ?? ""));
      const now = Date.now();
      if (!Number.isFinite(t) || t < now + 60_000 || t > now + 60 * 86_400_000) {
        return NextResponse.json({ error: "Elige una fecha entre dentro de 1 minuto y 60 días" }, { status: 400 });
      }
      upd.scheduled_at = new Date(t).toISOString();
      upd.publish_status = "scheduled";
      upd.publish_error = null;
    }

    // No re-programar algo ya publicado.
    let q = db.from("clips").update(upd).in("id", ids);
    if (action === "schedule") q = q.neq("publish_status", "published");
    const { data, error } = await q.select("id");
    if (error) throw error;
    return NextResponse.json({ ok: true, cambiados: data?.length ?? 0 });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
