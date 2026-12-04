"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import CopyButton from "@/components/CopyButton";
import EmptyState from "@/components/EmptyState";
import ScoreBadge from "@/components/ScoreBadge";
import { downloadCSV, toCSV } from "@/lib/csv";
import { fmtBytes, fmtTime } from "@/lib/format";
import type { Clip } from "@/lib/types";

const MAX = 4;

const ESTADO: Record<string, string> = {
  published: "Publicado",
  scheduled: "Programado",
  error: "Error",
};

function duracion(c: Clip) {
  if (c.seconds && c.seconds > 0) return fmtTime(Math.round(c.seconds));
  return c.start && c.end ? `${c.start}–${c.end}` : "—";
}

function portada(c: Clip) {
  const st = { aspectRatio: "9 / 16", borderRadius: 12, overflow: "hidden", background: c.thumb || "linear-gradient(135deg,#312e81,#0e7490)" };
  return (
    <div style={st}>
      {c.thumbUrl ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={c.thumbUrl} alt="" style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} />
      ) : (
        <div style={{ width: "100%", height: "100%", display: "grid", placeItems: "center", color: "rgba(255,255,255,.75)", fontSize: 26 }}>🎬</div>
      )}
    </div>
  );
}

export default function CompararPage() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    let alive = true;
    fetch("/api/clips", { cache: "no-store" })
      .then((r) => r.json())
      .then((j) => {
        if (!alive) return;
        if (j.error) setErr(j.error);
        else {
          const lista = (j.clips as Clip[]) ?? [];
          setClips(lista);
          // La biblioteca puede mandar los clips elegidos en la URL.
          const ids = (new URLSearchParams(window.location.search).get("ids") || "")
            .split(",").map((s) => s.trim()).filter(Boolean).slice(0, MAX);
          setSelected(ids.filter((id) => lista.some((c) => c.id === id)));
        }
      })
      .catch(() => { if (alive) setErr("No se pudo conectar con el servidor"); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  const filtrados = useMemo(() => {
    const t = q.trim().toLowerCase();
    return [...clips]
      .filter((c) => !t || c.title.toLowerCase().includes(t))
      .sort((a, b) => (b.score ?? 0) - (a.score ?? 0));
  }, [clips, q]);

  const elegidos = useMemo(
    () => selected.map((id) => clips.find((c) => c.id === id)).filter((c): c is Clip => !!c),
    [selected, clips]
  );
  const mejor = elegidos.reduce<Clip | null>((best, c) => (!best || c.score > best.score ? c : best), null);
  const segundos = elegidos.map((c) => Number(c.seconds ?? 0)).filter((n) => n > 0);
  const promedio = segundos.length ? Math.round(segundos.reduce((a, b) => a + b, 0) / segundos.length) : null;

  function alternar(id: string) {
    setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : prev.length >= MAX ? prev : [...prev, id]);
  }

  function comparacionTexto() {
    return elegidos.map((c) =>
      [
        `${c.title || "Sin título"}`,
        `score: ${c.score}`,
        `duración: ${duracion(c)}`,
        `estado: ${c.publishStatus ? ESTADO[c.publishStatus] ?? c.publishStatus : "sin publicar"}`,
        `formatos: ${Object.keys(c.formats || {}).join(", ") || "—"}`,
        `hashtags: ${(c.hashtags || []).join(" ") || "—"}`,
      ].join(" · ")
    ).join("\n");
  }

  function descargarComparacion() {
    const csv = toCSV(elegidos.map((c) => ({
      titulo: c.title || "Sin título",
      score: c.score,
      duracion: duracion(c),
      estado: c.publishStatus ? ESTADO[c.publishStatus] ?? c.publishStatus : "sin publicar",
      formatos: Object.keys(c.formats || {}).join(", "),
      hashtags: (c.hashtags || []).join(" "),
      motivo: c.reason || "",
    })));
    downloadCSV("comparacion-clips", csv);
  }

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Comparar clips</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Pon hasta {MAX} clips lado a lado y decide cuál publicar primero.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <CopyButton text={comparacionTexto} label="Copiar comparación" />
          {elegidos.length > 0 && (
            <CopyButton
              text={() => `${window.location.origin}/comparar?ids=${elegidos.map((c) => c.id).join(",")}`}
              label="Copiar enlace"
            />
          )}
          <button type="button" className="btn sm ghost" onClick={descargarComparacion} disabled={elegidos.length === 0}>CSV</button>
          <Link href="/biblioteca" className="btn sm ghost">Ir a la biblioteca</Link>
        </div>
      </div>

      {err && <div className="card" style={{ marginTop: 16, borderColor: "rgba(244,63,94,.5)", color: "var(--red2)" }}>{err}</div>}

      <div style={{ display: "grid", gridTemplateColumns: "minmax(220px, 300px) 1fr", gap: 14, marginTop: 18, alignItems: "start" }}>
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div style={{ padding: 12, borderBottom: "1px solid var(--line)" }}>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar clip…" aria-label="Buscar clip" />
            <small style={{ color: "var(--muted2)", display: "block", marginTop: 8 }}>
              {selected.length}/{MAX} elegidos · {clips.length} en total
            </small>
          </div>
          <div style={{ maxHeight: 560, overflowY: "auto" }}>
            {loading ? (
              <div style={{ padding: 14, color: "var(--muted2)" }}>Cargando…</div>
            ) : filtrados.length === 0 ? (
              <div style={{ padding: 14, color: "var(--muted2)", fontSize: 13 }}>No hay clips que coincidan.</div>
            ) : filtrados.map((c, i) => {
              const on = selected.includes(c.id);
              const lleno = !on && selected.length >= MAX;
              return (
                <button key={c.id} type="button" onClick={() => alternar(c.id)} disabled={lleno}
                  style={{
                    display: "flex", gap: 10, alignItems: "center", width: "100%", textAlign: "left",
                    padding: "10px 12px", background: on ? "rgba(99,102,241,.16)" : "transparent",
                    border: 0, borderTop: i ? "1px solid var(--line)" : undefined,
                    color: "inherit", cursor: lleno ? "not-allowed" : "pointer", opacity: lleno ? 0.5 : 1,
                  }}>
                  <span aria-hidden style={{ width: 18, height: 18, borderRadius: 6, display: "grid", placeItems: "center", fontSize: 11,
                    border: `1px solid ${on ? "var(--violet)" : "var(--glass-border)"}`, background: on ? "var(--violet)" : "transparent", color: "#fff" }}>
                    {on ? "✓" : ""}
                  </span>
                  <span style={{ minWidth: 0, flex: 1 }}>
                    <span style={{ display: "block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: 13 }}>
                      {c.title || "Sin título"}
                    </span>
                    <small style={{ color: "var(--muted2)" }}>{duracion(c)} · score {c.score}</small>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div>
          {elegidos.length === 0 ? (
            <div className="card">
              <EmptyState icon="⚖️" title="Elige clips para comparar" hint="Selecciona hasta 4 en la lista de la izquierda." />
            </div>
          ) : (
            <>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 12 }}>
                <span className="pill">Mejor score: <b>{mejor?.score ?? 0}</b></span>
                <span className="pill">Duración media: <b>{promedio ? fmtTime(promedio) : "—"}</b></span>
                <span className="pill">Elegidos: <b>{elegidos.length}</b></span>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.min(elegidos.length, 2)}, minmax(0, 1fr))`, gap: 12 }}>
                {elegidos.map((c) => {
                  const esMejor = mejor?.id === c.id;
                  return (
                    <div key={c.id} className="card" style={{ position: "relative", borderColor: esMejor ? "rgba(16,185,129,.55)" : undefined }}>
                      {esMejor && (
                        <span className="pill" style={{ position: "absolute", top: 10, right: 10, color: "var(--emerald2)", borderColor: "rgba(16,185,129,.5)" }}>
                          Mejor score
                        </span>
                      )}
                      <div style={{ display: "grid", gridTemplateColumns: "92px 1fr", gap: 12 }}>
                        {portada(c)}
                        <div style={{ minWidth: 0 }}>
                          <b style={{ display: "block", lineHeight: 1.25, marginBottom: 4 }}>{c.title || "Sin título"}</b>
                          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                            <ScoreBadge score={c.score} />
                            <small style={{ color: "var(--muted2)" }}>{duracion(c)}</small>
                          </div>
                          <div style={{ marginTop: 8, display: "flex", gap: 6, flexWrap: "wrap" }}>
                            <span className="pill" style={{ fontSize: 11 }}>{c.publishStatus ? ESTADO[c.publishStatus] ?? c.publishStatus : "Sin publicar"}</span>
                            {c.sizeMb ? <span className="pill" style={{ fontSize: 11 }}>{fmtBytes(c.sizeMb * 1024 * 1024)}</span> : null}
                          </div>
                        </div>
                      </div>

                      <div style={{ marginTop: 10, display: "grid", gap: 4, fontSize: 13 }}>
                        <div><span style={{ color: "var(--muted2)" }}>Formatos: </span>{Object.keys(c.formats || {}).join(", ") || "—"}</div>
                        <div><span style={{ color: "var(--muted2)" }}>Hashtags: </span>{(c.hashtags || []).join(" ") || "—"}</div>
                        {c.reason ? <div><span style={{ color: "var(--muted2)" }}>Por qué: </span>{c.reason}</div> : null}
                      </div>

                      <div style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
                        <button type="button" className="btn sm ghost" onClick={() => setSelected((p) => p.filter((x) => x !== c.id))}>Quitar</button>
                        {c.videoUrl ? <a className="btn sm ghost" href={c.videoUrl} target="_blank" rel="noreferrer">Ver video</a> : null}
                        {c.downloadUrl ? <a className="btn sm ghost" href={c.downloadUrl}>Descargar</a> : null}
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
