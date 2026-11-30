import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

/** Detalle de un análisis: fuente + transcripción completa con tiempos. */
export async function GET(_req: Request, { params }: { params: { id: string } }) {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, source: null, segments: [] });

  try {
    const { data: source, error } = await db
      .from("sources")
      .select("id,title,url,status,error,progress,options,created_at")
      .eq("id", params.id)
      .maybeSingle();
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });
    if (!source) return NextResponse.json({ error: "Ese análisis no existe." }, { status: 404 });

    const { data: segments } = await db
      .from("transcript_segments")
      .select("start_sec,end_sec,text")
      .eq("source_id", params.id)
      .order("start_sec", { ascending: true })
      .limit(5000);

    return NextResponse.json({
      source: { ...source, analysis: (source as any).progress?.analysis ?? null },
      segments: segments ?? [],
    });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
