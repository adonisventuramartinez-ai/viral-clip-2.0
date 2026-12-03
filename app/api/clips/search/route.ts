import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";

// Buscador rápido de clips por título/descripción. Devuelve solo lo mínimo para la lista.
export async function GET(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ clips: [] });

  const url = new URL(req.url);
  const q = (url.searchParams.get("q") || "").trim().slice(0, 80);
  const limit = Math.min(50, Math.max(1, Number(url.searchParams.get("limit")) || 15));
  if (q.length < 2) return NextResponse.json({ clips: [] });

  try {
    const safe = q.replace(/[%,()]/g, " ").trim();
    const { data, error } = await db
      .from("clips")
      .select("id,title,viral_score,start_sec,end_sec,created_at,publish_status,is_public")
      .or(`title.ilike.%${safe}%,description.ilike.%${safe}%`)
      .order("created_at", { ascending: false })
      .limit(limit);
    if (error) throw error;
    return NextResponse.json({ clips: data ?? [] });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message, clips: [] }, { status: 500 });
  }
}
