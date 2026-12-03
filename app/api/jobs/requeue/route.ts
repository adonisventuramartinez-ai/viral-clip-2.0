import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { numero } from "@/lib/validate";

export const dynamic = "force-dynamic";

// Devuelve a la cola los trabajos que quedaron "running" colgados (worker reiniciado, etc.).
// Nunca toca los `record`: reencolarlos duplicaría la grabación de un directo.
export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ error: "Supabase no está conectado" }, { status: 503 });

  const b = await req.json().catch(() => ({}));
  const minutos = numero(b?.minutes, 5, 24 * 60, 30);
  const cutoff = new Date(Date.now() - minutos * 60_000).toISOString();

  try {
    const { data, error } = await db
      .from("jobs")
      .update({ status: "queued", locked_at: null, error: "Reencolado desde el panel (estaba colgado)" })
      .eq("status", "running")
      .neq("type", "record")
      .lt("locked_at", cutoff)
      .select("id,type");
    if (error) throw error;
    return NextResponse.json({ ok: true, minutos, reencolados: data?.length ?? 0, jobs: data ?? [] });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
