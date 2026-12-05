import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, resumen: null });
  const { data, error } = await db.rpc("consumo_resumen");
  if (!error && data) return NextResponse.json({ resumen: data });

  // Respaldo si aún no corriste 0029: mismas cifras, varias consultas.
  try {
    const [clips, sources, posts, jobs] = await Promise.all([
      db.from("clips").select("size_bytes").limit(10000),
      db.from("sources").select("id", { count: "exact", head: true }),
      db.from("posts").select("id", { count: "exact", head: true }),
      db.from("jobs").select("status", { count: "exact" }).gte("created_at", new Date(Date.now() - 30 * 86_400_000).toISOString()),
    ]);
    const rows = clips.data ?? [];
    const resumen = {
      clips: rows.length,
      bytes: rows.reduce((a, r) => a + Number(r.size_bytes ?? 0), 0),
      sources: sources.count ?? 0,
      posts: posts.count ?? 0,
      jobs30: jobs.count ?? 0,
      jobs_error30: (jobs.data ?? []).filter((j) => j.status === "error").length,
      views: 0,
      likes: 0,
      comments: 0,
      shares: 0,
    };
    return NextResponse.json({ resumen, migrado: false });
  } catch (e: any) {
    return NextResponse.json({ error: e?.message ?? "No se pudo leer el consumo" }, { status: 500 });
  }
}
