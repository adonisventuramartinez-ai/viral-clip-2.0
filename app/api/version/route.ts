import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const revalidate = 0;

// Qué versión está corriendo: útil para saber si Vercel ya tiene el último deploy.
export async function GET() {
  const commit = (process.env.VERCEL_GIT_COMMIT_SHA || "").slice(0, 7) || "local";
  return NextResponse.json(
    {
      app: "clipforge",
      version: process.env.NEXT_PUBLIC_APP_VERSION || "2.0",
      commit,
      branch: process.env.VERCEL_GIT_COMMIT_REF || null,
      env: process.env.VERCEL_ENV || process.env.NODE_ENV,
      region: process.env.VERCEL_REGION || null,
      node: process.version,
      ahora: new Date().toISOString(),
    },
    { headers: { "Cache-Control": "no-store" } }
  );
}
