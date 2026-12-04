"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";

import EmptyState from "@/components/EmptyState";
import FavoriteButton from "@/components/FavoriteButton";
import ScoreBadge from "@/components/ScoreBadge";
import { FAVS_EVENT, getFavs } from "@/lib/favorites";
import type { Clip } from "@/lib/types";

type Filtro = "todos" | "listos" | "revision" | "aprobados" | "publicados" | "favoritos";
type Orden = "recientes" | "score" | "duracion";

const FILTROS: { id: Filtro; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "listos", label: "Listos" },
  { id: "revision", label: "En revisión" },
  { id: "aprobados", label: "Aprobados" },
  { id: "publicados", label: "Publicados" },
  { id: "favoritos", label: "Favoritos" },
];

const esListo = (c: Clip) => c.viralStatus === "approved" || c.viralStatus === "ready" || (c.score ?? 0) >= 70;

function estado(c: Clip): { texto: string; color: string } {
  if (c.publishStatus === "published") return { texto: "Publicado", color: "var(--emerald2)" };
  if (c.publishStatus === "error") return { texto: "Error al publicar", color: "var(--red2)" };
  if (c.publishStatus === "scheduled") return { texto: "Programado", color: "var(--cyan2)" };
  if (c.viralStatus === "approved") return { texto: "Aprobado", color: "var(--emerald2)" };
  if (c.viralStatus === "ready") return { texto: "Listo", color: "var(--cyan2)" };
  if (c.viralStatus === "rejected") return { texto: "Descartado", color: "var(--muted)" };
  if (c.viralStatus === "review" || c.viralStatus === "pending") return { texto: "En revisión", color: "var(--orange)" };
  return { texto: "Borrador", color: "var(--muted)" };
}

