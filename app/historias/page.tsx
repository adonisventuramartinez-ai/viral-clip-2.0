"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

const PASOS: Record<string, { pct: number; texto: string }> = {
  queued: { pct: 10, texto: "En cola: esperando al worker…" },
  analyzing: { pct: 30, texto: "Escribiendo el guion…" },
  clipping: { pct: 65, texto: "Generando voz, escenas y subtítulos…" },
  done: { pct: 100, texto: "¡Lista! Ya está en tu biblioteca." },
  error: { pct: 100, texto: "No se pudo crear la historia." },
};

export default function Historias() {
  const [modo, setModo] = useState<"historia_animada" | "explicativo">("historia_animada");
  const [tema, setTema] = useState("");
  const [guion, setGuion] = useState("");
  const [voice, setVoice] = useState("hombre");
  const [seconds, setSeconds] = useState(30);
  const [cta, setCta] = useState("Sígueme para más historias");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sourceId, setSourceId] = useState<string | null>(null);
  const [estado, setEstado] = useState("queued");
  const [detalle, setDetalle] = useState("");
  const [apagado, setApagado] = useState(false);

  const terminado = estado === "done" || estado === "error";
  const trabajando = busy || (!!sourceId && !terminado);

  useEffect(() => {
    if (!sourceId || terminado) return;
    const revisar = async () => {
      try {
        const res = await fetch("/api/clips", { cache: "no-store" });
        const data = await res.json();
        const src = (data.sources ?? []).find((s: { id: string }) => s.id === sourceId);
        if (src) { setEstado(src.status); setDetalle(src.error ?? ""); }
        setApagado(data.worker === false || data.worker?.online === false);
      } catch { /* se reintenta en la próxima vuelta */ }
    };
    revisar();
    const t = setInterval(revisar, 4000);
    return () => clearInterval(t);
  }, [sourceId, terminado]);

  async function crear(demo: boolean) {
    if (!demo && tema.trim().length < 4 && (modo === "explicativo" || guion.trim().length < 20)) {
      setError(modo === "explicativo" ? "Escribe el tema del video explicativo." : "Escribe el tema (o pega un guion) para crear con IA.");
      return;
    }
    setBusy(true); setError(""); setSourceId(null); setEstado("queued"); setDetalle("");
    try {
      const res = await fetch("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: modo, tema, guion, voice, seconds, cta, demo, steps: 4 }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.demo) setError(data.message);
      else if (!res.ok) setError(data.error ?? "No se pudo encolar la historia.");
      else setSourceId(data.source_id);
    } catch {
      setError("No se pudo conectar con el servidor.");
    }
    setBusy(false);
  }

  const paso = PASOS[estado] ?? PASOS.clipping;

  return (
    <>
      <h1>Historias y videos explicativos</h1>
      <p className="sub">
        Crea historias animadas o videos explicativos virales (gancho + pasos + CTA) con voz y subt?tulos. Vertical 1080x1920.
      </p>

      <form className="card" style={{ maxWidth: 720 }} onSubmit={(e) => { e.preventDefault(); crear(false); }}>
        <label>Modo</label>
        <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
          <button type="button" className={modo === "historia_animada" ? "btn btn-primary" : "btn"} onClick={() => setModo("historia_animada")}>Historia animada</button>
          <button type="button" className={modo === "explicativo" ? "btn btn-primary" : "btn"} onClick={() => setModo("explicativo")}>Explicativo (pasos)</button>
        </div>
        <p className="hint" style={{ marginTop: -8, marginBottom: 12 }}>{modo === "explicativo" ? "Hook + pasos numerados + CTA. Ideal para reels tipo '4 pasos para...'." : "Historia con escenas, emoci?n, objetos y CTA final."}</p>
        <label htmlFor="tema">Tema</label>
        <input id="tema" value={tema} maxLength={300} onChange={(e) => setTema(e.target.value)}
          placeholder={modo === "explicativo" ? "Ej. 4 pasos para crear tu primer short viral" : "Ej. Le ofrecieron vivir para siempre a cambio de un trato..."} />

        <label htmlFor="guion" style={{ marginTop: 16 }}>Guion propio (opcional)</label>
        <textarea id="guion" rows={4} value={guion} maxLength={6000} onChange={(e) => setGuion(e.target.value)}
          placeholder="Texto normal o JSON con scenes. Si lo dejas vacío, la IA escribe el guion con el tema." />

        <div className="row" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 16 }}>
          <div>
            <label htmlFor="voice">Voz</label>
            <select id="voice" value={voice} onChange={(e) => setVoice(e.target.value)}>
              <option value="hombre">Hombre · dominicana (Emilio)</option>
              <option value="mujer">Mujer · dominicana (Ramona)</option>
            </select>
          </div>
          <div>
            <label htmlFor="seconds">Duración aproximada</label>
            <select id="seconds" value={seconds} onChange={(e) => setSeconds(Number(e.target.value))}>
              {[15, 30, 45, 60].map((s) => <option key={s} value={s}>{s} s</option>)}
            </select>
          </div>
        </div>

        <label htmlFor="cta" style={{ marginTop: 16 }}>Llamada a la acción (final)</label>
        <input id="cta" value={cta} maxLength={90} onChange={(e) => setCta(e.target.value)} />

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 18 }}>
          <button className="btn" disabled={trabajando}>Crear con IA</button>
          <button type="button" className="btn ghost" disabled={trabajando} onClick={() => crear(true)}>Crear demo</button>
        </div>
        <small style={{ display: "block", color: "var(--muted)", marginTop: 8 }}>
          La demo usa un guion fijo de unos 15 s: sirve para probar sin gastar IA.
        </small>
        {error && <div className="banner" role="alert" style={{ marginTop: 14, marginBottom: 0 }}>{error}</div>}
      </form>

      {sourceId && (
        <div className="card" style={{ maxWidth: 720, marginTop: 16 }} aria-live="polite">
          <b>{paso.texto}</b>
          <div role="progressbar" aria-valuenow={paso.pct} aria-valuemin={0} aria-valuemax={100}
            style={{ height: 10, borderRadius: 6, background: "var(--line)", margin: "12px 0", overflow: "hidden" }}>
            <div style={{ width: `${paso.pct}%`, height: "100%", transition: "width .6s ease",
              background: estado === "error" ? "var(--red)" : "var(--grad)" }} />
          </div>
          {detalle && <p style={{ color: "var(--muted)", fontSize: 13 }}>{detalle}</p>}
          {apagado && !terminado && <p style={{ color: "var(--orange)", fontSize: 13 }}>El worker parece apagado. Enciéndelo para que procese la historia.</p>}
          <Link className="btn ghost sm" href="/biblioteca">Ir a la biblioteca</Link>
        </div>
      )}
    </>
  );
}
