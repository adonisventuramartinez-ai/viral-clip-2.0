"use client";
import { useMemo } from "react";

import { parseWords } from "@/lib/captions";

/**
 * Subtítulos tipo karaoke para la vista previa del editor.
 * Muestra la frase que se está hablando y resalta la palabra exacta.
 * No quema nada: el video final lo sigue haciendo el worker.
 */
export default function KaraokeCaption({ captions, current, maxChars = 38 }: {
  captions: unknown;
  current: number;
  maxChars?: number;
}) {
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
      {words.slice(a, b + 1).map((w, i) => (
        <span key={a + i} className={a + i === active ? "on" : ""}>{w.w}</span>
      ))}
    </div>
  );
}
