import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { clipsStorageStatus } from "@/lib/storage";

export const dynamic = "force-dynamic";
export const revalidate = 0;

function mb(bytes: number) {
  return Math.round((bytes / (1024 * 1024)) * 10) / 10;
}

export async function GET() {
  const db = serverClient();
  const storage = clipsStorageStatus();
  const now = Date.now();
  const since24h = new Date(now - 24 * 60 * 60 * 1000).toISOString();
  const since7d = new Date(now - 7 * 24 * 60 * 60 * 1000).toISOString();

  let clipsCount = 0;
  let clipsBytes = 0;
  let jobs24h = 0;
  let jobs7d = 0;
  let jobsError7d = 0;
  let sources = 0;

  if (db) {
    const clips = await db.from("clips").select("size_bytes");
    const rows = (clips.data || []) as { size_bytes: number | null }[];
    clipsCount = rows.length;
    clipsBytes = rows.reduce((a, r) => a + (Number(r.size_bytes) || 0), 0);

    const j24 = await db.from("jobs").select("id", { count: "exact", head: true }).gte("created_at", since24h);
    jobs24h = j24.count || 0;

    const j7 = await db.from("jobs").select("id,status", { count: "exact" }).gte("created_at", since7d);
    const j7rows = (j7.data || []) as { status?: string }[];
    jobs7d = j7.count || j7rows.length;
    jobsError7d = j7rows.filter((j) => j.status === "error").length;

    const src = await db.from("sources").select("id", { count: "exact", head: true });
    sources = src.count || 0;
  }

  const r2Active = storage.driver === "r2";
  return NextResponse.json({
    ok: true,
    storage: {
      driver: storage.driver,
      r2Active,
      bucket: storage.bucket,
      region: storage.region,
      endpointSet: storage.endpointSet,
      note: r2Active
        ? "R2 activo: los clips salen por R2 (egress de clips en $0)."
        : "Supabase activo: los clips salen por Supabase Storage (puede consumir egress).",
    },
    uso: {
      clips: clipsCount,
      clipsMB: mb(clipsBytes),
      clipsGB: Math.round((clipsBytes / (1024 * 1024 * 1024)) * 100) / 100,
      sources,
      jobs24h,
      jobs7d,
      jobsError7d,
    },
    costos: {
      groq: "Configurable en worker (GROQ_API_KEY / groq_keys.txt). Costo: gratis según plan/cuota.",
      agnes: "Configurable en worker (AGNES_KEYS / agnes_keys.txt). Costo: según plan.",
      r2: r2Active ? "Activo. Egress de clips $0 (Cloudflare R2)." : "No activo.",
      supabase: r2Active ? "DB/auth/uploads; clips en R2." : "DB/auth/uploads + clips (revisar egress).",
    },
    revisado: new Date().toISOString(),
  }, { headers: { "Cache-Control": "no-store" } });
}
