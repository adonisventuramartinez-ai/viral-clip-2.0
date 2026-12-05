import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { chooseHook, eligible } from "@/lib/recycle";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

const DAYS = Math.max(3, Number(process.env.RECYCLE_DAYS) || 7);
const MIN_VIEWS = Math.max(50, Number(process.env.RECYCLE_MIN_VIEWS) || 200);

/** Clips viejos que funcionaron y pueden volver con otro gancho. */
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, items: [], days: DAYS, minViews: MIN_VIEWS });
  const cutoff = new Date(Date.now() - DAYS * 86_400_000).toISOString();
  const { data, error } = await db
    .from("clips")
    .select("id,title,viral_score,viral,created_at")
    .lt("created_at", cutoff)
    .order("created_at", { ascending: false })
    .limit(400);
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });

  const rows = (data ?? []) as any[];
  const ids = rows.map((r) => r.id);
  const stats = new Map<string, any>();
  if (ids.length) {
    const { data: ps } = await db.from("post_stats").select("clip_id,views,likes,comments,shares").in("clip_id", ids).limit(4000);
    for (const s of ps ?? []) {
      const agg = stats.get(s.clip_id) ?? { views: 0, likes: 0, comments: 0, shares: 0 };
      for (const k of ["views", "likes", "comments", "shares"]) agg[k] += Number((s as any)[k] ?? 0);
      stats.set(s.clip_id, agg);
    }
  }
  const items = eligible(rows.map((r) => ({ ...r, stats: stats.get(r.id) })), new Date(), DAYS, MIN_VIEWS);
  return NextResponse.json({ items, days: DAYS, minViews: MIN_VIEWS });
}

/** Pide el re-render con otro gancho (clip nuevo, el original no se toca). */
export async function POST(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });
  const b = await req.json().catch(() => ({}));
  const clipId = typeof b.clip_id === "string" ? b.clip_id : "";
  if (!/^[0-9a-f-]{36}$/i.test(clipId)) return NextResponse.json({ error: "Clip inválido" }, { status: 400 });

  const { data: clip, error } = await db
    .from("clips")
    .select("id,source_id,title,start_sec,end_sec,viral")
    .eq("id", clipId)
    .maybeSingle();
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });
  if (!clip) return NextResponse.json({ error: "Ese clip ya no existe" }, { status: 404 });

  const manual = typeof b.hook === "string" ? b.hook.replace(/\s+/g, " ").trim().slice(0, 90) : "";
  const hook = manual.length >= 8 ? manual : chooseHook(clip as any);
  if (hook.trim().length < 8) return NextResponse.json({ error: "Ese clip no tiene un gancho alternativo" }, { status: 400 });

  const payload = { clip_id: clip.id, start: Number(clip.start_sec), end: Number(clip.end_sec), hook, variant: true };
  const job = await db.from("jobs").insert({ source_id: clip.source_id, type: "clip", payload, priority: 0 });
  if (job.error) return NextResponse.json({ error: job.error.message }, { status: 500 });

  const queue = await db.from("recycle_queue").upsert(
    { clip_id: clip.id, hook, estado: "programado", motivo: "Reciclado a mano desde la web" },
    { onConflict: "clip_id,estado" },
  );
  return NextResponse.json({ ok: true, hook, migrado: !queue.error });
}
