"use client";
import { useCallback, useEffect, useState } from "react";

type Patron = { id: number; patron: string; tipo: "texto" | "url"; nota: string | null; creado_en: string };
type Marcado = { id: string; title: string | null; copyright: { motivos?: { patron: string; tipo: string; nota?: string }[] }; created_at: string };

export default function Derechos() {
  const [items, setItems] = useState<Patron[] | null>(null);
  const [clips, setClips] = useState<Marcado[]>([]);
  const [patron, setPatron] = useState("");
  const [tipo, setTipo] = useState<"texto" | "url">("texto");
  const [nota, setNota] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await fetch("/api/derechos", { cache: "no-store" });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo cargar");
      setItems(j.items ?? []);
      setClips(j.clips ?? []);
    } catch (e: any) {
      setErr(e?.message || "Error de conexión");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      const r = await fetch("/api/derechos", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ patron, tipo, nota }) });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo guardar");
      setPatron(""); setNota(""); setMsg("Agregado a la lista");
      await load();
    } catch (e: any) {
      setErr(e?.message || "Error");
    }
  }

  async function del(id: number) {
    await fetch(`/api/derechos?id=${id}`, { method: "DELETE" });
    await load();
  }

  return (
    <div className="page">
      <h1>Derechos de autor</h1>
      <p className="sub">Una lista propia de canales, URLs o frases que no quieres publicar. Si un clip coincide, queda marcado para que lo revises antes de publicarlo.</p>
      {err && <div className="banner">{err}</div>}
      {msg && <div className="banner ok">{msg}</div>}

      <form className="card" onSubmit={add} style={{ marginBottom: 18 }}>
        <div className="row">
          <div style={{ gridColumn: "span 2" }}><label>Patrón</label><input value={patron} onChange={(e) => setPatron(e.target.value)} placeholder="Ej: nombre del canal, youtube.com/watch?v=…, frase exacta" required minLength={3} /></div>
          <div><label>Tipo</label>
            <select value={tipo} onChange={(e) => setTipo(e.target.value as "texto" | "url")}><option value="texto">Texto</option><option value="url">URL</option></select>
          </div>
        </div>
        <div style={{ marginTop: 12 }}><label>Nota</label><input value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Por qué no se puede usar" /></div>
        <button className="btn" type="submit" style={{ marginTop: 14 }}>Agregar a la lista</button>
      </form>

      <h2>Lista ({items?.length ?? 0})</h2>
      {!items && <p>Cargando…</p>}
      {items?.length === 0 && <div className="card" style={{ color: "var(--muted)" }}>La lista está vacía.</div>}
      <div className="grid2">
        {(items ?? []).map((p) => (
          <div className="card" key={p.id}>
            <b style={{ wordBreak: "break-word" }}>{p.patron}</b>
            <div style={{ display: "flex", gap: 6, margin: "8px 0", flexWrap: "wrap" }}>
              <span className="pill ghost">{p.tipo}</span>
              {p.nota && <span className="pill ghost">{p.nota}</span>}
            </div>
            <button className="btn ghost sm" onClick={() => del(p.id)}>Quitar</button>
          </div>
        ))}
      </div>

      <h2 style={{ marginTop: 28 }}>Clips marcados ({clips.length})</h2>
      {clips.length === 0 && <div className="card" style={{ color: "var(--muted)" }}>Ningún clip reciente coincide con la lista. Los clips de directo marcados quedan en revisión.</div>}
      <div className="grid2">
        {clips.map((c) => (
          <div className="card red" key={c.id}>
            <b>{c.title || "Clip sin título"}</b>
            <ul style={{ margin: "8px 0 0", paddingLeft: 18, color: "var(--muted)" }}>
              {(c.copyright?.motivos ?? []).map((m, idx) => <li key={idx}>{m.patron}{m.nota ? ` — ${m.nota}` : ""}</li>)}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
}