export default function EditorIndex() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [err, setErr] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [editing, setEditing] = useState(0);
  const [q, setQ] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [orden, setOrden] = useState<Orden>("recientes");
  const [favs, setFavs] = useState<Set<string>>(new Set());

  useEffect(() => {
    setFavs(getFavs());
    const sync = () => setFavs(getFavs());
    window.addEventListener(FAVS_EVENT, sync);
    return () => window.removeEventListener(FAVS_EVENT, sync);
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const r = await fetch("/api/clips", { cache: "no-store" });
        const j = await r.json();
        if (!alive) return;
        if (!r.ok) throw new Error(j.error || "No se pudo cargar");
        setClips(j.clips || []);
        setEditing(Number(j.editing) || 0);
      } catch (e: unknown) {
        if (alive) setErr(e instanceof Error ? e.message : "Error de conexión");
      } finally {
        if (alive) setLoaded(true);
      }
    })();
    return () => { alive = false; };
  }, []);

  const counts = useMemo(() => ({
    todos: clips.length,
    listos: clips.filter(esListo).length,
    revision: clips.filter((c) => c.viralStatus === "review" || c.viralStatus === "pending").length,
    aprobados: clips.filter((c) => c.viralStatus === "approved").length,
    publicados: clips.filter((c) => c.publishStatus === "published").length,
    favoritos: clips.filter((c) => favs.has(c.id)).length,
  }), [clips, favs]);

  const list = useMemo(() => {
    const texto = q.trim().toLowerCase();
    const out = clips.filter((c) => {
      if (texto && !(c.title || "").toLowerCase().includes(texto)) return false;
      if (filtro === "listos") return esListo(c);
      if (filtro === "revision") return c.viralStatus === "review" || c.viralStatus === "pending";
      if (filtro === "aprobados") return c.viralStatus === "approved";
      if (filtro === "publicados") return c.publishStatus === "published";
      if (filtro === "favoritos") return favs.has(c.id);
      return true;
    });
    if (orden === "score") out.sort((a, b) => (b.score ?? 0) - (a.score ?? 0));
    if (orden === "duracion") out.sort((a, b) => (a.seconds ?? 0) - (b.seconds ?? 0));
    return out;
  }, [clips, favs, filtro, orden, q]);

  return (
    <div className="page">
      <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 18 }}>
        <div style={{ flex: 1, minWidth: 240 }}>
          <h1 style={{ fontSize: 24, margin: 0 }}>🎬 Editor de clips</h1>
          <p style={{ color: "var(--muted)", margin: "4px 0 0" }}>
            Recorta, cambia el encuadre, revisa el paquete de cada red y publica. Todo en un solo lugar.
          </p>
        </div>
        <Link href="/crear-ia" className="btn sm">✨ Crear clip</Link>
        <Link href="/biblioteca" className="btn sm ghost">Biblioteca</Link>
      </div>

      <div className="grid4" style={{ marginBottom: 18 }}>
        <div className="card" style={{ padding: 14 }}>
          <small style={{ color: "var(--muted2)", textTransform: "uppercase", letterSpacing: ".08em", fontSize: 10 }}>Clips</small>
          <div style={{ fontSize: 24, fontWeight: 800 }}>{counts.todos}</div>
        </div>
        <div className="card" style={{ padding: 14 }}>
          <small style={{ color: "var(--muted2)", textTransform: "uppercase", letterSpacing: ".08em", fontSize: 10 }}>Listos</small>
          <div style={{ fontSize: 24, fontWeight: 800, color: "var(--emerald2)" }}>{counts.listos}</div>
        </div>
        <div className="card" style={{ padding: 14 }}>
          <small style={{ color: "var(--muted2)", textTransform: "uppercase", letterSpacing: ".08em", fontSize: 10 }}>Publicados</small>
          <div style={{ fontSize: 24, fontWeight: 800, color: "var(--cyan2)" }}>{counts.publicados}</div>
        </div>
        <div className="card" style={{ padding: 14 }}>
          <small style={{ color: "var(--muted2)", textTransform: "uppercase", letterSpacing: ".08em", fontSize: 10 }}>En edición</small>
          <div style={{ fontSize: 24, fontWeight: 800, color: editing ? "var(--orange)" : "var(--text)" }}>{editing}</div>
        </div>
      </div>

      {err && <div className="banner" style={{ marginBottom: 14 }}>⚠ {err}</div>}

      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginBottom: 12 }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar un clip…" style={{ maxWidth: 260 }} />
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {FILTROS.map((f) => (
            <button key={f.id} type="button" className={`btn sm ${filtro === f.id ? "" : "ghost"}`}
              onClick={() => setFiltro(f.id)} aria-pressed={filtro === f.id}>
              {f.label}{counts[f.id] ? ` (${counts[f.id]})` : ""}
            </button>
          ))}
        </div>
        <span style={{ flex: 1 }} />
        <label style={{ display: "flex", alignItems: "center", gap: 6, margin: 0, textTransform: "none", letterSpacing: 0, color: "var(--muted)", fontSize: 12 }}>
          Orden
          <select value={orden} onChange={(e) => setOrden(e.target.value as Orden)} style={{ width: "auto", minWidth: 150 }}>
            <option value="recientes">Más recientes</option>
            <option value="score">Mejor puntaje</option>
            <option value="duracion">Más cortos</option>
          </select>
        </label>
      </div>

      {!loaded && <p style={{ color: "var(--muted)" }}>Cargando clips…</p>}

      {loaded && !err && !list.length && (
        <EmptyState
          icon={clips.length ? "🔎" : "📭"}
          title={clips.length ? "Ningún clip coincide" : "Todavía no hay clips"}
          hint={clips.length ? "Prueba con otro filtro o borra la búsqueda." : "Crea tu primer clip y aquí podrás recortarlo, revisarlo y publicarlo."}
          href={clips.length ? undefined : "/crear-ia"}
          cta={clips.length ? undefined : "Crear con IA"}
        />
      )}

      <div className="grid3">
        {list.map((c) => {
          const st = estado(c);
          const fav = favs.has(c.id);
          return (
            <div key={c.id} className="card" style={{ padding: 0, overflow: "hidden", position: "relative", display: "flex", flexDirection: "column" }}>
              <Link href={`/editor/${c.id}`} style={{ display: "block", color: "inherit", textDecoration: "none" }}>
                <div style={{ background: "linear-gradient(160deg,#0b1022,#131d3a)", aspectRatio: "16/9", display: "grid", placeItems: "center", position: "relative", overflow: "hidden" }}>
                  {c.thumbUrl
                    ? <img src={c.thumbUrl} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                    : <div style={{ display: "grid", placeItems: "center", gap: 6, color: "var(--muted2)", fontSize: 12 }}>
                        <span style={{ fontSize: 30, lineHeight: 1 }}>🎞️</span>
                        {c.videoUrl ? "Sin miniatura" : "Procesando"}
                      </div>}
                  <span style={{ position: "absolute", top: 8, left: 8, background: "rgba(0,0,0,.72)", borderRadius: 999, padding: "3px 8px" }}>
                    <ScoreBadge score={c.score ?? 0} size={11} />
                  </span>
                  <span style={{ position: "absolute", bottom: 8, right: 8, background: "rgba(0,0,0,.72)", padding: "3px 8px", borderRadius: 6, fontSize: 11 }}>
                    {c.seconds ? `${c.seconds}s` : `${c.start}–${c.end}`}
                  </span>
                  {c.formats && Object.keys(c.formats).length > 0 && (
                    <span style={{ position: "absolute", bottom: 8, left: 8, display: "flex", gap: 4 }}>
                      {Object.keys(c.formats).map((k) => (
                        <span key={k} style={{ background: "rgba(0,0,0,.72)", borderRadius: 4, padding: "2px 5px", fontSize: 10 }}>
                          {k === "square" ? "1:1" : k === "wide" ? "16:9" : k}
                        </span>
                      ))}
                    </span>
                  )}
                </div>
                <div style={{ padding: "12px 14px 8px" }}>
                  <b style={{ fontSize: 14, display: "block", lineHeight: 1.35, minHeight: 38 }}>{c.title || "Clip sin título"}</b>
                  <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginTop: 6 }}>
                    <span className="pill ghost" style={{ fontSize: 10, padding: "2px 8px", color: st.color }}>{st.texto}</span>
                    {c.publishStatus === "scheduled" && c.scheduledAt && (
                      <small style={{ color: "var(--muted2)", fontSize: 11 }}>
                        {new Date(c.scheduledAt).toLocaleString("es-DO", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}
                      </small>
                    )}
                    {c.sizeMb ? <small style={{ color: "var(--muted2)", fontSize: 11 }}>{c.sizeMb} MB</small> : null}
                  </div>
                </div>
              </Link>
              <div style={{ display: "flex", alignItems: "center", gap: 8, padding: "0 14px 12px", marginTop: "auto" }}>
                <Link href={`/editor/${c.id}`} className="btn sm" style={{ flex: 1 }}>Editar →</Link>
                <div onClick={(e) => { e.preventDefault(); e.stopPropagation(); }}>
                  <FavoriteButton id={c.id} iconOnly className={`btn sm ${fav ? "" : "ghost"}`} />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
