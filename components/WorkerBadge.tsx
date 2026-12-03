"use client";
import { useEffect, useState } from "react";

import { fetchJSON } from "@/lib/api";
import { relativeTime } from "@/lib/format";

type Salud = { haceSeg?: number | null; visto?: string | null; online?: boolean };

/** Chip en la barra superior: verde si el worker dio señales hace < 2 min. */
export default function WorkerBadge() {
  const [estado, setEstado] = useState<"cargando" | "vivo" | "lento" | "apagado" | "sin" >("cargando");
  const [visto, setVisto] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    async function load() {
      try {
        // Endpoint ligero: no recorre jobs ni tablas como /api/health.
        const j = await fetchJSON<Salud>("/api/worker");
        if (!alive) return;
        setVisto(j.visto ?? null);
        const s = Number(j.haceSeg);
        if (!j.visto || !Number.isFinite(s)) setEstado("sin");
        else if (s < 120) setEstado("vivo");
        else if (s < 900) setEstado("lento");
        else setEstado("apagado");
      } catch {
        if (alive) setEstado("sin");
      }
    }
    load();
    const t = setInterval(() => { if (!document.hidden) load(); }, 45_000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  const meta = {
    cargando: { txt: "Worker…", color: "var(--muted2)", dot: "#64748b" },
    vivo: { txt: "Worker activo", color: "var(--emerald2)", dot: "#10b981" },
    lento: { txt: "Worker lento", color: "var(--orange)", dot: "#f59e0b" },
    apagado: { txt: "Worker apagado", color: "var(--red2)", dot: "#f43f5e" },
    sin: { txt: "Worker sin datos", color: "var(--muted)", dot: "#64748b" },
  }[estado];

  return (
    <span className="pill ghost" title={`Última señal: ${relativeTime(visto)}`} style={{ fontSize: 12, gap: 7, cursor: "default" }}>
      <span style={{ width: 8, height: 8, borderRadius: 8, background: meta.dot, boxShadow: `0 0 8px ${meta.dot}` }} />
      <span style={{ color: meta.color }}>{meta.txt}</span>
    </span>
  );
}
