import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";

export const dynamic = "force-dynamic";
export const revalidate = 0;

function esc(v: unknown) {
  const s = v === null || v === undefined ? "" : String(v).replace(/\r?\n/g, " ");
  return /[",;]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

// Descarga la biblioteca en CSV (abre en Excel/Sheets).
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ error: "Supabase no está conectado" }, { status: 503 });

  try {
    const { data, error } = await db
      .from("clips")
      .select("id,title,score,start,end,seconds,size_mb,is_public,publish_status,scheduled_at,published_url,created_at,source_id")
      .order("created_at", { ascending: false })
      .limit(5000);
    if (error) return NextResponse.json({ error: error.message }, { status: 500 });

    const cols = ["id", "title", "score", "start", "end", "seconds", "size_mb", "is_public", "publish_status", "scheduled_at", "published_url", "created_at", "source_id"];
    const filas = (data ?? []) as Record<string, unknown>[];
    const csv = [cols.join(";"), ...filas.map((r) => cols.map((c) => esc(r[c])).join(";"))].join("\r\n");
    const fecha = new Date().toISOString().slice(0, 10);

    return new NextResponse("\uFEFF" + csv, {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="clips-${fecha}.csv"`,
        "Cache-Control": "no-store",
      },
    });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
