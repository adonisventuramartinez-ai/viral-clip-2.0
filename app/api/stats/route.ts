import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;

type Fila = Record<string, unknown>;

async function contar(db: ReturnType<typeof serverClient>, tabla: string, filtro?: (q: any) => any) {
  if (!db) return 0;
  try {
    let q = db.from(tabla).select("id", { count: "exact", head: true });
    if (filtro) q = filtro(q);
    const { count } = await q;
    return count ?? 0;
  } catch {
    return 0;
  }
}

// Contadores para el Centro de mando. Si una tabla no existe, devuelve 0 en vez de romper.
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, contadores: {}, recientes: [] });

  try {
    const [
      clips, clipsPublicos, clipsProgramados,
      sources, jobsQueued, jobsRunning, jobsError,
      posts, notis, cuentas,
    ] = await Promise.all([
      contar(db, "clips"),
      contar(db, "clips", (q) => q.eq("is_public", true)),
      contar(db, "clips", (q) => q.eq("publish_status", "scheduled")),
      contar(db, "sources"),
      contar(db, "jobs", (q) => q.eq("status", "queued")),
      contar(db, "jobs", (q) => q.eq("status", "running")),
      contar(db, "jobs", (q) => q.eq("status", "error")),
      contar(db, "posts"),
      contar(db, "notificaciones", (q) => q.eq("leida", false)),
      contar(db, "accounts"),
    ]);

    const { data: ultimos } = await db
      .from("clips")
      .select("id,title,score,created_at,is_public,publish_status")
      .order("created_at", { ascending: false })
      .limit(8);

    const { data: ws } = await db.from("worker_status").select("seen_at,info").eq("id", 1).maybeSingle();

    const desde = new Date(Date.now() - 7 * 86400_000).toISOString();
    const { count: clipsSemana } = await db
      .from("clips").select("id", { count: "exact", head: true }).gte("created_at", desde);

    return NextResponse.json(
      {
        demo: false,
        contadores: {
          clips, clipsPublicos, clipsProgramados, clipsSemana,
          sources, jobsQueued, jobsRunning, jobsError,
          posts, notis, cuentas,
        },
        worker: ws ? { visto: ws.seen_at, info: ws.info } : null,
        recientes: (ultimos as Fila[]) ?? [],
      },
      { headers: { "Cache-Control": "no-store" } }
    );
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
