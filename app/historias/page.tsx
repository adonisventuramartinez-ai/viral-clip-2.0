"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

const PASOS: Record<string, { pct: number; texto: string }> = {
  queued: { pct: 10, texto: "En cola: esperando al worker..." },
  analyzing: { pct: 30, texto: "Escribiendo guion / preparando escenas..." },
  clipping: { pct: 65, texto: "Generando voz, escenas y subt?tulos..." },
  done: { pct: 100, texto: "Listo. Ya est? en tu biblioteca." },
  error: { pct: 100, texto: "No se pudo crear el video." },
};

const PRESETS = [
  { label: "Pacto oscuro", tema: "Le ofrecieron vivir para siempre a cambio de un trato oscuro", cta: "Comenta PARTE 2 y s?gueme" },
  { label: "Dato curioso", tema: "3 cosas que tu cerebro hace cuando duermes y nadie te explic?", cta: "Guarda esto para verlo despu?s" },
  { label: "4 pasos", tema: "4 pasos para crear un video viral con IA desde cero", cta: "Comenta GU?A y te lo mando" },
];

export default function Historias() {
  const [modo, setModo] = useState<"historia_animada" | "explicativo">("historia_animada");
  const [tema, setTema] = useState("");
  const [guion, setGuion] = useState("");
  const [voice, setVoice] = useState("hombre");
  const [seconds, setSeconds] = useState(30);
  const [cta, setCta] = useState("S?gueme para m?s historias");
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
      } catch { /* retry */ }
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
      else if (!res.ok) setError(data.error ?? "No se pudo encolar el video.");
      else setSourceId(data.source_id);
    } catch {
      setError("No se pudo conectar con el servidor.");
    }
    setBusy(false);
  }

  const paso = PASOS[estado] ?? PASOS.clipping;

  return (
    <div>
      <div className="hero-pro">
        <div className="eyebrow">Formato viral listo para publicar</div>
        <h1>Historias animadas y videos explicativos</h1>
        <p>Genera videos verticales con hook, escenas/pasos, voz, subt?tulos grandes y CTA. Ideal para Reels/TikTok/Shorts.</p>
        <div className="toolbar" style={{marginTop:12}}>
          <span className="badge">9:16</span>
          <span className="badge green">Voz + subt?tulos</span>
          <span className="badge orange">CTA para monetizar</span>
        </div>
      </div>

      <div className="stepper">
        <div className="step"><div className="n">1</div><div className="t">Elige modo</div><div className="d">Historia o explicativo.</div></div>
        <div className="step"><div className="n">2</div><div className="t">Escribe tema</div><div className="d">Usa un hook fuerte.</div></div>
        <div className="step"><div className="n">3</div><div className="t">Genera</div><div className="d">Demo o con IA.</div></div>
        <div className="step"><div className="n">4</div><div className="t">Publica</div><div className="d">Descarga o programa.</div></div>
      </div>

      <div className="cols">
        <form className="card" onSubmit={(e) => { e.preventDefault(); crear(false); }}>
          <h2>Crear video</h2>
          <p className="muted" style={{marginBottom:14, fontSize:14}}>Completa lo b?sico y genera. Si quieres probar r?pido, usa Demo.</p>

          <label>Modo</label>
          <div style={{ display: "flex", gap: 8, marginBottom: 10, flexWrap: "wrap" }}>
            <button type="button" className={modo === "historia_animada" ? "btn primary" : "btn"} onClick={() => setModo("historia_animada")}>Historia animada</button>
            <button type="button" className={modo === "explicativo" ? "btn primary" : "btn"} onClick={() => setModo("explicativo")}>Explicativo (pasos)</button>
          </div>
          <p className="mini" style={{ marginTop: -2, marginBottom: 12 }}>{modo === "explicativo" ? "Hook + pasos numerados + CTA. Ideal para \"4 pasos para...\"." : "Historia con escenas, emoci?n, objetos y CTA final."}</p>

          <label>Presets r?pidos</label>
          <div style={{display:"flex", gap:8, flexWrap:"wrap", marginBottom:14}}>
            {PRESETS.map(p => (
              <button key={p.label} type="button" className="btn sm ghost" onClick={() => { setTema(p.tema); setCta(p.cta); }}>{p.label}</button>
            ))}
          </div>

          <label htmlFor="tema">Tema</label>
          <input id="tema" value={tema} maxLength={300} onChange={(e) => setTema(e.target.value)}
            placeholder={modo === "explicativo" ? "Ej. 4 pasos para crear tu primer short viral" : "Ej. Le ofrecieron vivir para siempre a cambio de un trato..."} />

          <label htmlFor="guion" style={{ marginTop: 14 }}>{modo === "explicativo" ? "Guion/notas (opcional)" : "Guion propio (opcional)"}</label>
          <textarea id="guion" rows={4} value={guion} maxLength={6000} onChange={(e) => setGuion(e.target.value)}
            placeholder={modo === "explicativo" ? "Opcional: escribe los puntos clave." : "Si lo dejas vac?o, la IA escribe el guion con el tema."} />

          <div className="grid2" style={{ marginTop: 14 }}>
            <div>
              <label htmlFor="voice">Voz</label>
              <select id="voice" value={voice} onChange={(e) => setVoice(e.target.value)}>
                <option value="hombre">Hombre (dominicana)</option>
                <option value="mujer">Mujer (dominicana)</option>
              </select>
            </div>
            <div>
              <label htmlFor="seconds">Duraci?n: {seconds} s</label>
              <input id="seconds" type="range" min={15} max={60} step={5} value={seconds} onChange={(e) => setSeconds(Number(e.target.value))} />
            </div>
          </div>

          <label htmlFor="cta" style={{ marginTop: 14 }}>Llamada a la acci?n (CTA)</label>
          <input id="cta" value={cta} maxLength={90} onChange={(e) => setCta(e.target.value)} placeholder="Ej. Comenta PARTE 2 y s?gueme" />

          {apagado && !trabajando && <p className="mini" style={{ color: "#f59e0b", marginTop: 10 }}>El worker est? apagado. Puedes encolar y se procesar? cuando est? activo.</p>}
          {error && <p style={{ color: "var(--red2)", marginTop: 10 }}>{error}</p>}

          <div style={{ display: "flex", gap: 8, marginTop: 16, flexWrap: "wrap" }}>
            <button type="submit" className="btn primary" disabled={trabajando}>{trabajando ? "Creando..." : "Crear con IA"}</button>
            <button type="button" className="btn ghost" disabled={trabajando} onClick={() => crear(true)}>Crear demo</button>
            <Link href="/biblioteca" className="btn ghost">Abrir biblioteca</Link>
          </div>
        </form>

        <div className="card">
          <h2>Estado del video</h2>
          {!sourceId ? (
            <div className="notice">Cuando generes un video ver?s aqu? el progreso en tiempo real.</div>
          ) : (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 10, marginBottom: 8 }}>
                <b>{estado === "done" ? "Completado" : estado === "error" ? "Error" : "Procesando"}</b>
                <span className="pill2">{paso.pct}%</span>
              </div>
              <div style={{ height: 10, background: "rgba(255,255,255,.08)", borderRadius: 999, overflow: "hidden" }}>
                <div style={{ width: `${paso.pct}%`, height: "100%", background: estado === "error" ? "#f43f5e" : "linear-gradient(90deg,#6366f1,#22d3ee)", transition: "width .3s" }} />
              </div>
              <p style={{ marginTop: 10, color: "var(--muted)" }}>{paso.texto}</p>
              {detalle && <p style={{ marginTop: 8, color: "var(--red2)", fontSize: 13 }}>{detalle}</p>}
              {estado === "done" && <Link href="/biblioteca" className="btn primary" style={{ marginTop: 10 }}>Ver en biblioteca</Link>}
            </div>
          )}

          <div style={{ marginTop: 18 }}>
            <h3 style={{ marginBottom: 8 }}>Consejos para que se haga viral</h3>
            <div className="list-clean">
              <div className="rowi"><span>Hook fuerte en 1-2 segundos</span><span className="mini">retenci?n</span></div>
              <div className="rowi"><span>Una idea por escena/paso</span><span className="mini">claridad</span></div>
              <div className="rowi"><span>Subt?tulos grandes y cortos</span><span className="mini">lectura</span></div>
              <div className="rowi"><span>CTA claro (comenta/parte 2)</span><span className="mini">crecimiento</span></div>
              <div className="rowi"><span>Serie en partes</span><span className="mini">monetizaci?n</span></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
