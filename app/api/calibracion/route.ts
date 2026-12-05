import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { validarAccion, type Experimento } from "@/lib/calibracion";

export const dynamic = "force-dynamic";
export const revalidate = 0;

const falta = (m: string) => (/calibracion|hook_experimentos/i.test(m) ? "Falta correr 0027_calibracion_ab.sql en Supabase" : m);

// Calibración del score con resultados reales + experimentos A/B de ganchos. Protegida por el middleware (sesión de la app).
export async function GET() {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, informe: null, aplicar: false, hayModelo: false, experimentos: [] });

  const { data: cal, error } = await db.from("calibracion").select("informe,modelo,aplicar,actualizado_en").eq("id", 1).maybeSingle();
  if (error) return NextResponse.json({ error: falta(error.message) }, { status: 500 });

  const { data: exps } = await db.from("hook_experimentos").select("*").order("creado_en", { ascending: false }).limit(30);
  const lista = (exps ?? []) as Experimento[];
  const ids = Array.from(new Set(lista.map((e) => e.clip_a)));
  const titulos: Record<string, string> = {};
  if (ids.length) {
    const { data: cl } = await db.from("clips").select("id,title").in("id", ids);
    for (const c of cl ?? []) titulos[c.id as string] = String(c.title ?? "");
  }
  return NextResponse.json({
    informe: cal?.informe ?? null,
    hayModelo: Boolean(cal?.modelo),
    aplicar: Boolean(cal?.aplicar),
    actualizadoEn: cal?.actualizado_en ?? null,
    experimentos: lista.map((e) => ({ ...e, titulo: titulos[e.clip_a] ?? "" })),
  });
}

/** Cuerpo: { aplicar: true|false } enciende/apaga el uso del modelo, o { experimento: "<id del clip>" } pide un A/B de ganchos. */
export async function POST(req: Request) {
  const a = validarAccion(await req.json().catch(() => null));
  if (!a.ok) return NextResponse.json({ error: a.error }, { status: 400 });
  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true });

  if ("aplicar" in a) {
    if (a.aplicar) {
      const { data } = await db.from("calibracion").select("modelo").eq("id", 1).maybeSingle();
      if (!data?.modelo) return NextResponse.json({ error: "Todavía no hay un modelo aceptado: no hay nada que aplicar." }, { status: 409 });
    }
    const { error } = await db.from("calibracion").update({ aplicar: a.aplicar }).eq("id", 1);
    if (error) return NextResponse.json({ error: falta(error.message) }, { status: 500 });
    return NextResponse.json({ ok: true, aplicar: a.aplicar });
  }

  const { data: clip } = await db.from("clips").select("id,captions").eq("id", a.experimento).maybeSingle();
  if (!clip) return NextResponse.json({ error: "Ese clip no existe" }, { status: 404 });
  if (!Array.isArray(clip.captions) || !clip.captions.length) return NextResponse.json({ error: "Ese clip no tiene transcripción guardada" }, { status: 422 });
  const { data, error } = await db.from("hook_experimentos").insert({ clip_a: a.experimento }).select("id").single();
  if (error) {
    if (/duplicate|unique/i.test(error.message)) return NextResponse.json({ error: "Ese clip ya tiene un experimento en curso" }, { status: 409 });
    return NextResponse.json({ error: falta(error.message) }, { status: 500 });
  }
  return NextResponse.json({ ok: true, id: data.id });
}
