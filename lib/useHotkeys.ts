"use client";
import { useEffect } from "react";

export type HotkeyMap = Record<string, (e: KeyboardEvent) => void>;

function enCampo(el: EventTarget | null): boolean {
  const t = el as HTMLElement | null;
  if (!t) return false;
  const tag = t.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || t.isContentEditable;
}

/**
 * Atajos globales. Formato de tecla: "mod+k" (Ctrl o Cmd), "esc", "g d" (secuencia),
 * "shift+/" … Las combinaciones con letra suelta se ignoran mientras se escribe.
 */
export function useHotkeys(map: HotkeyMap, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    let last = "";
    let lastAt = 0;

    function onKey(e: KeyboardEvent) {
      const mod = e.ctrlKey || e.metaKey;
      const key = e.key.toLowerCase();
      const base = e.key === "Escape" ? "esc" : e.key === "/" ? "/" : key;

      // Secuencias tipo "g d": pulsa g y luego d en menos de 1 segundo.
      if (!mod && !enCampo(e.target) && /^[a-z]$/.test(base)) {
        const now = Date.now();
        if (last && now - lastAt < 1000) {
          const combo = `${last} ${base}`;
          const fn = map[combo];
          last = "";
          if (fn) {
            e.preventDefault();
            fn(e);
            return;
          }
        }
        last = base;
        lastAt = now;
      }

      const withMod = mod ? `mod+${base}` : base;
      const fn = map[withMod];
      if (!fn) return;
      if (!mod && enCampo(e.target) && base !== "esc") return;
      e.preventDefault();
      fn(e);
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [map, enabled]);
}
