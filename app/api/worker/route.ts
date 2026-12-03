import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;

// Latido del worker en formato mínimo (lo usa el chip de la barra superior cada 45 s).
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ visto: null, haceSeg: null, online: false, info: null });

  try {
    const { data } = await db.from("worker_status").select("seen_at,info").eq("id", 1).maybeSingle();
    if (!data?.seen_at) return NextResponse.json({ visto: null, haceSeg: null, online: false, info: null });
    const haceSeg = Math.max(0, Math.round((Date.now() - new Date(data.seen_at as string).getTime()) / 1000));
    return NextResponse.json(
      { visto: data.seen_at, haceSeg, online: haceSeg < 120, info: data.info ?? null },
      { headers: { "Cache-Control": "no-store" } }
    );
  } catch {
    return NextResponse.json({ visto: null, haceSeg: null, online: false, info: null });
  }
}
