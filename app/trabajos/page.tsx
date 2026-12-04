"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import ConfirmButton from "@/components/ConfirmButton";
import EmptyState from "@/components/EmptyState";
import RelativeTime from "@/components/RelativeTime";
import { errorText, fetchJSON } from "@/lib/api";
import toast from "@/lib/toast";

type Job = {
  id: string;
  type: string;
  status: string;
  attempts: number;
  max_attempts: number;
  last_error: string | null;
  created_at: string | null;
  locked_at: string | null;
  run_after: string | null;
  source_id: string | null;
  source: string | null;
};

type Counts = { queued: number; running: number; error: number; done: number };
type Data = { jobs: Job[]; counts: Counts; error?: string };

const TIPO: Record<string, string> = {
  record: "Directo",
  download: "Descargar video",
  transform: "Transformar",
  text_to_video: "Crear con IA",
  analyze: "Analizar",
  search: "Buscador viral",
  format: "Formatos 1:1 / 16:9",
  clip: "Clip / rehacer",
};

const ESTADO: Record<string, string> = {
  queued: "En cola",
  running: "Corriendo",
  error: "Con error",
  done: "Hecho",
  cancelled: "Cancelado",
};

const ICONO: Record<string, string> = {
  record: "🔴", download: "⬇️", transform: "🎬", text_to_video: "✨",
  analyze: "🧠", search: "🔎", format: "📐", clip: "✂️",
};

const FILTROS = [
  { k: "", label: "Todos" },
  { k: "queued", label: "En cola" },
  { k: "running", label: "Corriendo" },
  { k: "error", label: "Con error" },
  { k: "done", label: "Hechos" },
];

const VACIO: Counts = { queued: 0, running: 0, error: 0, done: 0 };

