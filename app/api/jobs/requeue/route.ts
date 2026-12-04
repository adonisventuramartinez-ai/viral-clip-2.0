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
  const minutos = numero(b?.minutes, 5, 24 * 60, 180);
  const cutoff = new Date(Date.now() - minutos * 60_000).toISOString();

  try {
    // Reintento manual: { ids: [...] } o { errors: true } devuelve a la cola los que quedaron en error.
    // Se resetea el contador de intentos para que el worker los tome otra vez.
    // Nunca se tocan los `record`: repetir un directo grabaría dos veces.
    const ids = Array.isArray(b?.ids) ? b.ids.map(String).filter(Boolean).slice(0, 200) : [];
    const todos = b?.errors === true;
    if (ids.length || todos) {
      let q = db
        .from("jobs")
        .update({ status: "queued", locked_at: null, attempts: 0, last_error: null, run_after: null })
        .eq("status", "error")
        .neq("type", "record");
      if (ids.length) q = q.in("id", ids);
      const { data, error } = await q.select("id,type");
      if (error) throw error;
      return NextResponse.json({ ok: true, reencolados: data?.length ?? 0, jobs: data ?? [] });
    }

    const { data, error } = await db
      .from("jobs")
      .update({ status: "queued", locked_at: null, last_error: "Reencolado desde el panel (estaba colgado)" })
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
