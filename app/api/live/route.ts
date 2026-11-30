import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { loadClips, workerOnline } from "@/lib/clips";
import { ACTIVE } from "@/lib/format";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

// Estado del último directo: fuente, progreso, clips y momentos descartados.
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, source: null, clips: [], rejected: [], worker: false });

  try {
    const worker = await workerOnline(db);
    const { data: source, error } = await db
      .from("sources")
      .select("id,title,url,status,error,progress,layout,custom_crop,created_at")
      .eq("kind", "live")
      .order("created_at", { ascending: false })
      .limit(1)
      .maybeSingle();
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    if (!source) return NextResponse.json({ source: null, clips: [], rejected: [], worker });

    const [clips, rej] = await Promise.all([
      loadClips(db, source.id),
      db.from("rejected_moments").select("title,score,reason").eq("source_id", source.id).order("created_at", { ascending: false }).limit(20),
    ]);
    return NextResponse.json({ source, clips, rejected: rej.data ?? [], worker });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}

const clampPct = (v: number, lo: number, hi: number) => Math.round(Math.min(hi, Math.max(lo, v)) * 100) / 100;

/**
 * Mueve el recuadro 9:16 del directo sin cortar la grabación.
 * El worker lee el encuadre otra vez antes de cada clip nuevo, así que aplica al momento.
 */
export async function PATCH(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true, message: "Modo demo: conecta Supabase para guardar el encuadre." });

  const body = await req.json().catch(() => ({}));
  const source_id = typeof body.source_id === "string" ? body.source_id : "";
  if (!source_id) return NextResponse.json({ error: "Falta el directo." }, { status: 400 });

  const raw = body.custom_crop;
  let box: { x: number; y: number; w: number; h: number } | null = null;
  if (raw !== null && raw !== undefined) {
    if (typeof raw !== "object") return NextResponse.json({ error: "El recuadro no es válido." }, { status: 400 });
    const nums = ["x", "y", "w", "h"].map((k) => Number((raw as Record<string, unknown>)[k]));
    if (nums.some((n) => !Number.isFinite(n))) return NextResponse.json({ error: "El recuadro no es válido." }, { status: 400 });
    const w = clampPct(nums[2], 5, 100);
    const h = clampPct(nums[3], 5, 100);
    const x = clampPct(nums[0], 0, 100 - w);
    const y = clampPct(nums[1], 0, 100 - h);
    box = { x, y, w, h };
  }

  try {
    const { data, error } = await db
      .from("sources")
      .update({ custom_crop: box })
      .eq("id", source_id)
      .eq("kind", "live")
      .in("status", ACTIVE)
      .select("id")
      .maybeSingle();
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    if (!data) return NextResponse.json({ error: "Ese directo ya no está activo." }, { status: 409 });
    return NextResponse.json({ ok: true, custom_crop: box });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
