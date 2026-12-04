"use client";
import { useMemo } from "react";

import { parseWords } from "@/lib/captions";
import type { Subs } from "@/lib/useBrand";

const FALLBACK: Subs = {
  text: "0B0B0B", active: "B4FF39", outline: "000000", size: 100,
  outline_w: 10, upper: true, pop: true, offset: 0, box: true,
};

const toCss = (c?: string) => `#${String(c || "FFFFFF").replace("#", "")}`;

/**
 * Subtítulos tipo karaoke para la vista previa del editor.
 * Con `box` se ve solo la palabra activa dentro de una cajita de color (OpusClip).
 * Sin `box` se ve la frase corta con la palabra activa resaltada.
 * No quema nada: el video final lo sigue haciendo el worker.
 */
export default function KaraokeCaption({ captions, current, maxChars = 38, style }: {
  captions: unknown;
  current: number;
  maxChars?: number;
  style?: Partial<Subs> | null;
}) {
  const st = { ...FALLBACK, ...(style || {}) };
  const words = useMemo(() => parseWords(captions), [captions]);

  const active = useMemo(() => {
    let idx = -1;
    for (let i = 0; i < words.length; i++) {
      if (words[i].start <= current + 0.12) idx = i;
      else break;
    }
    if (idx < 0) return -1;
    // Si ya pasó demasiado desde el final de esa palabra, se oculta en vez de dejar texto pegado.
    return current - words[idx].end > 1.8 ? -1 : idx;
  }, [words, current]);

  if (active < 0) return null;

  const fontSize = Math.max(13, Math.min(30, st.size * 0.25));
  const stroke = Math.max(1, st.outline_w / 3);
  const base: React.CSSProperties = {
    fontSize,
    textTransform: st.upper ? "uppercase" : "none",
    color: toCss(st.text),
    WebkitTextStroke: `${stroke}px ${toCss(st.outline)}`,
    paintOrder: "stroke fill",
    textShadow: "0 2px 0 rgba(0,0,0,.85), 0 0 10px rgba(0,0,0,.9)",
    lineHeight: 1.15,
  };

  if (st.box) {
    // Igual que el worker: una palabra, caja del color activo, texto del color elegido.
    return (
      <div className="stage-cap" aria-hidden>
        <span style={{
          ...base,
          color: toCss(st.text),
          background: toCss(st.active),
          WebkitTextStroke: "0",
          textShadow: "none",
          padding: "3px 12px",
          borderRadius: 9,
          transform: st.pop ? "scale(1.04)" : undefined,
        }}>
          {words[active].w}
        </span>
      </div>
    );
  }

  // Ventana corta alrededor de la palabra activa: máximo `maxChars` y sin cruzar pausas.
  let a = active;
  let b = active;
  let chars = words[active].w.length;
  while (a > 0) {
    const prev = words[a - 1];
    if (words[a].start - prev.end > 0.75 || chars + prev.w.length + 1 > maxChars) break;
    a--;
    chars += prev.w.length + 1;
  }
  while (b < words.length - 1) {
    const next = words[b + 1];
    if (next.start - words[b].end > 0.75 || chars + next.w.length + 1 > maxChars) break;
    b++;
    chars += next.w.length + 1;
  }

  return (
    <div className="stage-cap" aria-hidden>
      {words.slice(a, b + 1).map((w, i) => {
        const on = a + i === active;
        return (
          <span key={a + i} style={{
            ...base,
            color: on ? toCss(st.active) : toCss(st.text),
            transform: on && st.pop ? "scale(1.1)" : undefined,
          }}>
            {w.w}
          </span>
        );
      })}
    </div>
  );
}
