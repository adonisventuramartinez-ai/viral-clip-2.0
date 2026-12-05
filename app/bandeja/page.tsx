"use client";
import { useCallback, useEffect, useState } from "react";

import { fetchJSON } from "@/lib/api";
import { normalizarReglas, REDES, siguienteIndice, type Reglas } from "@/lib/bandeja";
import { usePolling } from "@/lib/usePolling";

type Item = {
  id: string; title: string; score: number | null; riesgos: number; seconds: number; gancho: string; hashtags: string[];
  motivo: string; redes: string[] | null; videoUrl?: string; thumbUrl?: string;
};
type Datos = { demo?: boolean; migrado?: boolean; clips: Item[]; fabrica: { enabled: boolean; reglas: Reglas } };

export default function Bandeja() {
  const { data, error, loading, refresh } = usePolling<Datos>("/api/bandeja", { every: 30_000 });
  const [lista, setLista] = useState<Item[]>([]);
  const [cur, setCur] = useState(0);
  const [aviso, setAviso] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [reglas, setReglas] = useState<Reglas | null>(null);
  const [palabras, setPalabras] = useState("");

  // La lista local sigue a la del servidor, pero no salta mientras decides: solo se reemplaza al refrescar con datos nuevos.
  useEffect(() => {
    if (!data) return;
    setLista(data.clips);
    setCur((c) => Math.min(c, Math.max(0, data.clips.length - 1)));
  }, [data]);
  useEffect(() => {
    if (data && !reglas) { setReglas(data.fabrica.reglas); setPalabras(data.fabrica.reglas.banned_words.join(", ")); }
  }, [data, reglas]);

  const actual = lista[cur];

  const decidir = useCallback(async (decision: "aprobar" | "rechazar") => {
    const it = lista[cur];
    if (!it || ocupado) return;
    setOcupado(true);
    setAviso("");
    const antes = lista;
    setLista(antes.filter((x) => x.id !== it.id));          // se quita ya; si falla, vuelve
    setCur(siguienteIndice(cur, antes.length) < 0 ? 0 : siguienteIndice(cur, antes.length));
    try {
      const r = await fetchJSON<{ hechos: number; omitidos: number }>("/api/bandeja", { method: "POST", body: JSON.stringify({ decision, ids: [it.id] }) });
      if (r.omitidos) setAviso("Ese clip ya lo había decidido otro (por ejemplo el modo fábrica).");
    } catch (e) {
      setLista(antes);
      setCur(cur);
      setAviso((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }, [lista, cur, ocupado]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "a") { e.preventDefault(); void decidir("aprobar"); }
      else if (k === "r") { e.preventDefault(); void decidir("rechazar"); }
      else if (k === "j" || k === "arrowright" || k === "arrowdown") { e.preventDefault(); setCur((c) => Math.min(c + 1, Math.max(0, lista.length - 1))); }
      else if (k === "k" || k === "arrowleft" || k === "arrowup") { e.preventDefault(); setCur((c) => Math.max(c - 1, 0)); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [decidir, lista.length]);

  async function guardar(body: Record<string, unknown>, ok: string) {
    setOcupado(true);
    setAviso("");
    try {
      await fetchJSON("/api/bandeja", { method: "POST", body: JSON.stringify({ fabrica: body }) });
      setAviso(ok);
      await refresh();
    } catch (e) {
      setAviso((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  const set = <K extends keyof Reglas>(k: K, v: Reglas[K]) => setReglas((r) => (r ? { ...r, [k]: v } : r));
  const numero = (k: "min_score" | "reject_below" | "max_risks" | "min_sec" | "max_sec" | "max_per_run" | "min_networks") => (
    <input type="number" value={reglas ? reglas[k] : 0} onChange={(e) => set(k, Number(e.target.value))} style={{ width: 90 }} aria-label={k} />
  );
  const guardarReglas = () => {
    if (!reglas) return;
    const limpias = normalizarReglas({ ...reglas, banned_words: palabras.split(",") });
    setReglas(limpias);
    setPalabras(limpias.banned_words.join(", "));
    void guardar({ reglas: limpias }, "Reglas guardadas. Se aplican a los clips que sigan en revisión en la próxima vuelta (unos 5 min).");
  };

  const fab = data?.fabrica;

  return (
    <>
      <h1>📥 Bandeja de aprobación</h1>
      <p className="sub">
        Los clips que esperan tu decisión, del que más vale la pena mirar al que menos. <b>A</b> aprueba, <b>R</b> rechaza, <b>J/K</b> o las flechas cambian de clip.
        Aprobar no publica nada: el clip entra a la cola o al piloto automático.
      </p>

      {error && <div className="banner">{error}</div>}
      {data?.demo && <div className="banner">Modo demo: conecta Supabase para ver tus datos.</div>}
      {data && data.migrado === false && <div className="banner">Falta correr 0028_fabrica.sql en Supabase para guardar las reglas del modo fábrica.</div>}
      {aviso && <div className="banner ok">{aviso}</div>}
      {loading && !data && <p className="sub">Cargando…</p>}

      {data && lista.length === 0 && <div className="card">No hay clips esperando. 🎉</div>}

      {actual && (
        <div className="card" style={{ display: "grid", gridTemplateColumns: "minmax(180px, 280px) 1fr", gap: 20, alignItems: "start" }}>
          <div>
            {actual.videoUrl ? (
              <video key={actual.id} src={actual.videoUrl} poster={actual.thumbUrl} controls playsInline preload="metadata" style={{ width: "100%", borderRadius: 12, background: "#000", aspectRatio: "9 / 16" }} />
            ) : (
              <div style={{ aspectRatio: "9 / 16", background: "#000", borderRadius: 12 }} />
            )}
          </div>
          <div>
            <small style={{ color: "var(--muted)" }}>Clip {cur + 1} de {lista.length}</small>
            <h2 style={{ margin: "4px 0 8px" }}>{actual.title}</h2>
            {actual.gancho && <p style={{ margin: "0 0 8px" }}>Gancho en pantalla: <b>{actual.gancho}</b></p>}
            <p style={{ margin: "0 0 4px" }}>
              Puntaje <b>{actual.score == null ? "—" : Math.round(actual.score)}</b> · {actual.seconds} s
              {actual.riesgos > 0 && <> · <span style={{ color: "#f59e0b" }}>{actual.riesgos} riesgo(s)</span></>}
            </p>
            <p style={{ margin: "0 0 4px", color: "var(--muted)" }}>Por qué está aquí: {actual.motivo}</p>
            {actual.redes && <p style={{ margin: "0 0 4px", color: "var(--muted)" }}>Cabe en: {actual.redes.length ? actual.redes.join(", ") : "ninguna red según los límites"}</p>}
            {actual.hashtags.length > 0 && <p style={{ margin: "0 0 12px", color: "var(--muted)" }}>{actual.hashtags.slice(0, 8).join(" ")}</p>}
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 12 }}>
              <button className="pill green" disabled={ocupado} onClick={() => decidir("aprobar")}>Aprobar (A)</button>
              <button className="pill ghost" disabled={ocupado} onClick={() => decidir("rechazar")}>Rechazar (R)</button>
              <button className="pill ghost" disabled={cur >= lista.length - 1} onClick={() => setCur((c) => c + 1)}>Saltar (J)</button>
            </div>
          </div>
        </div>
      )}

      <h2 style={{ marginTop: 28 }}>🏭 Modo fábrica</h2>
      <p className="sub">
        Aprueba solo los clips que cumplen todas tus reglas y deja el resto aquí con el motivo escrito. Empieza apagado. No rechaza nada salvo que lo actives,
        no toca lo que ya decidiste tú y no publica: solo mueve clips a «aprobado».
      </p>
      {fab && reglas && (
        <div className="card">
          <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 14 }}>
            <b>{fab.enabled ? "Encendido" : "Apagado"}</b>
            <button className={`pill ${fab.enabled ? "ghost" : ""}`} disabled={ocupado || data?.migrado === false}
              onClick={() => guardar({ enabled: !fab.enabled }, fab.enabled ? "Modo fábrica apagado." : "Modo fábrica encendido: empezará en la próxima vuelta (unos 5 min).")}>
              {fab.enabled ? "Apagar" : "Encender"}
            </button>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 12 }}>
            <label>Puntaje mínimo para aprobar<br />{numero("min_score")}</label>
            <label>Riesgos tolerados<br />{numero("max_risks")}</label>
            <label>Duración mínima (s)<br />{numero("min_sec")}</label>
            <label>Duración máxima (s)<br />{numero("max_sec")}</label>
            <label>Aprobaciones por vuelta (tope)<br />{numero("max_per_run")}</label>
            <label>Debe caber en al menos (redes)<br />{numero("min_networks")}</label>
          </div>
          <p style={{ margin: "14px 0 6px" }}>Redes que cuentan (con sus límites de duración: Facebook e Instagram hasta 90 s, YouTube Shorts hasta 60 s)</p>
          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            {REDES.map((n) => (
              <label key={n}><input type="checkbox" checked={reglas.networks.includes(n)}
                onChange={(e) => set("networks", e.target.checked ? [...reglas.networks, n] : reglas.networks.filter((x) => x !== n))} /> {n}</label>
            ))}
          </div>
          <label style={{ display: "block", marginTop: 14 }}>Palabras prohibidas en título o gancho (separadas por coma)<br />
            <input value={palabras} onChange={(e) => setPalabras(e.target.value)} style={{ width: "100%" }} />
          </label>
          <label style={{ display: "block", marginTop: 14 }}>
            <input type="checkbox" checked={reglas.auto_reject} onChange={(e) => set("auto_reject", e.target.checked)} /> Rechazar solos los clips por debajo de {numero("reject_below")} de puntaje
          </label>
          <div style={{ marginTop: 16 }}>
            <button className="pill" disabled={ocupado || data?.migrado === false} onClick={guardarReglas}>Guardar reglas</button>
          </div>
        </div>
      )}
    </>
  );
}
