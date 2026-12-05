"use client";
import { useCallback, useEffect, useState } from "react";

type Campana = {
  id: string; nombre: string; serie: string | null; plataforma: string | null; objetivo: string | null;
  notas: string | null; estado: "activa" | "pausada" | "terminada"; created_at: string; clips: number;
};

const VACIA = { nombre: "", serie: "", plataforma: "facebook", objetivo: "", notas: "" };

export default function Campanas() {
  const [items, setItems] = useState<Campana[] | null>(null);
  const [form, setForm] = useState(VACIA);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await fetch("/api/campanas", { cache: "no-store" });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo cargar");
      setItems(j.items ?? []);
    } catch (e: any) {
      setErr(e?.message || "Error de conexión");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const set = (k: keyof typeof VACIA, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function crear(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(""); setMsg("");
    try {
      const r = await fetch("/api/campanas", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "crear", ...form }) });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "No se pudo crear");
      setForm(VACIA);
      setMsg("Campaña creada");
      await load();
    } catch (e: any) {
      setErr(e?.message || "Error");
    } finally { setBusy(false); }
  }

  async function cambiar(id: string, estado: Campana["estado"]) {
    await fetch("/api/campanas", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "estado", id, estado }) });
    await load();
  }

  return (
    <div className="page">
      <h1>Campañas y series</h1>
      <p className="sub">Agrupa clips por programa, temporada o tema para compararlos entre sí y no perder el hilo.</p>
      {err && <div className="banner">{err}</div>}
      {msg && <div className="banner ok">{msg}</div>}

      <form className="card" onSubmit={crear} style={{ marginBottom: 18 }}>
        <div className="row">
          <div><label>Nombre *</label><input value={form.nombre} onChange={(e) => set("nombre", e.target.value)} placeholder="Ej: Alofoke temporada 3" required /></div>
          <div><label>Serie</label><input value={form.serie} onChange={(e) => set("serie", e.target.value)} placeholder="Ej: La Casa de Alofoke" /></div>
          <div><label>Plataforma</label>
            <select value={form.plataforma} onChange={(e) => set("plataforma", e.target.value)}>
              <option value="facebook">Facebook</option><option value="instagram">Instagram</option><option value="youtube">YouTube</option><option value="tiktok">TikTok</option><option value="mixto">Mixto</option>
            </select>
          </div>
        </div>
        <div className="row" style={{ marginTop: 12 }}>
          <div><label>Objetivo</label><input value={form.objetivo} onChange={(e) => set("objetivo", e.target.value)} placeholder="Ej: 20 clips en 30 días" /></div>
          <div style={{ gridColumn: "span 2" }}><label>Notas</label><input value={form.notas} onChange={(e) => set("notas", e.target.value)} placeholder="Tono, referencias, qué evitar…" /></div>
        </div>
        <button className="btn" type="submit" disabled={busy} style={{ marginTop: 14 }}>{busy ? "Creando…" : "Crear campaña"}</button>
      </form>

      {!items && <p>Cargando…</p>}
      {items?.length === 0 && <div className="card" style={{ color: "var(--muted)" }}>Todavía no hay campañas. Crea la primera arriba.</div>}
      <div className="grid3">
        {(items ?? []).map((c) => (
          <div className="card" key={c.id}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "start" }}>
              <b style={{ fontSize: 17 }}>{c.nombre}</b>
              <span className={`pill ${c.estado === "activa" ? "green" : "ghost"}`}>{c.estado}</span>
            </div>
            {c.serie && <div style={{ color: "var(--muted)", marginTop: 4 }}>{c.serie}</div>}
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", margin: "10px 0" }}>
              {c.plataforma && <span className="pill ghost">{c.plataforma}</span>}
              <span className="pill ghost">{c.clips} clip{c.clips === 1 ? "" : "s"}</span>
            </div>
            {c.objetivo && <p style={{ margin: "0 0 6px" }}>{c.objetivo}</p>}
            {c.notas && <p style={{ color: "var(--muted)", margin: 0 }}>{c.notas}</p>}
            <div style={{ display: "flex", gap: 8, marginTop: 12, flexWrap: "wrap" }}>
              {c.estado !== "activa" && <button className="btn ghost sm" onClick={() => cambiar(c.id, "activa")}>Activar</button>}
              {c.estado === "activa" && <button className="btn ghost sm" onClick={() => cambiar(c.id, "pausada")}>Pausar</button>}
              {c.estado !== "terminada" && <button className="btn ghost sm" onClick={() => cambiar(c.id, "terminada")}>Terminar</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
