import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";

// Borra trabajos en error (solo esos). Sirve para limpiar la cola sin tocar los que están corriendo.
export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ error: "Supabase no está conectado" }, { status: 503 });

  const b = await req.json().catch(() => ({}));
  try {
    if (Array.isArray(b?.ids) && b.ids.length > 0) {
      const ids = b.ids.map(String).slice(0, 200);
      const { data, error } = await db.from("jobs").delete().in("id", ids).eq("status", "error").select("id");
      if (error) throw error;
      return NextResponse.json({ ok: true, borrados: data?.length ?? 0 });
    }

    const { data, error } = await db.from("jobs").delete().eq("status", "error").select("id");
    if (error) throw error;
    return NextResponse.json({ ok: true, borrados: data?.length ?? 0 });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
