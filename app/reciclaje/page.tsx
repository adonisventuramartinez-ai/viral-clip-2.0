"use client";
import { useCallback, useEffect, useState } from "react";

type Item = { clipId: string; title: string; views: number; engagement: number; motivo: string; score: number | null };

export default function Reciclaje() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState("");
  const [meta, setMeta] = useState<{ days: number; minViews: number } | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await fetch("/api/reciclaje", { cache: "no-store" });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo cargar");
      setItems(j.items ?? []);
      setMeta({ days: j.days ?? 7, minViews: j.minViews ?? 200 });
    } catch (e: any) {
      setErr(e?.message || "Error de conexión");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function reciclar(clipId: string) {
    setBusy(clipId); setErr(""); setMsg("");
    try {
      const r = await fetch("/api/reciclaje", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clip_id: clipId }) });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo reciclar");
      setMsg(`Encolado con el gancho: “${j.hook}”`);
      setItems((prev) => (prev ?? []).filter((i) => i.clipId !== clipId));
    } catch (e: any) {
      setErr(e?.message || "Error");
    } finally { setBusy(""); }
  }

  return (
    <div className="page">
      <h1>Reciclaje inteligente</h1>
      <p className="sub">
        Clips viejos que ya funcionaron y pueden volver a salir con otro gancho. Se crea un clip nuevo: el original queda intacto.
        {meta && <> Buscando clips de más de {meta.days} días con al menos {meta.minViews.toLocaleString("es")} vistas.</>}
      </p>
      {err && <div className="banner">{err}</div>}
      {msg && <div className="banner ok">{msg}</div>}
      {!items && <p>Cargando…</p>}
      {items?.length === 0 && <div className="card" style={{ color: "var(--muted)" }}>Nada para reciclar todavía. Vuelve cuando los clips tengan vistas.</div>}
      <div className="grid2">
        {(items ?? []).map((i) => (
          <div className="card" key={i.clipId}>
            <b style={{ fontSize: 17 }}>{i.title || "Clip sin título"}</b>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", margin: "10px 0" }}>
              <span className="pill green">{i.views.toLocaleString("es")} vistas</span>
              {i.score != null && <span className="pill ghost">score {i.score}</span>}
              <span className="pill ghost">interacción {i.engagement.toLocaleString("es")}</span>
            </div>
            <p style={{ color: "var(--muted)", margin: "0 0 12px" }}>{i.motivo}</p>
            <button className="btn sm" disabled={busy === i.clipId} onClick={() => reciclar(i.clipId)}>
              {busy === i.clipId ? "Encolando…" : "Reciclar con otro gancho"}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
