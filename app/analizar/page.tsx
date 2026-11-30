"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

type Moment = {
  start: number; end: number; score: number; title: string; hook: string;
  reason: string; description: string; hashtags: string[];
};
type Analysis = {
  title: string; url: string; duration: number; segments: number; content_type: string;
  clip_seconds: number; moments: Moment[]; rejected: { title: string; score: number; reason: string }[];
  analyzed_at: string;
};
type Item = {
  id: string; title: string | null; url: string | null; status: string; error: string | null;
  created_at: string; analysis: Analysis | null;
};
type Seg = { start_sec: number; end_sec: number; text: string };

const ACTIVE = ["queued", "downloading", "transcribing", "analyzing", "clipping"];
const ST: Record<string, string> = {
  queued: "⏳ En cola", downloading: "⬇️ Descargando", transcribing: "📝 Transcribiendo",
  analyzing: "🧠 Buscando momentos", clipping: "✂️ Preparando", done: "✅ Listo", error: "⚠️ Error",
};

function mmss(s: number) {
  const t = Math.max(0, Math.round(Number(s) || 0));
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), sec = t % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}` : `${m}:${String(sec).padStart(2, "0")}`;
}
const tone = (n: number) => (n >= 80 ? "#12c46b" : n >= 60 ? "#ffb020" : "#ff2d4f");

export default function Analizar() {
  const [items, setItems] = useState<Item[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [segments, setSegments] = useState<Seg[] | null>(null);
  const [err, setErr] = useState("");
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [making, setMaking] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    const r = await fetch("/api/analisis", { cache: "no-store" }).catch(() => null);
    const j = await r?.json().catch(() => ({}));
    if (!r?.ok) { setErr(j?.error ?? "No se pudo conectar"); setLoaded(true); return; }
    setErr("");
    setItems(j.items ?? []);
    setLoaded(true);
  }, []);

  const busy = items.some((i) => ACTIVE.includes(i.status));

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [busy, load]);

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("src");
    if (id) setSel(id);
  }, []);

  const item = useMemo(() => items.find((i) => i.id === sel) ?? items[0] ?? null, [items, sel]);

  useEffect(() => {
    if (!item) { setSegments(null); return; }
    let alive = true;
    setSegments(null);
    fetch(`/api/analisis/${item.id}`, { cache: "no-store" })
      .then((r) => r.json())
      .then((j) => { if (alive) setSegments(j.segments ?? []); })
      .catch(() => { if (alive) setSegments([]); });
    return () => { alive = false; };
  }, [item?.id]);

  async function createClip(m: Moment) {
    if (!item?.url) return;
    setMaking(`${m.start}`);
    setNote(null);
    try {
      const res = await fetch("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind: "vod_url",
          url: item.url,
          range_from: mmss(Math.max(0, m.start - 3)),
          range_to: mmss(m.end + 2),
          clips: 1,
          clip_seconds: 0,
          quality: "1080p",
          layout: "crop",
        }),
      });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) { setNote({ ok: false, text: j.error ?? "No se pudo crear el clip" }); setMaking(null); return; }
      window.location.href = "/biblioteca";
    } catch {
      setNote({ ok: false, text: "No se pudo conectar con el servidor" });
      setMaking(null);
    }
  }

  async function copyTranscript() {
    const txt = (segments ?? []).map((s) => `[${mmss(Number(s.start_sec))}] ${s.text}`).join("\n");
    try {
      await navigator.clipboard.writeText(txt);
      setNote({ ok: true, text: "Transcripción copiada." });
    } catch {
      setNote({ ok: false, text: "No pude copiar. Selecciona el texto y usa Ctrl+C." });
    }
  }

  const moments = useMemo(() => {
    const list = item?.analysis?.moments ?? [];
    return [...list].sort((a, b) => b.score - a.score);
  }, [item]);

  return (
    <>
      <h1>🔎 Analizar video</h1>
      <p className="sub">
        Pega un video de YouTube y la IA te devuelve la transcripción y los momentos que valen la pena, con hook, título y hashtags.
        No se crea ningún clip hasta que tú toques “Crear clip de este momento”.
      </p>

      {err && <div className="banner">{err}</div>}
      {note && <div className={`banner ${note.ok ? "ok" : ""}`} onClick={() => setNote(null)}>{note.text}</div>}

      {loaded && !items.length && !err && (
        <div className="card" style={{ textAlign: "center", padding: 40 }}>
          <div style={{ fontSize: 38 }}>🎬</div>
          <p style={{ color: "var(--muted)", margin: "10px 0 16px" }}>
            Todavía no analizaste ningún video. Ve a Crear, elige YouTube y marca <b>“Solo analizar”</b>.
          </p>
          <Link className="btn" href="/crear">Analizar un video</Link>
        </div>
      )}

      {!!items.length && (
        <div style={{ display: "flex", gap: 16, alignItems: "flex-start", flexWrap: "wrap" }}>
          <aside className="card" style={{ flex: "0 1 280px", minWidth: 240, padding: 10, display: "grid", gap: 6 }}>
            <small style={{ color: "var(--muted)", padding: "4px 8px" }}>{items.length} análisis</small>
            {items.map((i) => {
              const on = item?.id === i.id;
              const best = i.analysis?.moments?.reduce((n, m) => Math.max(n, m.score), 0) ?? 0;
              return (
                <button key={i.id} type="button" onClick={() => setSel(i.id)}
                  style={{
                    textAlign: "left", padding: "10px 10px", borderRadius: 10, cursor: "pointer",
                    border: `1px solid ${on ? "var(--cyan)" : "transparent"}`,
                    background: on ? "rgba(0,229,255,.08)" : "transparent", color: "var(--text)",
                  }}>
                  <b style={{ display: "block", fontSize: 13, lineHeight: 1.25 }}>{i.title || i.url || "Video"}</b>
                  <small style={{ color: "var(--muted)", display: "block", marginTop: 4 }}>
                    {ST[i.status] ?? i.status}
                    {i.analysis ? ` · ${i.analysis.moments.length} momentos` : ""}
                    {best ? ` · mejor ${best}%` : ""}
                  </small>
                </button>
              );
            })}
          </aside>

          <section style={{ flex: "1 1 480px", minWidth: 300, display: "grid", gap: 12 }}>
            {!item && <div className="card">Selecciona un análisis.</div>}

            {item && (
              <div className="card">
                <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                  <div style={{ minWidth: 220 }}>
                    <h3 style={{ margin: 0, fontSize: 17 }}>{item.title || "Video"}</h3>
                    <small style={{ color: "var(--muted)" }}>
                      {ST[item.status] ?? item.status}
                      {item.analysis ? ` · ${mmss(item.analysis.duration)} de video · ${item.analysis.segments} frases` : ""}
                    </small>
                  </div>
                  {item.analysis && (
                    <small style={{ color: "var(--muted)" }}>
                      Analizado {new Date(item.analysis.analyzed_at).toLocaleString()}
                    </small>
                  )}
                </div>
                {item.error && <div className="banner" style={{ marginTop: 12 }}>{item.error}</div>}
                {!item.analysis && ACTIVE.includes(item.status) && (
                  <p style={{ color: "var(--muted)", margin: "12px 0 0" }}>
                    {item.status === "transcribing" ? "Transcribiendo…" : item.status === "analyzing" ? "La IA está buscando los momentos…" : "Preparando el video…"}
                    {" "}Puede tardar varios minutos. La página se actualiza sola.
                  </p>
                )}
                {!item.analysis && item.status !== "error" && !ACTIVE.includes(item.status) && (
                  <p style={{ color: "var(--muted)", margin: "12px 0 0" }}>No hay reporte todavía. Vuelve a analizar el video.</p>
                )}
              </div>
            )}

            {item?.analysis && (
              <>
                <div className="card" style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
                  <div><small style={{ color: "var(--muted)" }}>Momentos</small><div style={{ fontSize: 22, fontWeight: 800 }}>{moments.length}</div></div>
                  <div><small style={{ color: "var(--muted)" }}>Mejor puntaje</small><div style={{ fontSize: 22, fontWeight: 800, color: tone(moments[0]?.score ?? 0) }}>{moments[0]?.score ?? 0}%</div></div>
                  <div><small style={{ color: "var(--muted)" }}>Duración</small><div style={{ fontSize: 22, fontWeight: 800 }}>{mmss(item.analysis.duration)}</div></div>
                  <div><small style={{ color: "var(--muted)" }}>Tipo</small><div style={{ fontSize: 15, fontWeight: 700, marginTop: 6 }}>{item.analysis.content_type ?? "General"}</div></div>
                </div>

                {moments.map((m, idx) => (
                  <div key={`${m.start}-${idx}`} className="card">
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "flex-start", flexWrap: "wrap" }}>
                      <div style={{ minWidth: 220, flex: 1 }}>
                        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                          <span style={{ background: tone(m.score), color: "#000", borderRadius: 6, padding: "2px 8px", fontSize: 12, fontWeight: 800 }}>{m.score}%</span>
                          <small style={{ color: "var(--muted)" }}>{mmss(m.start)} – {mmss(m.end)}</small>
                        </div>
                        <b style={{ display: "block", fontSize: 16, marginTop: 6 }}>{m.title}</b>
                        {m.hook && <div style={{ color: "var(--cyan)", fontSize: 13, marginTop: 4 }}>“{m.hook}”</div>}
                        {m.reason && <small style={{ display: "block", color: "var(--muted)", marginTop: 6 }}>{m.reason}</small>}
                      </div>
                      <button className="btn sm" disabled={!!making} onClick={() => createClip(m)}>
                        {making === `${m.start}` ? "Enviando…" : "✂ Crear clip"}
                      </button>
                    </div>
                    {!!m.hashtags?.length && (
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 10 }}>
                        {m.hashtags.map((h) => (
                          <span key={h} className="pill ghost" style={{ fontSize: 11 }}>{h}</span>
                        ))}
                      </div>
                    )}
                    {m.description && <small style={{ display: "block", color: "var(--muted)", marginTop: 8 }}>{m.description}</small>}
                  </div>
                ))}

                {!!item.analysis.rejected?.length && (
                  <details className="card">
                    <summary style={{ cursor: "pointer" }}>Por qué no entraron otros {item.analysis.rejected.length} momentos</summary>
                    <div style={{ display: "grid", gap: 6, marginTop: 10 }}>
                      {item.analysis.rejected.map((r, i) => (
                        <small key={i} style={{ color: "var(--muted)" }}>
                          <b style={{ color: "var(--text)" }}>{r.title}</b> · {r.score}% · {r.reason}
                        </small>
                      ))}
                    </div>
                  </details>
                )}
              </>
            )}

            {item && (
              <details className="card">
                <summary style={{ cursor: "pointer", display: "flex", justifyContent: "space-between", gap: 10 }}>
                  <span>📝 Transcripción con tiempos</span>
                  <button type="button" className="btn sm ghost" onClick={(e) => { e.preventDefault(); copyTranscript(); }}>Copiar</button>
                </summary>
                <div style={{ maxHeight: 420, overflow: "auto", marginTop: 10, display: "grid", gap: 6 }}>
                  {segments === null && <small style={{ color: "var(--muted)" }}>Cargando transcripción…</small>}
                  {segments?.length === 0 && <small style={{ color: "var(--muted)" }}>Todavía no hay transcripción para este video.</small>}
                  {segments?.map((s, i) => (
                    <div key={i} style={{ display: "flex", gap: 10, fontSize: 13, lineHeight: 1.45 }}>
                      <span style={{ color: "var(--cyan)", minWidth: 46, flexShrink: 0 }}>{mmss(Number(s.start_sec))}</span>
                      <span>{s.text}</span>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </section>
        </div>
      )}
    </>
  );
}
