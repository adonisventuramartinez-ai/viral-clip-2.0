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

const QUICK = [
  { href: "/crear-ia", icon: "??", t: "Crear video con IA", d: "Tema ? guion ? video listo en serie." },
  { href: "/historias", icon: "??", t: "Historia animada", d: "Escenas, voz, subt?tulos y CTA." },
  { href: "/buscador", icon: "??", t: "Buscar virales", d: "Encuentra ideas que ya funcionan." },
  { href: "/autopiloto", icon: "?", t: "Autopiloto", d: "Automatiza creaci?n y publicaci?n." },
  { href: "/biblioteca", icon: "??", t: "Biblioteca", d: "Clips listos para publicar o descargar." },
  { href: "/calendario", icon: "??", t: "Calendario", d: "Programa y controla publicaciones." },
  { href: "/redes", icon: "??", t: "Redes conectadas", d: "Facebook, IG, YouTube y m?s." },
  { href: "/salud", icon: "??", t: "Salud del sistema", d: "Worker, R2, Supabase y estado." },
];

export default function PanelPage() {
  const { data, error, loading, refresh, lastAt } = usePolling<Stats>("/api/stats", { every: 30_000 });
  const [busy, setBusy] = useState("");

  const c = data?.contadores ?? {};
  const recientes = useMemo(() => data?.recientes ?? [], [data]);
  const workerOnline = !!data?.worker?.visto;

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
      <div className="hero-pro">
        <div className="eyebrow">Viral Clip 2.0 ? Centro de control</div>
        <h1>Convierte ideas en videos virales y listos para monetizar</h1>
        <p>
          Crea historias 3D, videos explicativos y series con CTA. Controla worker, cola, biblioteca y publicaci?n desde un solo lugar.
          {lastAt ? <> <span className="pill2">Actualizado <RelativeTime iso={new Date(lastAt).toISOString()} /></span></> : null}
        </p>
        <div className="toolbar" style={{ marginTop: 14 }}>
          <Link href="/crear-ia" className="btn primary">+ Crear video 3D/IA</Link>
          <Link href="/historias" className="btn">+ Historia animada</Link>
          <Link href="/buscador" className="btn ghost">Buscar ideas virales</Link>
          <button type="button" className="btn ghost" onClick={refresh} disabled={loading}>{loading ? "Actualizando..." : "Actualizar"}</button>
          <ExportButton url="/api/clips/export" name="clips" label="Exportar" />
        </div>
      </div>

      {(error || data?.error) && (
        <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>
          {error || data?.error}
        </div>
      )}

      <div className="section-title">
        <div><h2 style={{margin:0}}>Resumen r?pido</h2><p>Estado real de tu operaci?n.</p></div>
        <span className={workerOnline ? "badge green" : "badge red"}>{workerOnline ? "Worker activo" : "Worker sin se?al"}</span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12 }}>
        <StatCard label="Clips" value={compact(c.clips ?? 0)} hint={`${compact(c.clipsSemana ?? 0)} en 7 d?as`} href="/biblioteca" />
        <StatCard label="P?blicos" value={compact(c.clipsPublicos ?? 0)} hint="visibles en el feed" tone="cyan" />
        <StatCard label="Programados" value={compact(c.clipsProgramados ?? 0)} hint="esperando hora" tone="green" />
        <StatCard label="En cola" value={compact(c.jobsQueued ?? 0)} hint="trabajos esperando" tone="orange" href="/trabajos" />
        <StatCard label="Corriendo" value={compact(c.jobsRunning ?? 0)} hint="ahora mismo" tone="cyan" href="/trabajos" />
        <StatCard label="Con error" value={compact(c.jobsError ?? 0)} hint="para revisar" tone="red" href="/trabajos" />
        <StatCard label="Fuentes" value={compact(c.sources ?? 0)} hint="videos y directos" />
        <StatCard label="Publicaciones" value={compact(c.posts ?? 0)} hint="historial" tone="green" />
      </div>

      <div className="section-title">
        <div><h2 style={{margin:0}}>Acciones r?pidas</h2><p>Lo que m?s usas, a un clic.</p></div>
      </div>
      <div className="quick-grid">
        {QUICK.map(q => (
          <Link key={q.href} href={q.href} className="quick">
            <div style={{fontSize:22}}>{q.icon}</div>
            <div className="t">{q.t}</div>
            <div className="d">{q.d}</div>
          </Link>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 14, marginTop: 18 }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
            <b>Worker / Render</b>
            <Link href="/en-vivo" className="btn sm ghost">Ver en vivo</Link>
          </div>
          <p style={{ color: "var(--muted)", margin: "8px 0 0", fontSize: 14 }}>
            ?ltima se?al: <b><RelativeTime iso={data?.worker?.visto} /></b>
          </p>
          {data?.worker?.info ? (
            <pre style={{ marginTop: 10, maxHeight: 140, overflow: "auto", fontSize: 11, color: "var(--muted2)", background: "rgba(0,0,0,.25)", padding: 10, borderRadius: 10 }}>
              {JSON.stringify(data.worker.info, null, 1)}
            </pre>
          ) : (
            <p style={{ color: "var(--muted2)", fontSize: 13, marginTop: 10 }}>Sin informaci?n del worker todav?a.</p>
          )}
          <div className="toolbar" style={{ marginTop: 10 }}>
            <Link href="/trabajos" className="btn sm ghost">Trabajos</Link>
            <Link href="/salud" className="btn sm ghost">Salud</Link>
          </div>
        </div>

        <div className="card">
          <b>Mantenimiento r?pido</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 6 }}>
            Reencola trabajos colgados y limpia errores para mantener la cola sana.
          </p>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 10 }}>
            <button type="button" className="btn sm ghost" disabled={!!busy}
              onClick={() => accion("/api/jobs/requeue", { minutes: 180 }, "Trabajos reencolados")}>
              {busy === "/api/jobs/requeue" ? "Reencolando..." : "Reencolar colgados (3 h)"}
            </button>
            <button type="button" className="btn sm ghost danger" disabled={!!busy}
              onClick={() => accion("/api/jobs/clear", {}, "Trabajos con error borrados")}>
              {busy === "/api/jobs/clear" ? "Borrando..." : "Borrar errores"}
            </button>
          </div>
          <div className="notice" style={{ marginTop: 12 }}>
            Flujo recomendado: <b>Crear</b> ? revisar en <b>Biblioteca</b> ? <b>Programar/Publicar</b> ? medir en <b>Estad?sticas</b>.
          </div>
        </div>

        <div className="card">
          <b>Uso y costos</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 6 }}>
            Confirma que R2 est? activo (ahorra egress) y revisa el estado del sistema.
          </p>
          <div style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
            <a href="/api/uso" className="btn sm ghost" target="_blank" rel="noreferrer">Uso/costos (API)</a>
            <a href="/api/doctor" className="btn sm ghost" target="_blank" rel="noreferrer">Doctor</a>
            <Link href="/salud" className="btn sm ghost">Salud</Link>
          </div>
          <p style={{ color: "var(--muted2)", fontSize: 12, marginTop: 10 }}>
            Tip: en producci?n confirma <code>STORAGE_DRIVER=r2</code> y claves R2 en Vercel + worker.
          </p>
        </div>
      </div>

      <div className="section-title">
        <div><h2 style={{margin:0}}>?ltimos clips</h2><p>Lo m?s reciente generado por el sistema.</p></div>
        <Link href="/biblioteca" className="btn sm ghost">Ver biblioteca</Link>
      </div>
      {recientes.length === 0 ? (
        <EmptyState icon="??" title="A?n no hay clips" hint="Crea un video 3D o una historia animada para empezar."
          href="/crear-ia" cta="Crear con IA" />
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          {recientes.map((r, i) => (
            <div key={r.id} style={{ display: "flex", alignItems: "center", gap: 12, padding: "12px 14px", borderTop: i ? "1px solid var(--line)" : undefined }}>
              <ScoreBadge score={r.score} />
              <Link href="/biblioteca" style={{ flex: 1, color: "inherit", textDecoration: "none", minWidth: 0 }}>
                <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontWeight: 600 }}>{r.title || "Sin t?tulo"}</div>
                <small style={{ color: "var(--muted2)" }}>{r.publish_status || (r.is_public ? "p?blico" : "privado")}</small>
              </Link>
              <small style={{ color: "var(--muted2)", whiteSpace: "nowrap" }}><RelativeTime iso={r.created_at} /></small>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
