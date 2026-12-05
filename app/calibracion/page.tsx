"use client";
import { useState } from "react";

import { fetchJSON } from "@/lib/api";
import {
  describirRho, etiquetaAngulo, etiquetaResultado, veredicto,
  type Experimento, type Informe,
} from "@/lib/calibracion";
import { usePolling } from "@/lib/usePolling";

type Datos = {
  demo?: boolean;
  informe: Informe | null;
  hayModelo: boolean;
  aplicar: boolean;
  actualizadoEn?: string | null;
  experimentos: (Experimento & { titulo: string })[];
};
type ClipLite = { id: string; title: string; score?: number | null; viral_score?: number | null };

export default function Calibracion() {
  const { data, error, loading, refresh } = usePolling<Datos>("/api/calibracion", { every: 30_000 });
  const { data: lista } = usePolling<{ clips?: ClipLite[] }>("/api/clips");
  const [aviso, setAviso] = useState("");
  const [clip, setClip] = useState("");
  const [ocupado, setOcupado] = useState(false);

  async function post(body: Record<string, unknown>, ok: string) {
    setOcupado(true);
    setAviso("");
    try {
      await fetchJSON("/api/calibracion", { method: "POST", body: JSON.stringify(body) });
      setAviso(ok);
      await refresh();
    } catch (e) {
      setAviso((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  const inf = data?.informe ?? null;
  const v = veredicto(inf);
  const maxRatio = Math.max(1.5, ...(inf?.bands ?? []).map((b) => b.ratio ?? 0));
  const conGanador = (data?.experimentos ?? []).filter((e) => e.estado === "cerrado" && e.ganador && e.ganador !== "empate");
  const gananNuevos = conGanador.filter((e) => e.ganador === "B").length;

  return (
    <>
      <h1>🎯 Calibración del score</h1>
      <p className="sub">
        El score viral es una predicción de la IA. Aquí se compara con lo que pasó de verdad (vistas, likes, comentarios, compartidos)
        y solo se ajusta si el modelo nuevo predice mejor, con una prueba que descarta la suerte.
      </p>

      {error && <div className="banner">{error}</div>}
      {data?.demo && <div className="banner">Modo demo: conecta Supabase para ver tus datos.</div>}
      {loading && !data && <p className="sub">Cargando…</p>}

      {data && (
        <>
          <div className={`banner ${v.tono === "listo" ? "ok" : ""}`}>
            <b>{v.titulo}.</b> {v.texto}
          </div>

          {inf && (
            <div className="grid3" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
              <div className="card"><small style={{ color: "var(--muted)" }}>Clips con datos</small><div style={{ fontSize: 32, fontWeight: 700 }}>{inf.clips}<small style={{ fontSize: 14, color: "var(--muted)" }}> / {inf.need}</small></div></div>
              <div className="card"><small style={{ color: "var(--muted)" }}>El score actual acierta</small><div style={{ fontSize: 22, fontWeight: 700 }}>{describirRho(inf.clips >= 3 ? inf.baseline_rho : null)}</div><small style={{ color: "var(--muted)" }}>correlación {inf.baseline_rho}</small></div>
              <div className="card"><small style={{ color: "var(--muted)" }}>Con el modelo nuevo</small><div style={{ fontSize: 22, fontWeight: 700 }}>{describirRho(inf.cv_rho)}</div><small style={{ color: "var(--muted)" }}>{inf.cv_rho == null ? "no se calculó" : `correlación ${inf.cv_rho} (validación cruzada)`}</small></div>
              <div className="card"><small style={{ color: "var(--muted)" }}>¿Podría ser suerte?</small><div style={{ fontSize: 22, fontWeight: 700 }}>{inf.p_value == null ? "—" : inf.p_value <= 0.02 ? "Poco probable" : "Posible"}</div><small style={{ color: "var(--muted)" }}>{inf.p_value == null ? "solo se mide con datos suficientes" : `p = ${inf.p_value}`}</small></div>
            </div>
          )}

          {inf && inf.bands.some((b) => b.clips > 0) && (
            <div className="card" style={{ marginTop: 16 }}>
              <b>Score predicho vs. rendimiento real</b>
              <p className="sub" style={{ marginBottom: 10 }}>1.0× = tu rendimiento normal. Si el score sirviera, las barras subirían de izquierda a derecha.</p>
              <div className="bars">
                {inf.bands.map((b) => (
                  <div key={b.band} title={`${b.clips} clips`}>
                    {b.ratio == null ? "—" : `${b.ratio}×`}
                    <i style={{ height: `${b.ratio == null ? 0 : Math.min(100, (b.ratio / maxRatio) * 100)}%` }} />
                    {b.band}<br /><small style={{ color: "var(--muted)" }}>{b.clips} clips</small>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="card" style={{ marginTop: 16 }}>
            <b>Usar la calibración al elegir momentos</b>
            <p className="sub" style={{ margin: "6px 0 12px" }}>
              Apagado, el worker usa solo el score de la IA. Encendido, mezcla mitad IA y mitad lo aprendido de tus resultados.
              El score original se guarda aparte.
            </p>
            <button
              className={`pill ${data.aplicar ? "ghost" : ""}`}
              disabled={ocupado || (!data.aplicar && !data.hayModelo)}
              onClick={() => post({ aplicar: !data.aplicar }, data.aplicar ? "Calibración apagada." : "Calibración encendida: se usará en los próximos análisis.")}
            >
              {data.aplicar ? "Apagar" : "Encender"}
            </button>
            {!data.hayModelo && <small style={{ marginLeft: 12, color: "var(--muted)" }}>Disponible cuando haya un modelo aceptado.</small>}
          </div>

          <h2 style={{ marginTop: 28 }}>🧪 A/B de ganchos</h2>
          <p className="sub">
            Eliges un clip; el worker genera ganchos distintos, elige un ángulo y crea una copia con ese gancho. Publica las dos versiones
            y, con 2 días de números, se declara ganador solo si la ventaja es clara. Con el tiempo aprende qué ángulos te funcionan.
            {conGanador.length > 0 && ` Hasta ahora: el gancho nuevo ganó ${gananNuevos} de ${conGanador.length} experimentos con ganador.`}
          </p>
          <div className="card" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <select value={clip} onChange={(e) => setClip(e.target.value)} style={{ minWidth: 260, flex: 1 }} aria-label="Clip para el experimento">
              <option value="">Elige un clip…</option>
              {(lista?.clips ?? []).slice(0, 60).map((c) => (
                <option key={c.id} value={c.id}>{c.title.slice(0, 70)}</option>
              ))}
            </select>
            <button className="pill" disabled={!clip || ocupado} onClick={() => post({ experimento: clip }, "Pedido enviado: el worker lo toma en unos minutos.")}>
              Crear experimento
            </button>
          </div>
          {aviso && <div className="banner ok" style={{ marginTop: 12 }}>{aviso}</div>}

          {data.experimentos.length > 0 && (
            <div className="card" style={{ marginTop: 16, overflowX: "auto" }}>
              <table style={{ width: "100%", fontSize: 14 }}>
                <thead>
                  <tr style={{ textAlign: "left", color: "var(--muted)" }}><th>Clip</th><th>Gancho nuevo</th><th>Ángulo</th><th>Resultado</th></tr>
                </thead>
                <tbody>
                  {data.experimentos.map((e) => (
                    <tr key={e.id}>
                      <td>{e.titulo.slice(0, 40) || e.clip_a.slice(0, 8)}</td>
                      <td>{e.hook_b ?? "—"}</td>
                      <td>{etiquetaAngulo(e.angulo_b)}</td>
                      <td>{etiquetaResultado(e)}{e.estado === "error" && e.error ? `: ${e.error}` : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}
