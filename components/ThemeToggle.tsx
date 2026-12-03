"use client";
import { useEffect, useState } from "react";

const KEY = "cf_theme";
type Tema = "oscuro" | "claro";

function aplicar(t: Tema) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = t;
}

/** Cambia entre tema oscuro (por defecto) y claro. Se recuerda en este navegador. */
export default function ThemeToggle() {
  const [tema, setTema] = useState<Tema>("oscuro");

  useEffect(() => {
    const guardado = (localStorage.getItem(KEY) as Tema) || "oscuro";
    setTema(guardado === "claro" ? "claro" : "oscuro");
    aplicar(guardado === "claro" ? "claro" : "oscuro");
  }, []);

  function cambiar() {
    const next: Tema = tema === "oscuro" ? "claro" : "oscuro";
    setTema(next);
    aplicar(next);
    try { localStorage.setItem(KEY, next); } catch { /* sin almacenamiento */ }
  }

  return (
    <button type="button" className="pill ghost" onClick={cambiar}
      title={tema === "oscuro" ? "Cambiar a tema claro" : "Cambiar a tema oscuro"}
      aria-label="Cambiar tema" style={{ padding: "6px 10px", fontSize: 13 }}>
      {tema === "oscuro" ? "🌙" : "☀️"}
    </button>
  );
}
