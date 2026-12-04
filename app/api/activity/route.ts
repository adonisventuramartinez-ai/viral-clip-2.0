import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;

type Evento = { id: string; tipo: string; titulo: string; detalle?: string | null; estado?: string | null; cuando: string; href?: string };

// Actividad reciente unificada: trabajos, clips y avisos. Si una tabla falta, se ignora.
export async function GET(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ eventos: [] });

  const limit = Math.min(60, Math.max(5, Number(new URL(req.url).searchParams.get("limit")) || 30));

  const [jobs, clips, notis, sources] = await Promise.all([
    db.from("jobs").select("id,type,status,last_error,created_at").order("created_at", { ascending: false }).limit(limit),
    db.from("clips").select("id,title,viral_score,publish_status,created_at").order("created_at", { ascending: false }).limit(limit),
    db.from("notificaciones").select("id,titulo,cuerpo,tipo,creado_en").order("creado_en", { ascending: false }).limit(limit),
    db.from("sources").select("id,title,status,created_at").order("created_at", { ascending: false }).limit(limit),
  ]);

  const eventos: Evento[] = [];

  for (const j of jobs.data ?? []) {
    eventos.push({
      id: `job-${j.id}`,
      tipo: "trabajo",
      titulo: `${j.type} · ${j.status}`,
      detalle: j.last_error || null,
      estado: j.status,
      cuando: j.created_at,
      href: j.type === "record" ? "/en-vivo" : "/trabajos",
    });
  }
  for (const c of clips.data ?? []) {
    eventos.push({
      id: `clip-${c.id}`,
      tipo: "clip",
      titulo: c.title || "Clip sin título",
      detalle: `Puntaje ${c.viral_score ?? 0}${c.publish_status ? ` · ${c.publish_status}` : ""}`,
      estado: c.publish_status || null,
      cuando: c.created_at,
      href: "/biblioteca",
    });
  }
  for (const n of notis.data ?? []) {
    eventos.push({
      id: `noti-${n.id}`,
      tipo: "aviso",
      titulo: n.titulo || "Aviso",
      detalle: n.cuerpo || null,
      estado: n.tipo || null,
      cuando: n.creado_en,
    });
  }
  for (const s of sources.data ?? []) {
    eventos.push({
      id: `src-${s.id}`,
      tipo: "fuente",
      titulo: s.title || "Video sin título",
      detalle: s.status,
      estado: s.status,
      cuando: s.created_at,
    });
  }

  eventos.sort((a, b) => new Date(b.cuando).getTime() - new Date(a.cuando).getTime());
  return NextResponse.json({ eventos: eventos.slice(0, limit) }, { headers: { "Cache-Control": "no-store" } });
}
