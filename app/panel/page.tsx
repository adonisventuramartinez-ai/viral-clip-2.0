"use client";
import Link from "next/link";
import { useMemo, useState } from "react";

import CopyButton from "@/components/CopyButton";
import EmptyState from "@/components/EmptyState";
import ExportButton from "@/components/ExportButton";
import RelativeTime from "@/components/RelativeTime";
import ScoreBadge from "@/components/ScoreBadge";
import StatCard from "@/components/StatCard";
import { errorText, fetchJSON } from "@/lib/api";
import { compact } from "@/lib/format";
import toast from "@/lib/toast";
import { usePolling } from "@/lib/usePolling";

type Stats = {
  contadores?: {
    clips?: number; clipsPublicos?: number; clipsProgramados?: number; clipsSemana?: number;
    sources?: number; jobsQueued?: number; jobsRunning?: number; jobsError?: number;
    posts?: number; notis?: number; cuentas?: number;
  };
  worker?: { visto?: string; info?: unknown } | null;
  recientes?: { id: string; title: string; score: number; created_at: string; is_public?: boolean; publish_status?: string }[];
  error?: string;
};

export default function PanelPage() {
  const { data, error, loading, refresh, lastAt } = usePolling<Stats>("/api/stats", { every: 30_000 });
  const [busy, setBusy] = useState("");

  const c = data?.contadores ?? {};
  const recientes = useMemo(() => data?.recientes ?? [], [data]);

  async function accion(path: string, body: unknown, okMsg: string) {
    setBusy(path);
    try {
      const r = await fetchJSON<{ reencolados?: number; borrados?: number }>(path, {
        method: "POST",
        body: JSON.stringify(body ?? {}),
      });
      const extra = r.reencolados ?? r.borrados;
      toast.ok(extra !== undefined ? `${okMsg} (${extra})` : okMsg);
      refresh();
    } catch (e) {
      toast.error(errorText(e));
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Centro de mando</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Todo lo que está pasando en ClipForge, en una sola pantalla.
            {lastAt ? <> · actualizado <RelativeTime iso={new Date(lastAt).toISOString()} /></> : null}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn sm ghost" onClick={refresh} disabled={loading}>
            {loading ? "Cargando…" : "Actualizar"}
          </button>
          <ExportButton url="/api/clips/export" name="clips" label="Exportar biblioteca" />
          <Link href="/salud" className="btn sm">Salud del sistema</Link>
        </div>
      </div>

      {(error || data?.error) && (
        <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>
          {error || data?.error}
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12, marginTop: 18 }}>
        <StatCard label="Clips" value={compact(c.clips ?? 0)} hint={`${compact(c.clipsSemana ?? 0)} en 7 días`} href="/biblioteca" />
        <StatCard label="Públicos" value={compact(c.clipsPublicos ?? 0)} hint="visibles en el feed" tone="cyan" />
        <StatCard label="Programados" value={compact(c.clipsProgramados ?? 0)} hint="esperando hora" tone="green" />
        <StatCard label="En cola" value={compact(c.jobsQueued ?? 0)} hint="trabajos esperando" tone="orange" href="/trabajos" />
        <StatCard label="Corriendo" value={compact(c.jobsRunning ?? 0)} hint="ahora mismo" tone="cyan" href="/trabajos" />
        <StatCard label="Con error" value={compact(c.jobsError ?? 0)} hint="para revisar" tone="red" href="/trabajos" />
        <StatCard label="Fuentes" value={compact(c.sources ?? 0)} hint="videos y directos" />
        <StatCard label="Publicaciones" value={compact(c.posts ?? 0)} hint="historial" tone="green" />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 14, marginTop: 18 }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
            <b>Worker</b>
            <Link href="/en-vivo" className="btn sm ghost">En vivo</Link>
          </div>
          <p style={{ color: "var(--muted)", margin: "8px 0 0", fontSize: 14 }}>
            Última señal: <b><RelativeTime iso={data?.worker?.visto} /></b>
          </p>
          {data?.worker?.info ? (
            <pre style={{ marginTop: 10, maxHeight: 130, overflow: "auto", fontSize: 11, color: "var(--muted2)",
              background: "rgba(0,0,0,.25)", padding: 10, borderRadius: 10 }}>
              {JSON.stringify(data.worker.info, null, 1)}
            </pre>
          ) : (
            <p style={{ color: "var(--muted2)", fontSize: 13 }}>Sin información del worker todavía.</p>
          )}
        </div>

        <div className="card">
          <b>Mantenimiento rápido</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 6 }}>
            Reencola trabajos colgados (nunca directos) y limpia los que quedaron en error.
          </p>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 10 }}>
            <button type="button" className="btn sm ghost" disabled={!!busy}
              onClick={() => accion("/api/jobs/requeue", { minutes: 180 }, "Trabajos reencolados")}>
              {busy === "/api/jobs/requeue" ? "Reencolando…" : "Reencolar colgados (3 h)"}
            </button>
            <button type="button" className="btn sm ghost danger" disabled={!!busy}
              onClick={() => accion("/api/jobs/clear", {}, "Trabajos con error borrados")}>
              {busy === "/api/jobs/clear" ? "Borrando…" : "Borrar errores"}
            </button>
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 12, flexWrap: "wrap" }}>
            <Link href="/trabajos" className="btn sm ghost">Ver trabajos</Link>
            <Link href="/crear-ia" className="btn sm">Crear un short</Link>
            <Link href="/laboratorio" className="btn sm ghost">Laboratorio viral</Link>
            <Link href="/miniaturas" className="btn sm ghost">Miniaturas</Link>
            <Link href="/comparar" className="btn sm ghost">Comparar clips</Link>
            <Link href="/analizar" className="btn sm ghost">Analizar video</Link>
            <CopyButton text={() => window.location.origin} label="Copiar enlace del panel" />
          </div>
        </div>

        <div className="card">
          <b>Uso y costos</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 6 }}>
            Revisa si R2 está activo (clips sin egress de Supabase) y un resumen simple de uso.
          </p>
          <div style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
            <a href="/api/uso" className="btn sm ghost" target="_blank" rel="noreferrer">Ver uso/costos (API)</a>
            <a href="/api/doctor" className="btn sm ghost" target="_blank" rel="noreferrer">Ver doctor</a>
            <Link href="/salud" className="btn sm ghost">Salud</Link>
          </div>
          <p style={{ color: "var(--muted2)", fontSize: 12, marginTop: 10 }}>
            Tip: en producción confirma que <code>STORAGE_DRIVER=r2</code> y las claves R2 estén en Vercel y en el worker.
          </p>
        </div>
      </div>

      <h2 style={{ marginTop: 26 }}>Últimos clips</h2>
      {recientes.length === 0 ? (
        <EmptyState icon="🎬" title="Aún no hay clips" hint="Analiza un video o crea un short para verlos aquí."
          href="/crear-ia" cta="Crear con IA" />
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          {recientes.map((r, i) => (
            <div key={r.id} style={{ display: "flex", alignItems: "center", gap: 12, padding: "11px 14px",
              borderTop: i ? "1px solid var(--line)" : undefined }}>
              <ScoreBadge score={r.score} />
              <Link href="/biblioteca" style={{ flex: 1, color: "inherit", textDecoration: "none", minWidth: 0 }}>
                <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.title || "Sin título"}</div>
                <small style={{ color: "var(--muted2)" }}>{r.publish_status || (r.is_public ? "público" : "privado")}</small>
              </Link>
              <small style={{ color: "var(--muted2)", whiteSpace: "nowrap" }}><RelativeTime iso={r.created_at} /></small>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
