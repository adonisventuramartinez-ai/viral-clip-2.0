"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import CopyButton from "@/components/CopyButton";
import { buildCaption, type TemaId } from "@/lib/viralKit";

type Paleta = {
  bg: [string, string];
  accent: string;
  text: string;
  sub: string;
  glow: string;
  emoji: string;
  etiqueta: string;
  claro?: boolean;
};

const PALETAS: Record<TemaId, Paleta> = {
  misterio: { bg: ["#080b18", "#1b1035"], accent: "#a78bfa", text: "#f8fafc", sub: "#c4b5fd", glow: "#7c3aed", emoji: "🕯️", etiqueta: "MISTERIO" },
  historia: { bg: ["#f6efe0", "#e4d6b8"], accent: "#8b5e34", text: "#241a10", sub: "#5b4632", glow: "#c9a227", emoji: "📜", etiqueta: "HISTORIA", claro: true },
  ciencia: { bg: ["#04141c", "#0b3b4a"], accent: "#22d3ee", text: "#ecfeff", sub: "#a5f3fc", glow: "#0891b2", emoji: "🔬", etiqueta: "CIENCIA" },
  dinero: { bg: ["#07180f", "#0f2e1d"], accent: "#4ade80", text: "#ecfdf5", sub: "#bbf7d0", glow: "#16a34a", emoji: "💵", etiqueta: "DINERO" },
  "3d": { bg: ["#120a24", "#2a0f3d"], accent: "#f472b6", text: "#fdf2ff", sub: "#f9a8d4", glow: "#db2777", emoji: "🧊", etiqueta: "3D" },
  cine: { bg: ["#1a1005", "#2b1a08"], accent: "#fbbf24", text: "#fffbeb", sub: "#fde68a", glow: "#d97706", emoji: "🎬", etiqueta: "CINE IA" },
  general: { bg: ["#0b0f16", "#1e1b4b"], accent: "#818cf8", text: "#eef2ff", sub: "#c7d2fe", glow: "#6366f1", emoji: "⚡", etiqueta: "CLIPFORGE" },
};

const TEMA_LABEL: { id: TemaId; label: string }[] = [
  { id: "misterio", label: "Misterio" },
  { id: "historia", label: "Historia" },
  { id: "ciencia", label: "Ciencia" },
  { id: "dinero", label: "Dinero" },
  { id: "3d", label: "3D" },
  { id: "cine", label: "Cine IA" },
  { id: "general", label: "General" },
];

