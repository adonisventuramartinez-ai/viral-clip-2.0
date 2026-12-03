"use client";
import { useState } from "react";

import { errorText } from "@/lib/api";

/** Descarga un CSV de una ruta de la API (la sesión va en la cookie). */
export default function ExportButton({ url, name, label = "Exportar CSV", className = "btn sm ghost" }: {
  url: string;
  name: string;
  label?: string;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function go() {
    setBusy(true);
    setError("");
    try {
      const r = await fetch(url, { cache: "no-store" });
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        throw new Error(j?.error || `Error ${r.status}`);
      }
      const blob = await r.blob();
      const a = document.createElement("a");
      const href = URL.createObjectURL(blob);
      a.href = href;
      a.download = name.endsWith(".csv") ? name : `${name}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(href), 2000);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
      <button type="button" className={className} onClick={go} disabled={busy}>
        {busy ? "Preparando…" : label}
      </button>
      {error && <small style={{ color: "var(--red2)" }}>{error}</small>}
    </span>
  );
}
