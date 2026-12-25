import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { checkR2Connection, clipsStorageStatus } from "@/lib/storage";

export const dynamic = "force-dynamic";
export const revalidate = 0;

type Check = { nombre: string; ok: boolean; nivel: "ok" | "warn" | "error"; detalle?: string };

// Revisión de configuración y conexiones. Nunca devuelve valores, solo si existen.
export async function GET() {
  const checks: Check[] = [];

  const env = (name: string, requerido = true) => {
    const ok = Boolean((process.env[name] || "").trim());
    checks.push({ nombre: name, ok, nivel: ok ? "ok" : requerido ? "error" : "warn", detalle: ok ? "definida" : "falta" });
  };

  env("APP_PASSWORD");
  env("SESSION_SECRET");
  env("NEXT_PUBLIC_SUPABASE_URL");
  env("NEXT_PUBLIC_SUPABASE_ANON_KEY");
  env("SUPABASE_SECRET_KEY");
  env("CRON_SECRET");
  env("ENCRYPTION_KEY", false);
  env("ADMIN_PASSWORD", false);

  // La llave pública debe ser publishable (sb_publishable_…) o un JWT anon del mismo proyecto.
  const anon = (process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "").trim();
  const tipoAnon = !anon ? "sin llave" : anon.startsWith("sb_publishable_") ? "publishable"
    : anon.startsWith("eyJ") ? "JWT anon" : "formato desconocido";
  checks.push({
    nombre: "Tipo de llave pública",
    ok: !anon || anon.startsWith("sb_publishable_") || anon.startsWith("eyJ"),
    nivel: !anon ? "warn" : anon.startsWith("sb_publishable_") || anon.startsWith("eyJ") ? "ok" : "warn",
    detalle: tipoAnon,
  });

  const storage = clipsStorageStatus();
  checks.push({
    nombre: "STORAGE_DRIVER",
    ok: storage.driver === "r2",
    nivel: storage.driver === "r2" ? "ok" : "warn",
    detalle: storage.driver === "r2"
      ? `r2 (bucket ${storage.bucket}, region ${storage.region})`
      : `${storage.driver} (se usa supabase; R2 no está activo)`,
  });
  for (const [name, ok] of [
    ["R2_ENDPOINT/R2_ACCOUNT_ID", storage.endpointSet],
    ["R2_ACCESS_KEY_ID", storage.accessKeySet],
    ["R2_SECRET_ACCESS_KEY", storage.secretSet],
  ] as const) {
    if (storage.driver === "r2" || ok) {
      checks.push({ nombre: name, ok, nivel: ok ? "ok" : storage.driver === "r2" ? "error" : "warn", detalle: ok ? "definida" : "falta" });
    }
  }
  if (storage.driver === "r2") {
    const r2 = await checkR2Connection();
    checks.push({
      nombre: "R2 clips",
      ok: r2.ok,
      nivel: r2.ok ? "ok" : "error",
      detalle: r2.ok ? "conectado y bucket accesible" : (r2.error || "no se pudo conectar"),
    });
  }

  const db = serverClient();
  if (!db) {
    checks.push({ nombre: "Supabase", ok: false, nivel: "error", detalle: "sin cliente (faltan variables)" });
    return NextResponse.json({ ok: false, checks, revisado: new Date().toISOString() }, { headers: { "Cache-Control": "no-store" } });
  }

  const tablas = [
    "sources", "jobs", "clips", "worker_status", "notificaciones",
    "accounts", "connections", "posts", "autopiloto_publicaciones", "rate_limit",
  ];
  const resultados = await Promise.all(tablas.map(async (t) => {
    // Algunas tablas no tienen columna "id": se cuenta con "*" para no dar falsos errores.
    const { error } = await db.from(t).select("*", { head: true, count: "exact" }).limit(1);
    return { t, ok: !error, error: error?.message };
  }));
  for (const r of resultados) {
    checks.push({ nombre: `tabla ${r.t}`, ok: r.ok, nivel: r.ok ? "ok" : "error", detalle: r.ok ? "responde" : r.error });
  }

  try {
    const { data: ws } = await db.from("worker_status").select("seen_at,info").eq("id", 1).maybeSingle();
    const age = ws?.seen_at ? Math.round((Date.now() - new Date(ws.seen_at).getTime()) / 1000) : null;
    checks.push({
      nombre: "latido del worker",
      ok: age !== null && age < 300,
      nivel: age === null ? "warn" : age < 120 ? "ok" : age < 900 ? "warn" : "error",
      detalle: age === null ? "sin datos" : `hace ${age} s`,
    });
  } catch {
    checks.push({ nombre: "latido del worker", ok: false, nivel: "warn", detalle: "no se pudo leer" });
  }

  const errores = checks.filter((c) => c.nivel === "error").length;
  const avisos = checks.filter((c) => c.nivel === "warn").length;
  return NextResponse.json(
    { ok: errores === 0, errores, avisos, checks, version: process.env.NEXT_PUBLIC_APP_VERSION || "2.0",
      commit: (process.env.VERCEL_GIT_COMMIT_SHA || "").slice(0, 7) || "local", revisado: new Date().toISOString() },
    { headers: { "Cache-Control": "no-store" } }
  );
}
