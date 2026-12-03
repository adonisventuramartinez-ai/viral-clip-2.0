"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import CopyButton from "@/components/CopyButton";
import { downloadCSV, toCSV } from "@/lib/csv";
import {
  FIJOS,
  TEMAS,
  buildCaption,
  estimateScore,
  guionFor,
  ideasFor,
  limpiarTags,
  planSemanal,
  temaDe,
  titulosFor,
  type IdeaFormato,
} from "@/lib/viralKit";

const FORMATOS: { id: IdeaFormato; label: string; emoji: string }[] = [
  { id: "misterio", label: "Misterio", emoji: "🕯️" },
  { id: "historia", label: "Historia", emoji: "📜" },
  { id: "ciencia", label: "Ciencia", emoji: "🔬" },
  { id: "dinero", label: "Dinero", emoji: "💵" },
  { id: "3d", label: "3D", emoji: "🧊" },
  { id: "cine", label: "Cine IA", emoji: "🎬" },
];

const CHECKLIST = [
  "El gancho se entiende sin contexto en los primeros 2 s",
  "El clip dura entre 18 y 45 s",
  "Hay subtítulos y se leen en vertical",
  "La frase final invita a comentar o a la parte 2",
  "Caption con hashtags fijos y del tema (sin #fyp ni #shorts)",
  "Miniatura probada en tamaño pequeño",
  "Publicado con MONEY TOOLS, nunca con Publicador Múltiple",
];

