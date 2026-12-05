import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { signClipPaths } from "@/lib/storage";
import { motivo, normalizarReglas, ordenarBandeja, validarAccion, type DecisionFabrica } from "@/lib/bandeja";

export const dynamic = "force-dynamic";
export const revalidate = 0;

const falta = (m: string) => (/fabrica/i.test(m) ? "Falta correr 0028_fabrica.sql en Supabase" : m);
const EN_BANDEJA = ["review", "pending"];

type Row = {
  id: string; title: string; start_sec: number; end_sec: number; viral_score: number | null; storage_path: string | null; thumb_path: string | null;
  viral: { score?: number; risks?: unknown[]; thumb_text?: string } | null; hashtags: string[] | null; fabrica?: DecisionFabrica; created_at: string;
};

// Bandeja de aprobación rápida: los clips que esperan tu decisión, con el motivo, y el modo fábrica (reglas que aprueban solas).
// Protegida por el middleware (sesión de la app). Aprobar aquí solo cambia viral_status: programar y publicar sigue siendo del piloto automático o de la cola.
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, clips: [], fabrica: { enabled: false, reglas: normalizarReglas({}) }, migrado: true });

  let migrado = true;
  let rows: Row[] = [];
  const since = new Date(Date.now() - 14 * 86_400_000).toISOString();
  const base = "id,title,start_sec,end_sec,viral_score,storage_path,thumb_path,viral,hashtags,created_at";
  for (const cols of [base + ",fabrica", base]) {
    const r = await db.from("clips").select(cols).in("viral_status", EN_BANDEJA).gte("created_at", since).not("storage_path", "is", null).order("created_at", { ascending: false }).limit(60);
    if (!r.error) { rows = (r.data ?? []) as unknown as Row[]; migrado = cols.includes("fabrica"); break; }
    if (cols === base) return NextResponse.json({ error: r.error.message }, { status: 500 });
  }

  let fabrica = { enabled: false, reglas: normalizarReglas({}) };
  if (migrado) {
    const { data, error } = await db.from("fabrica").select("enabled,reglas").eq("id", 1).maybeSingle();
    if (error) migrado = false;
    else if (data) fabrica = { enabled: !!data.enabled, reglas: normalizarReglas(data.reglas) };
  }

  const paths = rows.flatMap((r) => [r.storage_path, r.thumb_path]).filter((p): p is string => !!p);
  const url = new Map<string, string>();
  if (paths.length) {
    const s = await signClipPaths(paths, 3600, false, db);
    s.forEach((x) => x.signedUrl && url.set(x.path, x.signedUrl));
  }

  const clips = ordenarBandeja(rows.map((r) => {
    const raw = r.viral?.score ?? r.viral_score;
    const score = raw == null || !Number.isFinite(Number(raw)) ? null : Number(raw);
    const riesgos = Array.isArray(r.viral?.risks) ? r.viral!.risks!.length : 0;
    return {
      id: r.id, title: r.title, score, riesgos,
      seconds: Math.round(Number(r.end_sec) - Number(r.start_sec)),
      gancho: r.viral?.thumb_text ?? "", hashtags: r.hashtags ?? [],
      motivo: motivo(r.fabrica, score, riesgos),
      redes: r.fabrica?.networks_ok ?? null,
      videoUrl: r.storage_path ? url.get(r.storage_path) : undefined,
      thumbUrl: r.thumb_path ? url.get(r.thumb_path) : undefined,
      createdAt: r.created_at,
    };
  }));
  return NextResponse.json({ clips, fabrica, migrado });
}

/** Cuerpo: { decision: "aprobar"|"rechazar", ids: [...] } o { fabrica: { enabled?: boolean, reglas?: {...} } }. */
export async function POST(req: Request) {
  const a = validarAccion(await req.json().catch(() => null));
  if (!a.ok) return NextResponse.json({ error: a.error }, { status: 400 });
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });

  if (a.tipo === "decidir") {
    // Solo cambia lo que sigue en la bandeja: si otra pestaña (o el modo fábrica) ya lo decidió, no se pisa.
    const { data, error } = await db.from("clips").update({ viral_status: a.decision }).in("id", a.ids).in("viral_status", EN_BANDEJA).select("id");
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    const hechos = (data ?? []).length;
    return NextResponse.json({ ok: true, hechos, omitidos: a.ids.length - hechos });
  }

  const upd: Record<string, unknown> = { id: 1, actualizado_en: new Date().toISOString() };
  if (a.enabled !== undefined) upd.enabled = a.enabled;
  if (a.reglas) upd.reglas = a.reglas;
  const { error } = await db.from("fabrica").upsert(upd);
  if (error) return NextResponse.json({ error: falta(error.message) }, { status: 500 });
  return NextResponse.json({ ok: true });
}
