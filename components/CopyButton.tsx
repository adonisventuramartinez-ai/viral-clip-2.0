"use client";
import { useState } from "react";

/** Botón que copia un texto y confirma con un check temporal. */
export default function CopyButton({ text, label = "Copiar enlace", className = "btn sm ghost", title }: {
  text: string | (() => string);
  label?: string;
  className?: string;
  title?: string;
}) {
  const [ok, setOk] = useState(false);
  async function go() {
    const value = typeof text === "function" ? text() : text;
    try {
      await navigator.clipboard.writeText(value);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = value;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    setOk(true);
    setTimeout(() => setOk(false), 1600);
  }
  return (
    <button type="button" className={className} onClick={go} title={title || "Copiar al portapapeles"} aria-label={title || label}>
      {ok ? "✅ Copiado" : label}
    </button>
  );
}
