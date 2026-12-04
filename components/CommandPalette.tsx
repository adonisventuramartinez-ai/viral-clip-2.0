"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { NAV } from "@/lib/nav";

const EXTRA = [
  { href: "/panel", label: "Ver estado del worker y contadores", group: "Acción" },
  { href: "/salud", label: "Diagnóstico de Supabase y tablas", group: "Acción" },
  { href: "/laboratorio", label: "Laboratorio viral: captions, ideas y score", group: "Acción" },
  { href: "/calendario", label: "Calendario de clips programados", group: "Acción" },
  { href: "/comparar", label: "Comparar clips lado a lado", group: "Acción" },
  { href: "/trabajos", label: "Trabajos del worker: cola, errores y reintentos", group: "Acción" },
  { href: "/top", label: "Top global de la comunidad", group: "Comunidad" },
  { href: "/clipeadores", label: "Ranking de clipeadores", group: "Comunidad" },
  { href: "/sugerencias", label: "Sugerencias de la comunidad", group: "Comunidad" },
  { href: "/donadores", label: "Donadores", group: "Comunidad" },
  { href: "/almacenamiento", label: "Almacenamiento y espacio usado", group: "Sistema" },
];

export default function CommandPalette() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  const close = useCallback(() => { setOpen(false); setQ(""); setSel(0); }, []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === "Escape") {
        close();
      }
    }
    function onOpen() { setOpen(true); }
    window.addEventListener("keydown", onKey);
    window.addEventListener("cf-palette", onOpen as EventListener);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("cf-palette", onOpen as EventListener);
    };
  }, [close]);

  useEffect(() => {
    if (open) setTimeout(() => input.current?.focus(), 30);
  }, [open]);

  const all = useMemo(() => {
    const seen = new Set<string>();
    return [...NAV, ...EXTRA].filter((i) => (seen.has(i.href) ? false : (seen.add(i.href), true)));
  }, []);

  const items = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return all;
    return all.filter((i) => `${i.label} ${i.group} ${i.href}`.toLowerCase().includes(term));
  }, [q, all]);

  function go(href: string) {
    close();
    router.push(href);
  }

  async function copiarEnlace() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      close();
    } catch { /* sin permiso */ }
  }

  if (!open) return null;
  return (
    <div role="dialog" aria-modal="true" aria-label="Buscar en ClipForge"
      onClick={close}
      style={{ position: "fixed", inset: 0, zIndex: 200, background: "rgba(2,4,8,.72)", backdropFilter: "blur(6px)", display: "flex", alignItems: "flex-start", justifyContent: "center", paddingTop: "12vh" }}>
      <div onClick={(e) => e.stopPropagation()} className="card"
        style={{ width: "min(640px, 92vw)", padding: 0, overflow: "hidden", borderColor: "rgba(99,102,241,.45)" }}>
        <input ref={input} value={q} onChange={(e) => { setQ(e.target.value); setSel(0); }}
          placeholder="Buscar páginas o acciones…  (Esc para cerrar)"
          aria-label="Buscar páginas o acciones"
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)); }
            else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
            else if (e.key === "Enter") {
              e.preventDefault();
              if (items[sel]) go(items[sel].href);
            }
          }}
          style={{ border: 0, borderBottom: "1px solid var(--line)", borderRadius: 0, padding: "16px 18px", fontSize: 16, background: "transparent" }} />
        <div style={{ maxHeight: 360, overflowY: "auto", padding: 8 }}>
          {items.length === 0 && <p style={{ color: "var(--muted)", padding: 16, margin: 0 }}>Nada con “{q}”.</p>}
          {items.map((i, n) => (
            <button key={i.href} type="button" onMouseEnter={() => setSel(n)} onClick={() => go(i.href)}
              style={{ display: "flex", width: "100%", alignItems: "center", gap: 10, textAlign: "left", padding: "10px 12px", borderRadius: 10, background: n === sel ? "rgba(99,102,241,.18)" : "transparent", border: 0, color: "var(--text)", cursor: "pointer", font: "inherit" }}>
              <span style={{ fontSize: 11, color: "var(--muted2)", minWidth: 74 }}>{i.group}</span>
              <span style={{ flex: 1 }}>{i.label}</span>
              <kbd className="kbd">↵</kbd>
            </button>
          ))}
          <button type="button" onClick={copiarEnlace}
            style={{ display: "flex", width: "100%", alignItems: "center", gap: 10, textAlign: "left", padding: "10px 12px", borderRadius: 10, background: "transparent", border: 0, color: "var(--muted)", cursor: "pointer", font: "inherit", borderTop: "1px solid var(--line)", marginTop: 4 }}>
            <span style={{ fontSize: 11, color: "var(--muted2)", minWidth: 74 }}>Acción</span>
            Copiar enlace de esta página
          </button>
        </div>
        <div style={{ display: "flex", gap: 14, padding: "8px 14px", borderTop: "1px solid var(--line)", color: "var(--muted2)", fontSize: 11 }}>
          <span><kbd className="kbd">↑</kbd> <kbd className="kbd">↓</kbd> moverse</span>
          <span><kbd className="kbd">Enter</kbd> abrir</span>
          <span><kbd className="kbd">Esc</kbd> cerrar</span>
        </div>
      </div>
    </div>
  );
}