function Slider({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) {
  return (
    <label style={{ display: "block", marginTop: 10 }}>
      <span style={{ display: "flex", justifyContent: "space-between", fontSize: 13, color: "var(--muted)" }}>
        <span>{label}</span>
        <b style={{ color: "var(--text)" }}>{value}</b>
      </span>
      <input type="range" min={0} max={100} value={value} onChange={(e) => onChange(Number(e.target.value))}
        style={{ width: "100%", marginTop: 4 }} />
    </label>
  );
}

export default function LaboratorioPage() {
  // Caption
  const [frase, setFrase] = useState("");
  const [temaTexto, setTemaTexto] = useState("");
  const [monchy, setMonchy] = useState(false);
  const [cadena, setCadena] = useState(false);
  const [extra, setExtra] = useState("");

  // Ideas
  const [formato, setFormato] = useState<IdeaFormato>("misterio");
  const [temaIdea, setTemaIdea] = useState("");

  // Score
  const [seconds, setSeconds] = useState(30);
  const [hook, setHook] = useState(70);
  const [claridad, setClaridad] = useState(70);
  const [emocion, setEmocion] = useState(70);
  const [cierre, setCierre] = useState(60);
  const [hechos, setHechos] = useState<Record<string, boolean>>({});

  // Plan semanal
  const [planFormatos, setPlanFormatos] = useState<IdeaFormato[]>(["misterio", "ciencia", "dinero", "3d"]);
  const [planPorDia, setPlanPorDia] = useState(2);
  const [planHora, setPlanHora] = useState("19:00");

  // El checklist sobrevive a recargas (solo en este navegador).
  useEffect(() => {
    try {
      const raw = localStorage.getItem("cf_lab_checklist");
      if (raw) setHechos(JSON.parse(raw) as Record<string, boolean>);
    } catch { /* sin localStorage: seguimos en memoria */ }
  }, []);
  useEffect(() => {
    try { localStorage.setItem("cf_lab_checklist", JSON.stringify(hechos)); } catch { /* nada */ }
  }, [hechos]);

  const caption = useMemo(
    () => buildCaption({ frase, tema: temaTexto, monchy, cadena, extra }),
    [frase, temaTexto, monchy, cadena, extra]
  );
  const temaDetectado = useMemo(() => temaDe(temaTexto || frase), [temaTexto, frase]);
  const ideas = useMemo(() => ideasFor(formato, temaIdea || temaTexto), [formato, temaIdea, temaTexto]);
  const titulos = useMemo(() => titulosFor(temaIdea || temaTexto), [temaIdea, temaTexto]);
  const guion = useMemo(() => guionFor(formato, temaIdea || temaTexto), [formato, temaIdea, temaTexto]);
  const guionTexto = useMemo(
    () => [guion.gancho, "", ...guion.desarrollo.map((d, i) => `${i + 1}. ${d}`), "", guion.cierre, "", guion.cta].join("\n"),
    [guion]
  );
  const score = useMemo(
    () => estimateScore({ seconds, hook, claridad, emocion, cierre }),
    [seconds, hook, claridad, emocion, cierre]
  );
  const hechosOk = CHECKLIST.filter((c) => hechos[c]).length;
  const color = score.score >= 75 ? "var(--emerald2)" : score.score >= 55 ? "var(--orange)" : "var(--red2)";
  const plan = useMemo(
    () => planSemanal({ formatos: planFormatos, tema: temaIdea || temaTexto, porDia: planPorDia, hora: planHora }),
    [planFormatos, temaIdea, temaTexto, planPorDia, planHora]
  );
  const planCsv = useMemo(
    () => toCSV(plan.map((p) => ({ dia: p.dia, fecha: p.fecha, hora: p.hora, formato: p.formato, idea: p.idea }))),
    [plan]
  );
  function alternarFormato(f: IdeaFormato) {
    setPlanFormatos((prev) => prev.includes(f) ? prev.filter((x) => x !== f) : [...prev, f]);
  }

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Laboratorio viral</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Captions, ideas de gancho y score antes de publicar. Todo local, sin gastar tokens.
          </p>
        </div>
        <CopyButton text={() => caption} label="Copiar caption" />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 14, marginTop: 18 }}>
        {/* CAPTION */}
        <div className="card">
          <b>Caption del directo</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
            Frase corta con sentido + hashtags fijos + tema. Nunca #fyp, #viral ni #shorts.
          </p>

          <label style={{ display: "block", marginTop: 12 }}>
            <span style={{ fontSize: 13, color: "var(--muted)" }}>Frase</span>
            <input value={frase} onChange={(e) => setFrase(e.target.value)}
              placeholder="Ej: Lo que nadie te contó del último directo" style={{ marginTop: 4 }} />
          </label>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 12 }}>
            <label style={{ flex: 1, minWidth: 150 }}>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Tema</span>
              <select value={temaTexto} onChange={(e) => setTemaTexto(e.target.value)} style={{ marginTop: 4, width: "100%" }}>
                <option value="">Detectar solo</option>
                {TEMAS.map((t) => <option key={t.id} value={t.id}>{t.emoji} {t.label}</option>)}
              </select>
            </label>
            <label style={{ flex: 1, minWidth: 150 }}>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Hashtags extra</span>
              <input value={extra} onChange={(e) => setExtra(e.target.value)}
                placeholder="reaccion, tiktok" style={{ marginTop: 4, width: "100%" }} />
            </label>
          </div>

          <div style={{ display: "flex", gap: 16, marginTop: 12, flexWrap: "wrap" }}>
            <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 13 }}>
              <input type="checkbox" checked={monchy} onChange={(e) => setMonchy(e.target.checked)} /> Monchy
            </label>
            <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 13 }}>
              <input type="checkbox" checked={cadena} onChange={(e) => setCadena(e.target.checked)} /> Cadena
            </label>
            <span style={{ fontSize: 12, color: "var(--muted2)" }}>tema: {temaDetectado.emoji} {temaDetectado.label}</span>
          </div>

          <div className="card" style={{ marginTop: 14, background: "rgba(0,0,0,.25)", whiteSpace: "pre-wrap", fontSize: 14 }}>
            {caption || <span style={{ color: "var(--muted2)" }}>Escribe una frase para ver el caption final…</span>}
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
            <CopyButton text={() => caption} label="Copiar" className="btn sm" />
            <CopyButton text={() => limpiarTags([...FIJOS, ...temaDetectado.tags]).join(" ")} label="Solo hashtags" />
          </div>
        </div>

        {/* SCORE */}
        <div className="card">
          <b>Score antes de publicar</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
            Estimación honesta: no promete viralidad, avisa de lo que suele frenar un clip.
          </p>
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 12 }}>
            <div style={{ width: 86, height: 86, borderRadius: 43, display: "grid", placeItems: "center",
              border: `6px solid ${color}`, color, fontWeight: 800, fontSize: 26 }}>{score.score}</div>
            <div>
              <div style={{ fontSize: 13, color: "var(--muted)" }}>Duración</div>
              <input type="number" min={1} value={seconds}
                onChange={(e) => setSeconds(Number(e.target.value))} style={{ width: 90, marginTop: 4 }} />
              <div style={{ fontSize: 12, color: "var(--muted2)", marginTop: 4 }}>factor {score.durFactor.toFixed(2)}</div>
            </div>
          </div>
          <Slider label="Gancho" value={hook} onChange={setHook} />
          <Slider label="Claridad" value={claridad} onChange={setClaridad} />
          <Slider label="Emoción" value={emocion} onChange={setEmocion} />
          <Slider label="Cierre" value={cierre} onChange={setCierre} />
          <ul style={{ margin: "12px 0 0", paddingLeft: 18, color: "var(--muted)", fontSize: 13 }}>
            {score.tips.map((t) => <li key={t} style={{ marginTop: 4 }}>{t}</li>)}
          </ul>
        </div>
      </div>

      {/* IDEAS */}
      <div className="card" style={{ marginTop: 14 }}>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end", justifyContent: "space-between" }}>
          <div>
            <b>Ideas de gancho</b>
            <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>8 arranques por formato; copia el que te sirva y ajústalo.</p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <input value={temaIdea} onChange={(e) => setTemaIdea(e.target.value)}
              placeholder="tema: ej. un faro abandonado" style={{ minWidth: 200 }} />
            <select value={formato} onChange={(e) => setFormato(e.target.value as IdeaFormato)}>
              {FORMATOS.map((f) => <option key={f.id} value={f.id}>{f.emoji} {f.label}</option>)}
            </select>
          </div>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 10, marginTop: 14 }}>
          {ideas.map((idea, i) => (
            <div key={`${i}-${idea}`} className="card" style={{ padding: 12, fontSize: 14 }}>
              <p style={{ margin: "0 0 8px" }}>{idea}</p>
              <CopyButton text={idea} label="Copiar idea" />
            </div>
          ))}
        </div>
      </div>

      {/* TITULOS Y GUION */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 14, marginTop: 14 }}>
        <div className="card">
          <b>Títulos para el mismo tema</b>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
            Ocho formas de decir lo mismo; cambia una palabra y prueba cuál retiene mejor.
          </p>
          <div style={{ display: "grid", gap: 6, marginTop: 10 }}>
            {titulos.map((t) => (
              <div key={t} style={{ display: "flex", gap: 8, alignItems: "center", justifyContent: "space-between" }}>
                <span style={{ fontSize: 14 }}>{t}</span>
                <CopyButton text={t} label="Copiar" />
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", gap: 8, alignItems: "center", justifyContent: "space-between", flexWrap: "wrap" }}>
            <b>Guion en 3 actos</b>
            <CopyButton text={() => guionTexto} label="Copiar guion" className="btn sm" />
          </div>
          <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
            Gancho, desarrollo y cierre para el formato elegido. Ajústalo a tu voz.
          </p>
          <div className="card" style={{ marginTop: 10, background: "rgba(0,0,0,.25)", whiteSpace: "pre-wrap", fontSize: 14 }}>
            {guionTexto}
          </div>
        </div>
      </div>

      {/* CHECKLIST */}
      <div className="card" style={{ marginTop: 14 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
          <b>Checklist de publicación</b>
          <span style={{ fontSize: 13, color: hechosOk === CHECKLIST.length ? "var(--emerald2)" : "var(--muted)" }}>
            {hechosOk}/{CHECKLIST.length} listo
          </span>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 8, marginTop: 12 }}>
          {CHECKLIST.map((c) => (
            <label key={c} style={{ display: "flex", gap: 8, alignItems: "flex-start", fontSize: 13,
              padding: "8px 10px", borderRadius: 10, border: "1px solid var(--line)" }}>
              <input type="checkbox" checked={!!hechos[c]} onChange={(e) => setHechos((h) => ({ ...h, [c]: e.target.checked }))}
                style={{ marginTop: 2 }} />
              <span style={{ color: hechos[c] ? "var(--muted2)" : "var(--text)", textDecoration: hechos[c] ? "line-through" : "none" }}>{c}</span>
            </label>
          ))}
        </div>
      </div>

      {/* PLAN SEMANAL */}
      <div className="card" style={{ marginTop: 14 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <b>Plan de 7 días</b>
            <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
              Reparte formatos y saca una idea por hueco. No publica: solo deja el trabajo ordenado.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <label style={{ fontSize: 13, color: "var(--muted)" }}>
              por día{" "}
              <select value={planPorDia} onChange={(e) => setPlanPorDia(Number(e.target.value))} style={{ width: 70 }}>
                <option value={1}>1</option>
                <option value={2}>2</option>
                <option value={3}>3</option>
              </select>
            </label>
            <label style={{ fontSize: 13, color: "var(--muted)" }}>
              hora{" "}
              <input value={planHora} onChange={(e) => setPlanHora(e.target.value)} placeholder="19:00" style={{ width: 86 }} />
            </label>
            <button type="button" className="btn sm" onClick={() => downloadCSV("plan-semanal", planCsv)}>Descargar CSV</button>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
          {FORMATOS.map((f) => {
            const on = planFormatos.includes(f.id);
            return (
              <button key={f.id} type="button" onClick={() => alternarFormato(f.id)}
                className={`btn sm ${on ? "" : "ghost"}`} aria-pressed={on}
                title={on ? "Quitar del plan" : "Añadir al plan"}>
                {f.emoji} {f.label}
              </button>
            );
          })}
        </div>

        {plan.length === 0 ? (
          <p style={{ color: "var(--muted2)", fontSize: 13, marginTop: 12 }}>
            Elige al menos un formato para armar la semana.
          </p>
        ) : (
          <div style={{ marginTop: 12, overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ color: "var(--muted2)", textAlign: "left" }}>
                  <th style={{ padding: "6px 8px" }}>Día</th>
                  <th style={{ padding: "6px 8px" }}>Hora</th>
                  <th style={{ padding: "6px 8px" }}>Formato</th>
                  <th style={{ padding: "6px 8px" }}>Idea</th>
                  <th style={{ padding: "6px 8px" }} />
                </tr>
              </thead>
              <tbody>
                {plan.map((p, i) => (
                  <tr key={`${p.fecha}-${i}`} style={{ borderTop: "1px solid var(--line)" }}>
                    <td style={{ padding: "7px 8px", whiteSpace: "nowrap" }}>{p.dia}<br /><small style={{ color: "var(--muted2)" }}>{p.fecha}</small></td>
                    <td style={{ padding: "7px 8px", whiteSpace: "nowrap" }}>{p.hora}</td>
                    <td style={{ padding: "7px 8px", whiteSpace: "nowrap" }}>{FORMATOS.find((f) => f.id === p.formato)?.emoji} {p.formato}</td>
                    <td style={{ padding: "7px 8px" }}>{p.idea}</td>
                    <td style={{ padding: "7px 8px", textAlign: "right" }}><CopyButton text={p.idea} label="Copiar" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card" style={{ marginTop: 14, display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <Link href="/crear-ia" className="btn sm">Crear el short</Link>
        <Link href="/biblioteca" className="btn sm ghost">Ver biblioteca</Link>
        <Link href="/programas" className="btn sm ghost">Programar</Link>
      </div>
    </div>
  );
}