function hexRgba(hex: string, a: number) {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

function envolver(ctx: CanvasRenderingContext2D, texto: string, maxWidth: number): string[] {
  const lineas: string[] = [];
  for (const parrafo of texto.split("\n")) {
    const palabras = parrafo.trim().split(/\s+/).filter(Boolean);
    if (!palabras.length) continue;
    let actual = "";
    for (const p of palabras) {
      const prueba = actual ? `${actual} ${p}` : p;
      if (ctx.measureText(prueba).width > maxWidth && actual) {
        lineas.push(actual);
        actual = p;
      } else {
        actual = prueba;
      }
    }
    if (actual) lineas.push(actual);
  }
  return lineas;
}

function redondear(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export default function MiniaturasPage() {
  const lienzo = useRef<HTMLCanvasElement>(null);
  const [titulo, setTitulo] = useState("El detalle que nadie vio");
  const [subtitulo, setSubtitulo] = useState("Historia real · Parte 1");
  const [formato, setFormato] = useState<TemaId>("misterio");
  const [emoji, setEmoji] = useState("🕯️");
  const [etiqueta, setEtiqueta] = useState("MISTERIO");
  const [handle, setHandle] = useState("@lacasadealofoque3");
  const [listo, setListo] = useState(false);

  const pal = PALETAS[formato];
  const caption = buildCaption({ frase: titulo, tema: formato });

  useEffect(() => {
    const canvas = lienzo.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const W = canvas.width;
    const H = canvas.height;
    const dibujar = () => {
      // Fondo
      const grad = ctx.createLinearGradient(0, 0, W, H);
      grad.addColorStop(0, pal.bg[0]);
      grad.addColorStop(1, pal.bg[1]);
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, W, H);

      // Brillos
      const glow1 = ctx.createRadialGradient(W * 0.86, H * 0.12, 10, W * 0.86, H * 0.12, W * 0.95);
      glow1.addColorStop(0, hexRgba(pal.glow, pal.claro ? 0.28 : 0.5));
      glow1.addColorStop(1, hexRgba(pal.glow, 0));
      ctx.fillStyle = glow1;
      ctx.fillRect(0, 0, W, H);

      const glow2 = ctx.createRadialGradient(W * 0.1, H * 0.92, 10, W * 0.1, H * 0.92, W * 0.8);
      glow2.addColorStop(0, hexRgba(pal.accent, pal.claro ? 0.18 : 0.25));
      glow2.addColorStop(1, hexRgba(pal.accent, 0));
      ctx.fillStyle = glow2;
      ctx.fillRect(0, 0, W, H);

      // Etiqueta superior
      ctx.font = "700 34px 'Space Grotesk', system-ui, sans-serif";
      const et = (etiqueta || pal.etiqueta).toUpperCase();
      const etW = Math.min(W - 160, ctx.measureText(et).width + 68);
      ctx.fillStyle = hexRgba(pal.accent, pal.claro ? 0.16 : 0.2);
      redondear(ctx, 80, 96, etW, 62, 31);
      ctx.fill();
      ctx.strokeStyle = hexRgba(pal.accent, 0.7);
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = pal.accent;
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText(et, 114, 129);

      // Emoji
      ctx.textAlign = "center";
      ctx.font = "160px 'Segoe UI Emoji', 'Apple Color Emoji', system-ui, sans-serif";
      ctx.fillText(emoji || pal.emoji, W / 2, 360);

      // Título con ajuste automático
      ctx.fillStyle = pal.text;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      let size = 112;
      let lineas: string[] = [];
      do {
        ctx.font = `800 ${size}px 'Space Grotesk', system-ui, sans-serif`;
        lineas = envolver(ctx, titulo || "Tu gancho aquí", W - 150);
        if (lineas.length <= 4) break;
        size -= 8;
      } while (size > 64);

      const altoLinea = size * 1.12;
      const bloque = lineas.length * altoLinea;
      let y = 500 + (H * 0.24 - bloque / 2);
      y = Math.max(500, Math.min(y, 1120 - bloque));
      for (const l of lineas) {
        ctx.fillText(l, W / 2, y);
        y += altoLinea;
      }

      // Subtítulo
      if (subtitulo.trim()) {
        ctx.font = "500 44px 'Space Grotesk', system-ui, sans-serif";
        ctx.fillStyle = pal.sub;
        const subLineas = envolver(ctx, subtitulo, W - 190).slice(0, 2);
        let sy = Math.min(y + 18, 1180);
        for (const l of subLineas) {
          ctx.fillText(l, W / 2, sy);
          sy += 56;
        }
      }

      // Pie
      const pieY = H - 190;
      ctx.strokeStyle = hexRgba(pal.accent, 0.85);
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(W / 2 - 60, pieY - 46);
      ctx.lineTo(W / 2 + 60, pieY - 46);
      ctx.stroke();

      ctx.fillStyle = pal.text;
      ctx.font = "700 46px 'Space Grotesk', system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(handle || "@lacasadealofoque3", W / 2, pieY);

      ctx.fillStyle = pal.sub;
      ctx.font = "500 30px 'Space Grotesk', system-ui, sans-serif";
      ctx.fillText("#lacasadealofoque3 · #casaalofoque", W / 2, pieY + 58);

      setListo(true);
    };

    dibujar();
    // Si la fuente web aún no cargó, se repinta al estar lista.
    if (document.fonts?.ready) document.fonts.ready.then(dibujar).catch(() => null);
  }, [titulo, subtitulo, formato, emoji, etiqueta, handle, pal]);

  function descargar() {
    const canvas = lienzo.current;
    if (!canvas) return;
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `miniatura-${formato}-${Date.now()}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    }, "image/png");
  }

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: 0 }}>Miniaturas 9:16</h1>
          <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
            Se dibuja en tu navegador a 1080×1920: sin IA de pago ni subir imágenes.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn sm" onClick={descargar} disabled={!listo}>Descargar PNG</button>
          <Link href="/laboratorio" className="btn sm ghost">Laboratorio viral</Link>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 16, marginTop: 18, alignItems: "start" }}>
        <div className="card">
          <b>Contenido</b>
          <label style={{ display: "block", marginTop: 12 }}>
            <span style={{ fontSize: 13, color: "var(--muted)" }}>Título (2–4 líneas)</span>
            <textarea rows={3} value={titulo} onChange={(e) => setTitulo(e.target.value)}
              placeholder="El gancho de la miniatura" style={{ marginTop: 4, width: "100%", resize: "vertical" }} />
          </label>
          <label style={{ display: "block", marginTop: 10 }}>
            <span style={{ fontSize: 13, color: "var(--muted)" }}>Subtítulo</span>
            <input value={subtitulo} onChange={(e) => setSubtitulo(e.target.value)}
              placeholder="Parte 1 · Historia real" style={{ marginTop: 4 }} />
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginTop: 10 }}>
            <label>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Formato</span>
              <select value={formato} onChange={(e) => {
                const id = e.target.value as TemaId;
                setFormato(id);
                setEmoji(PALETAS[id].emoji);
                setEtiqueta(PALETAS[id].etiqueta);
              }} style={{ marginTop: 4, width: "100%" }}>
                {TEMA_LABEL.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
              </select>
            </label>
            <label>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Emoji</span>
              <input value={emoji} onChange={(e) => setEmoji(e.target.value)} maxLength={4}
                style={{ marginTop: 4 }} aria-label="Emoji de la miniatura" />
            </label>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginTop: 10 }}>
            <label>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Etiqueta</span>
              <input value={etiqueta} onChange={(e) => setEtiqueta(e.target.value)} style={{ marginTop: 4 }} />
            </label>
            <label>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Usuario</span>
              <input value={handle} onChange={(e) => setHandle(e.target.value)} style={{ marginTop: 4 }} />
            </label>
          </div>

          <div style={{ marginTop: 14 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <span style={{ fontSize: 13, color: "var(--muted)" }}>Caption sugerido</span>
              <CopyButton text={() => caption} label="Copiar" />
            </div>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 13, color: "var(--muted)", background: "rgba(0,0,0,.25)",
              padding: 10, borderRadius: 10, marginTop: 6, maxHeight: 130, overflow: "auto" }}>{caption}</pre>
          </div>
        </div>

        <div className="card" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <b style={{ alignSelf: "flex-start" }}>Vista previa</b>
          <canvas ref={lienzo} width={1080} height={1920}
            style={{ width: "100%", maxWidth: 340, height: "auto", borderRadius: 16, border: "1px solid var(--glass-border)",
              boxShadow: "0 18px 50px rgba(0,0,0,.45)", background: pal.bg[0] }} />
          <small style={{ color: "var(--muted2)", textAlign: "center" }}>
            Se descarga a 1080×1920. El texto se ajusta solo; si sobra, acorta el título.
          </small>
          <button type="button" className="btn sm" onClick={descargar} disabled={!listo}>Descargar PNG</button>
        </div>
      </div>
    </div>
  );
}
