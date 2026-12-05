import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

const clean = (v: unknown, max = 300) => (typeof v === "string" ? v.trim().slice(0, max) : "");

export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, items: [], clips: [] });
  const [list, clips] = await Promise.all([
    db.from("copyright_watchlist").select("id,patron,tipo,nota,creado_en").order("creado_en", { ascending: false }).limit(300),
    db.from("clips").select("id,title,copyright,created_at").not("copyright", "is", null).order("created_at", { ascending: false }).limit(100),
  ]);
  if (list.error) return NextResponse.json({ error: list.error.message, migrado: false }, { status: 500 });
  const marcados = ((clips.data ?? []) as any[]).filter((c) => c.copyright?.riesgo);
  return NextResponse.json({ items: list.data ?? [], clips: marcados });
}

export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });
  const b = await req.json().catch(() => ({}));
  const patron = clean(b.patron, 200);
  if (patron.length < 3) return NextResponse.json({ error: "El patrón necesita al menos 3 caracteres" }, { status: 400 });
  const tipo = b.tipo === "url" ? "url" : "texto";
  const { error } = await db.from("copyright_watchlist").insert({ patron, tipo, nota: clean(b.nota, 300) || null });
  if (error) return NextResponse.json({ error: error.message.includes("duplicate") ? "Ese patrón ya está en la lista" : error.message }, { status: 500 });
  return NextResponse.json({ ok: true });
}

export async function DELETE(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });
  const id = new URL(req.url).searchParams.get("id") ?? "";
  if (!/^\d+$/.test(id)) return NextResponse.json({ error: "Id inválido" }, { status: 400 });
  const { error } = await db.from("copyright_watchlist").delete().eq("id", Number(id));
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  return NextResponse.json({ ok: true });
}
