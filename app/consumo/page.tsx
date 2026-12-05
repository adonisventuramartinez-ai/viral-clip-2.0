"use client";
import { useEffect, useState } from "react";

type Resumen = {
  clips: number; bytes: number; sources: number; posts: number; jobs30: number; jobs_error30: number;
  views: number; likes: number; comments: number; shares: number;
};

const n = (v: number | null | undefined) => Number(v ?? 0).toLocaleString("es");
const gb = (b: number) => (Number(b ?? 0) / 1073741824).toFixed(2);

export default function Consumo() {
  const [r, setR] = useState<Resumen | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const res = await fetch("/api/consumo", { cache: "no-store" });
        const j = await res.json();
        if (!res.ok) throw new Error(j.error || "No se pudo cargar");
        if (alive) setR(j.resumen);
      } catch (e: any) {
        if (alive) setErr(e?.message || "Error de conexión");
      }
    })();
    return () => { alive = false; };
  }, []);

  return (
    <div className="page">
      <h1>Consumo</h1>
      <p className="sub">Todo lo que gasta y produce la cuenta, en una sola vista. El detalle de almacenamiento está en <a className="viral" href="/almacenamiento">Almacenamiento</a>.</p>
      {err && <div className="banner">{err}</div>}
      {!r && !err && <p>Cargando…</p>}
      {r && (
        <>
          <div className="grid4">
            <div className="card"><div style={{ color: "var(--muted)" }}>Clips</div><b style={{ fontSize: 26 }}>{n(r.clips)}</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Almacenamiento</div><b style={{ fontSize: 26 }}>{gb(r.bytes)} GB</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Videos fuente</div><b style={{ fontSize: 26 }}>{n(r.sources)}</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Publicaciones</div><b style={{ fontSize: 26 }}>{n(r.posts)}</b></div>
          </div>
          <div className="grid4" style={{ marginTop: 14 }}>
            <div className="card"><div style={{ color: "var(--muted)" }}>Trabajos (30 días)</div><b style={{ fontSize: 26 }}>{n(r.jobs30)}</b></div>
            <div className={`card ${r.jobs_error30 ? "red" : ""}`}><div style={{ color: "var(--muted)" }}>Con error</div><b style={{ fontSize: 26 }}>{n(r.jobs_error30)}</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Vistas</div><b style={{ fontSize: 26 }}>{n(r.views)}</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Me gusta</div><b style={{ fontSize: 26 }}>{n(r.likes)}</b></div>
          </div>
          <div className="grid2" style={{ marginTop: 14 }}>
            <div className="card"><div style={{ color: "var(--muted)" }}>Comentarios</div><b style={{ fontSize: 26 }}>{n(r.comments)}</b></div>
            <div className="card"><div style={{ color: "var(--muted)" }}>Compartidos</div><b style={{ fontSize: 26 }}>{n(r.shares)}</b></div>
          </div>
        </>
      )}
    </div>
  );
}
