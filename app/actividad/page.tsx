"use client";
import Link from "next/link";
import { useMemo, useState } from "react";

import EmptyState from "@/components/EmptyState";
import RelativeTime from "@/components/RelativeTime";
import { RowsSkeleton } from "@/components/Skeletons";
import { usePolling } from "@/lib/usePolling";

type Evento = { id: string; tipo: string; titulo: string; detalle?: string | null; estado?: string | null; cuando: string; href?: string };

const TIPOS = ["todo", "trabajo", "clip", "aviso", "fuente"] as const;

const COLOR: Record<string, string> = {
  trabajo: "var(--violet2)", clip: "var(--cyan2)", aviso: "var(--orange)", fuente: "var(--emerald2)",
};

export default function ActividadPage() {
  const { data, error, loading, refresh, lastAt } = usePolling<{ eventos: Evento[] }>("/api/activity", { every: 30_000 });
  const [tipo, setTipo] = useState<(typeof TIPOS)[number]>("todo");

  const eventos = useMemo(() => {
    const all = data?.eventos ?? [];
    return tipo === "todo" ? all : all.filter((e) => e.tipo === tipo);
  }, [data, tipo]);

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Actividad</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Trabajos, clips, avisos y fuentes, todo mezclado por fecha.
            {lastAt ? <> · <RelativeTime iso={new Date(lastAt).toISOString()} /></> : null}
          </p>
        </div>
        <button type="button" className="btn sm ghost" onClick={refresh} disabled={loading}>{loading ? "Cargando…" : "Actualizar"}</button>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
        {TIPOS.map((t) => (
          <button key={t} type="button" className={`pill ghost`} onClick={() => setTipo(t)}
            style={{ padding: "6px 14px", fontSize: 13, opacity: tipo === t ? 1 : 0.6,
              borderColor: tipo === t ? "var(--violet)" : "var(--glass-border)" }}>
            {t === "todo" ? "Todo" : t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {error && <div className="card" style={{ marginTop: 16, color: "var(--red2)" }}>{error}</div>}

      {loading && !data ? (
        <div style={{ marginTop: 16 }}><RowsSkeleton n={6} /></div>
      ) : eventos.length === 0 ? (
        <EmptyState icon="📭" title="Sin actividad todavía" hint="Cuando el worker procese algo, aparecerá aquí." href="/crear-ia" cta="Crear con IA" />
      ) : (
        <div className="card" style={{ marginTop: 16, padding: 0, overflow: "hidden" }}>
          {eventos.map((e, i) => {
            const inner = (
              <div style={{ display: "flex", gap: 12, alignItems: "flex-start", padding: "12px 14px", borderTop: i ? "1px solid var(--line)" : undefined }}>
                <span style={{ width: 9, height: 9, borderRadius: 9, marginTop: 6, background: COLOR[e.tipo] || "var(--muted2)", boxShadow: `0 0 8px ${COLOR[e.tipo] || "transparent"}` }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                    <b style={{ fontSize: 14 }}>{e.titulo}</b>
                    <small style={{ color: COLOR[e.tipo] || "var(--muted2)" }}>{e.tipo}</small>
                    {e.estado && <small style={{ color: "var(--muted2)" }}>· {e.estado}</small>}
                  </div>
                  {e.detalle && <div style={{ color: "var(--muted)", fontSize: 13, marginTop: 2, overflow: "hidden", textOverflow: "ellipsis" }}>{e.detalle}</div>}
                </div>
                <small style={{ color: "var(--muted2)", whiteSpace: "nowrap" }}><RelativeTime iso={e.cuando} /></small>
              </div>
            );
            return e.href ? <Link key={e.id} href={e.href} style={{ color: "inherit", textDecoration: "none", display: "block" }}>{inner}</Link> : <div key={e.id}>{inner}</div>;
          })}
        </div>
      )}
    </div>
  );
}
