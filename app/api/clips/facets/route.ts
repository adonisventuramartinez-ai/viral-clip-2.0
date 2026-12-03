import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";

// Conteos por estado y duración para los filtros de la biblioteca.
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ total: 0, estados: {}, duraciones: {} });

  try {
    const { data, error } = await db
      .from("clips")
      .select("start_sec,end_sec,publish_status,is_public")
      .order("created_at", { ascending: false })
      .limit(5000);
    if (error) throw error;

    const estados: Record<string, number> = {};
    const duraciones: Record<string, number> = {};
    let total = 0;

    for (const r of data ?? []) {
      total++;
      const st = r.publish_status === "published" ? "publicado"
        : r.publish_status === "scheduled" ? "programado" : "sin_publicar";
      estados[st] = (estados[st] ?? 0) + 1;

      const s = Number(r.end_sec ?? 0) - Number(r.start_sec ?? 0);
      const len = s < 30 ? "short" : s <= 90 ? "medium" : "long";
      duraciones[len] = (duraciones[len] ?? 0) + 1;
    }

    return NextResponse.json({ total, estados, duraciones }, { headers: { "Cache-Control": "no-store" } });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
