import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

const clean = (v: unknown, max = 200) => (typeof v === "string" ? v.trim().slice(0, max) : "");
const ESTADOS = ["activa", "pausada", "terminada"];

export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, items: [], clips: [] });
  const { data, error } = await db.from("campaigns").select("*").order("created_at", { ascending: false }).limit(200);
  if (error) return NextResponse.json({ error: error.message, migrado: false }, { status: 500 });

  const ids = (data ?? []).map((c) => c.id);
  let counts: Record<string, number> = {};
  if (ids.length) {
    const { data: rows } = await db.from("clips").select("campaign_id").in("campaign_id", ids).limit(5000);
    for (const r of rows ?? []) counts[r.campaign_id as string] = (counts[r.campaign_id as string] ?? 0) + 1;
  }
  return NextResponse.json({ items: (data ?? []).map((c) => ({ ...c, clips: counts[c.id] ?? 0 })) });
}

export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });
  const b = await req.json().catch(() => ({}));
  const action = clean(b.action, 20) || "crear";

  if (action === "crear") {
    const nombre = clean(b.nombre, 120);
    if (nombre.length < 2) return NextResponse.json({ error: "Ponle un nombre a la campaña" }, { status: 400 });
    const row = {
      nombre,
      serie: clean(b.serie, 120) || null,
      plataforma: clean(b.plataforma, 40) || null,
      objetivo: clean(b.objetivo, 200) || null,
      notas: clean(b.notas, 800) || null,
      estado: "activa",
    };
    const { data, error } = await db.from("campaigns").insert(row).select("id").maybeSingle();
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    return NextResponse.json({ ok: true, id: data?.id });
  }

  if (action === "estado") {
    if (!/^[0-9a-f-]{36}$/i.test(clean(b.id, 40)) || !ESTADOS.includes(clean(b.estado, 20))) {
      return NextResponse.json({ error: "Datos incompletos" }, { status: 400 });
    }
    const { error } = await db.from("campaigns").update({ estado: clean(b.estado, 20) }).eq("id", b.id);
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    return NextResponse.json({ ok: true });
  }

  if (action === "asignar") {
    if (!/^[0-9a-f-]{36}$/i.test(clean(b.clip_id, 40))) return NextResponse.json({ error: "Clip inválido" }, { status: 400 });
    const campaignId = clean(b.campaign_id, 40) || null;
    if (campaignId && !/^[0-9a-f-]{36}$/i.test(campaignId)) return NextResponse.json({ error: "Campaña inválida" }, { status: 400 });
    const part = Number.isFinite(Number(b.campaign_part)) ? Math.max(0, Math.min(9999, Number(b.campaign_part))) : null;
    const { error } = await db.from("clips").update({ campaign_id: campaignId, campaign_part: part }).eq("id", b.clip_id);
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    return NextResponse.json({ ok: true });
  }

  return NextResponse.json({ error: "Acción desconocida" }, { status: 400 });
}
