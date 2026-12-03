"use client";
import Link from "next/link";
import { useMemo } from "react";

import CopyButton from "@/components/CopyButton";
import RelativeTime from "@/components/RelativeTime";
import { errorText, fetchJSON } from "@/lib/api";
import toast from "@/lib/toast";
import { usePolling } from "@/lib/usePolling";

type Check = { nombre: string; ok: boolean; nivel: "ok" | "warn" | "error"; detalle?: string };
type Doctor = { ok: boolean; errores: number; avisos: number; checks: Check[]; version?: string; commit?: string; revisado?: string; error?: string };

const COLOR: Record<Check["nivel"], string> = { ok: "var(--emerald2)", warn: "var(--orange)", error: "var(--red2)" };
const ICON: Record<Check["nivel"], string> = { ok: "✓", warn: "!", error: "×" };

export default function SaludPage() {
  const { data, error, loading, refresh, lastAt } = usePolling<Doctor>("/api/doctor", { every: 60_000 });
  const checks = data?.checks ?? [];

  const grupos = useMemo(() => {
    const g: Record<string, Check[]> = { "Entorno": [], "Supabase": [], "Sistema": [] };
    for (const c of checks) {
      if (c.nombre.startsWith("tabla ")) g["Supabase"].push(c);
      else if (c.nombre.includes("worker") || c.nombre.includes("latido") || c.nombre === "Supabase") g["Sistema"].push(c);
      else g["Entorno"].push(c);
    }
    return g;
  }, [checks]);

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Salud del sistema</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Revisa variables, tablas y el latido del worker sin mostrar ningún secreto.
            {lastAt ? <> · <RelativeTime iso={new Date(lastAt).toISOString()} /></> : null}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button type="button" className="btn sm ghost" onClick={refresh} disabled={loading}>{loading ? "Revisando…" : "Revisar otra vez"}</button>
          <CopyButton text={() => JSON.stringify({ version: data?.version, commit: data?.commit, errores: data?.errores, avisos: data?.avisos })} label="Copiar resumen" />
        </div>
      </div>

      {(error || data?.error) && (
        <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>{error || data?.error}</div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, marginTop: 18 }}>
        <div className="stat"><span style={{ color: "var(--muted)", fontSize: 12 }}>ESTADO</span>
          <b style={{ color: data?.ok ? "var(--emerald2)" : "var(--red2)", fontSize: 26 }}>{loading ? "…" : data?.ok ? "Todo bien" : "Revisar"}</b></div>
        <div className="stat"><span style={{ color: "var(--muted)", fontSize: 12 }}>ERRORES</span>
          <b style={{ color: "var(--red2)", fontSize: 26 }}>{data?.errores ?? 0}</b></div>
        <div className="stat"><span style={{ color: "var(--muted)", fontSize: 12 }}>AVISOS</span>
          <b style={{ color: "var(--orange)", fontSize: 26 }}>{data?.avisos ?? 0}</b></div>
        <div className="stat"><span style={{ color: "var(--muted)", fontSize: 12 }}>VERSIÓN</span>
          <b style={{ fontSize: 22 }}>{data?.version || "2.0"}</b><small style={{ color: "var(--muted2)" }}>{data?.commit || "local"}</small></div>
      </div>

      {Object.entries(grupos).map(([grupo, lista]) => lista.length > 0 && (
        <div key={grupo} className="card" style={{ marginTop: 16, padding: 0, overflow: "hidden" }}>
          <div style={{ padding: "12px 14px", borderBottom: "1px solid var(--line)" }}><b>{grupo}</b></div>
          {lista.map((c, i) => (
            <div key={`${c.nombre}-${i}`} style={{ display: "flex", gap: 10, alignItems: "center", padding: "10px 14px", borderTop: i ? "1px solid var(--line)" : undefined }}>
              <span aria-hidden style={{ width: 20, height: 20, borderRadius: 10, display: "grid", placeItems: "center",
                background: `${COLOR[c.nivel]}22`, color: COLOR[c.nivel], fontWeight: 800, fontSize: 12 }}>{ICON[c.nivel]}</span>
              <span style={{ flex: 1 }}>{c.nombre}</span>
              <small style={{ color: COLOR[c.nivel], textAlign: "right" }}>{c.detalle || (c.ok ? "ok" : "falla")}</small>
            </div>
          ))}
        </div>
      ))}

      <div className="card" style={{ marginTop: 16 }}>
        <b>Diagnóstico técnico</b>
        <p style={{ color: "var(--muted)", fontSize: 13 }}>
          <code>/api/health</code> devuelve el detalle completo (tablas, bucket, jobs por estado). Requiere sesión iniciada.
        </p>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <Link href="/panel" className="btn sm ghost">Centro de mando</Link>
          <button type="button" className="btn sm ghost" onClick={async () => {
            try {
              const j = await fetchJSON<Record<string, unknown>>("/api/health");
              await navigator.clipboard.writeText(JSON.stringify(j, null, 2));
              toast.ok("Diagnóstico copiado");
            } catch (e) { toast.error(errorText(e)); }
          }}>Copiar /api/health</button>
        </div>
      </div>
    </div>
  );
}