export default function TrabajosPage() {
  const [filtro, setFiltro] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [counts, setCounts] = useState<Counts>(VACIO);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    try {
      const q = filtro ? `?status=${filtro}&limit=100` : "?limit=100";
      const j = await fetchJSON<Data>(`/api/jobs${q}`);
      setJobs(j.jobs ?? []);
      setCounts(j.counts ?? VACIO);
      setErr(j.error ?? "");
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [filtro]);

  useEffect(() => {
    setLoading(true);
    load();
    const t = setInterval(load, 10_000);
    return () => clearInterval(t);
  }, [load]);

  async function accion(path: string, body: unknown, okMsg: (n: number) => string) {
    setBusy(path);
    try {
      const r = await fetchJSON<{ reencolados?: number; borrados?: number }>(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      const n = r.reencolados ?? r.borrados ?? 0;
      toast.ok(okMsg(n));
      load();
    } catch (e) {
      toast.error(errorText(e));
    } finally {
      setBusy("");
    }
  }

  const reintentar = (id: string) => accion("/api/jobs/requeue", { ids: [id] }, (n) => n ? "Trabajo reencolado" : "No se pudo reencolar");
  const borrar = (id: string) => accion("/api/jobs/clear", { ids: [id] }, (n) => n ? "Trabajo borrado" : "No se pudo borrar");
  const reintentarTodos = () => accion("/api/jobs/requeue", { errors: true }, (n) => `${n} trabajo(s) reencolado(s)`);
  const borrarTodos = () => accion("/api/jobs/clear", {}, (n) => `${n} trabajo(s) borrado(s)`);

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Trabajos del worker</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Qué está descargando, analizando o cortando ahora. Se actualiza solo cada 10 segundos.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn sm ghost" onClick={load} disabled={loading}>
            {loading ? "Cargando…" : "Actualizar"}
          </button>
          <button type="button" className="btn sm ghost" onClick={reintentarTodos} disabled={!counts.error || !!busy}>
            Reintentar errores ({counts.error})
          </button>
          <ConfirmButton onConfirm={borrarTodos} disabled={!counts.error || !!busy} confirmText="¿Borrar todos?">
            Borrar errores
          </ConfirmButton>
          <Link href="/panel" className="btn sm">Centro de mando</Link>
        </div>
      </div>

      {err && <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>{err}</div>}

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 16 }}>
        {FILTROS.map((f) => {
          const n = f.k ? counts[f.k as keyof Counts] : 0;
          return (
            <button key={f.k || "all"} type="button"
              className={`btn sm ${filtro === f.k ? "" : "ghost"}`}
              onClick={() => setFiltro(f.k)} aria-pressed={filtro === f.k}>
              {f.label}{f.k ? ` (${n})` : ""}
            </button>
          );
        })}
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12, color: "var(--muted2)", fontSize: 12 }}>
        <span>En cola: <b style={{ color: "var(--text)" }}>{counts.queued}</b></span>
        <span>· Corriendo: <b style={{ color: "var(--text)" }}>{counts.running}</b></span>
        <span>· Con error: <b style={{ color: counts.error ? "var(--red2)" : "var(--text)" }}>{counts.error}</b></span>
        <span>· Hechos: <b style={{ color: "var(--text)" }}>{counts.done}</b></span>
      </div>

      <div style={{ display: "grid", gap: 8, marginTop: 18 }}>
        {!loading && jobs.length === 0 && (
          <EmptyState icon="🧰" title="No hay trabajos aquí" hint="Cuando crees un clip o analices un video, aparecerá en esta lista."
            href="/crear-ia" cta="Crear con IA" />
        )}
        {jobs.map((j) => {
          const esError = j.status === "error";
          return (
            <div key={j.id} className="card"
              style={{ display: "flex", alignItems: "flex-start", gap: 12, flexWrap: "wrap",
                borderColor: esError ? "rgba(244,63,94,.45)" : undefined }}>
              <span aria-hidden style={{ fontSize: 20, lineHeight: "28px" }}>{ICONO[j.type] ?? "⚙️"}</span>
              <div style={{ flex: 1, minWidth: 220 }}>
                <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                  <b>{TIPO[j.type] ?? j.type}</b>
                  <span className="pill ghost" style={{ fontSize: 11, padding: "2px 8px" }}>{ESTADO[j.status] ?? j.status}</span>
                  <small style={{ color: "var(--muted2)" }}>
                    intento {j.attempts || 1}/{j.max_attempts || 3}
                  </small>
                </div>
                <div style={{ color: "var(--muted)", fontSize: 13, marginTop: 2, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {j.source || "(sin fuente)"}
                </div>
                <small style={{ color: "var(--muted2)" }}>
                  creado <RelativeTime iso={j.created_at} />
                  {j.status === "running" && j.locked_at ? <> · tomado <RelativeTime iso={j.locked_at} /></> : null}
                  {j.status === "queued" && j.run_after ? <> · espera hasta {new Date(j.run_after).toLocaleTimeString("es-DO", { hour: "2-digit", minute: "2-digit" })}</> : null}
                </small>
                {j.last_error && (
                  <div style={{ marginTop: 6, color: "var(--red2)", fontSize: 12, lineHeight: 1.4,
                    display: "-webkit-box", WebkitLineClamp: 3, WebkitBoxOrient: "vertical", overflow: "hidden" }}
                    title={j.last_error}>
                    {j.last_error}
                  </div>
                )}
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {esError && (
                  <>
                    <button type="button" className="btn sm" disabled={!!busy} onClick={() => reintentar(j.id)}>
                      Reintentar
                    </button>
                    <ConfirmButton onConfirm={() => borrar(j.id)} disabled={!!busy} confirmText="¿Borrar?">
                      Borrar
                    </ConfirmButton>
                  </>
                )}
                {j.status === "running" && <small style={{ color: "var(--muted2)", alignSelf: "center" }}>En proceso…</small>}
                {j.status === "queued" && <small style={{ color: "var(--muted2)", alignSelf: "center" }}>Esperando turno</small>}
              </div>
            </div>
          );
        })}
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <b>Reglas de esta pantalla</b>
        <ul style={{ color: "var(--muted)", margin: "8px 0 0", paddingLeft: 18, lineHeight: 1.6, fontSize: 13 }}>
          <li>Reintentar reinicia los intentos de ese trabajo y lo devuelve a la cola.</li>
          <li>Los <b>directos (record)</b> nunca se reintentan desde aquí, para no grabar dos veces.</li>
          <li>Borrar solo quita trabajos con error; no toca clips ya creados ni los que están corriendo.</li>
        </ul>
      </div>
    </div>
  );
}
