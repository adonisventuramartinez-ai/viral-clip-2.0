"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import EmptyState from "@/components/EmptyState";
import { fmtTime } from "@/lib/format";
import type { Clip } from "@/lib/types";

const DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

function inicioSemana(d: Date) {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
  return x;
}
function sumarDias(d: Date, n: number) {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  x.setDate(x.getDate() + n);
  return x;
}
function clave(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function hora(iso?: string) {
  if (!iso) return "";
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export default function CalendarioPage() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [cargando, setCargando] = useState(true);
  const [err, setErr] = useState("");
  const [hoy, setHoy] = useState<Date | null>(null);
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    setHoy(new Date());
    let alive = true;
    fetch("/api/clips", { cache: "no-store" })
      .then((r) => r.json())
      .then((j) => {
        if (!alive) return;
        if (j.error) setErr(j.error);
        else setClips((j.clips as Clip[]) ?? []);
      })
      .catch(() => { if (alive) setErr("No se pudo conectar con el servidor"); })
      .finally(() => { if (alive) setCargando(false); });
    return () => { alive = false; };
  }, []);

  const base = hoy ? inicioSemana(hoy) : null;
  const dias = useMemo(
    () => (base ? Array.from({ length: 7 }, (_, i) => sumarDias(base, offset * 7 + i)) : []),
    [base, offset]
  );

  const programados = useMemo(() => clips.filter((c) => !!c.scheduledAt), [clips]);
  const porDia = useMemo(() => {
    const m: Record<string, Clip[]> = {};
    for (const c of programados) {
      const k = clave(new Date(c.scheduledAt as string));
      (m[k] ??= []).push(c);
    }
    for (const k of Object.keys(m)) {
      m[k].sort((a, b) => Date.parse(a.scheduledAt as string) - Date.parse(b.scheduledAt as string));
    }
    return m;
  }, [programados]);

  const hoyClave = hoy ? clave(hoy) : "";
  const enSemana = dias.flatMap((d) => porDia[clave(d)] ?? []);
  const proximo = [...programados]
    .filter((c) => Date.parse(c.scheduledAt as string) >= Date.now())
    .sort((a, b) => Date.parse(a.scheduledAt as string) - Date.parse(b.scheduledAt as string))[0];

  const etiqueta = dias.length
    ? `${dias[0].getDate()} ${MESES[dias[0].getMonth()]} – ${dias[6].getDate()} ${MESES[dias[6].getMonth()]} ${dias[6].getFullYear()}`
    : "";

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Calendario</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Lo que está programado, por día. {programados.length} clip(s) con fecha.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn sm ghost" onClick={() => setOffset((o) => o - 1)} aria-label="Semana anterior">←</button>
          <button type="button" className="btn sm ghost" onClick={() => setOffset(0)}>Hoy</button>
          <button type="button" className="btn sm ghost" onClick={() => setOffset((o) => o + 1)} aria-label="Semana siguiente">→</button>
          <Link href="/programas" className="btn sm">Programar</Link>
        </div>
      </div>

      {err && <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>{err}</div>}

      <div className="card" style={{ marginTop: 16, display: "flex", flexWrap: "wrap", gap: 14, alignItems: "center", justifyContent: "space-between" }}>
        <b style={{ textTransform: "capitalize" }}>{etiqueta || "Cargando…"}</b>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <span className="pill" style={{ fontSize: 12 }}>Esta semana: <b>{enSemana.length}</b></span>
          {proximo ? (
            <span className="pill" style={{ fontSize: 12 }}>
              Próximo: <b>{hora(proximo.scheduledAt)}</b> · {new Date(proximo.scheduledAt as string).toLocaleDateString("es", { day: "2-digit", month: "short" })}
            </span>
          ) : (
            <span className="pill" style={{ fontSize: 12, color: "var(--muted)" }}>Nada próximo</span>
          )}
        </div>
      </div>

      {cargando ? (
        <div className="card" style={{ marginTop: 14, color: "var(--muted2)" }}>Cargando calendario…</div>
      ) : (
        <div className="cal-grid">
          {dias.map((d, i) => {
            const k = clave(d);
            const lista = porDia[k] ?? [];
            const esHoy = k === hoyClave;
            return (
              <div key={k} className="card" style={{ padding: 10, minHeight: 180,
                borderColor: esHoy ? "rgba(99,102,241,.6)" : undefined,
                background: esHoy ? "rgba(99,102,241,.08)" : undefined }}>
                <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 8 }}>
                  <span style={{ fontSize: 12, color: "var(--muted2)" }}>{DIAS[i]}</span>
                  <b style={{ color: esHoy ? "var(--violet)" : "var(--text)" }}>{d.getDate()}</b>
                </div>
                {lista.length === 0 ? (
                  <small style={{ color: "var(--muted2)" }}>—</small>
                ) : lista.map((c) => (
                  <Link key={c.id} href="/biblioteca" style={{
                    display: "block", color: "inherit", textDecoration: "none", marginBottom: 6,
                    padding: "7px 8px", borderRadius: 8, border: "1px solid var(--line)",
                    background: c.publishStatus === "published" ? "rgba(16,185,129,.1)"
                      : c.publishStatus === "error" ? "rgba(244,63,94,.1)" : "rgba(99,102,241,.1)",
                  }}>
                    <span style={{ fontSize: 12, color: "var(--muted2)" }}>{hora(c.scheduledAt)}</span>
                    <span style={{ display: "block", fontSize: 12, lineHeight: 1.25, overflow: "hidden",
                      textOverflow: "ellipsis", WebkitLineClamp: 2, WebkitBoxOrient: "vertical" }}>
                      {c.title || "Sin título"}
                    </span>
                    <span style={{ fontSize: 11, color: "var(--muted2)" }}>
                      {c.seconds ? fmtTime(Math.round(c.seconds)) : ""} {c.score ? `· ${c.score}` : ""}
                    </span>
                  </Link>
                ))}
              </div>
            );
          })}
        </div>
      )}

      {!cargando && programados.length === 0 && (
        <EmptyState icon="🗓️" title="No hay clips programados" hint="Programa desde la biblioteca o desde Programas y aparecerán aquí."
          href="/programas" cta="Programar un clip" />
      )}

      <div className="card" style={{ marginTop: 14 }}>
        <b>Sin fecha</b>
        <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
          {clips.length - programados.length} clip(s) todavía no tienen hora de publicación.
        </p>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 10 }}>
          <Link href="/biblioteca" className="btn sm ghost">Ver biblioteca</Link>
          <Link href="/comparar" className="btn sm ghost">Elegir cuál publicar</Link>
        </div>
      </div>
    </div>
  );
}
