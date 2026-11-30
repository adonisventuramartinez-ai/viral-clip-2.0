import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

/**
 * Lista los videos que se mandaron a "Solo analizar".
 * El reporte vive en sources.progress.analysis (no hace falta migración nueva).
 */
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, items: [] });

  try {
    const { data, error } = await db
      .from("sources")
      .select("id,title,url,status,error,progress,options,created_at")
      .order("created_at", { ascending: false })
      .limit(60);
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });

    const items = (data ?? [])
      .filter((s: any) => s?.options?.analyze === true || s?.progress?.analysis)
      .slice(0, 30)
      .map((s: any) => ({
        id: s.id,
        title: s.title,
        url: s.url,
        status: s.status,
        error: s.error,
        created_at: s.created_at,
        analysis: s.progress?.analysis ?? null,
      }));

    return NextResponse.json({ items });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
