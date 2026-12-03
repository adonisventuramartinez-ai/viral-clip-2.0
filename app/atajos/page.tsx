import Link from "next/link";

import { SHORTCUTS } from "@/lib/shortcuts";

export const metadata = { title: "Atajos · ClipForge" };

export default function AtajosPage() {
  const grupos = [...new Set(SHORTCUTS.map((s) => s.group))].filter((g) => g !== "Ir a");
  const irA = SHORTCUTS.filter((s) => s.group === "Ir a");

  return (
    <div>
      <h1 style={{ margin: 0 }}>Atajos de teclado</h1>
      <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>Para moverse rápido sin soltar el teclado.</p>

      {grupos.map((g) => (
        <div key={g} className="card" style={{ marginTop: 16, padding: 0, overflow: "hidden" }}>
          <div style={{ padding: "12px 14px", borderBottom: "1px solid var(--line)" }}><b>{g}</b></div>
          {SHORTCUTS.filter((s) => s.group === g).map((s, i) => (
            <div key={s.keys} style={{ display: "flex", alignItems: "center", gap: 12, padding: "11px 14px", borderTop: i ? "1px solid var(--line)" : undefined }}>
              <kbd className="kbd" style={{ minWidth: 108, textAlign: "center", fontSize: 12, padding: "4px 8px" }}>{s.keys}</kbd>
              <span style={{ color: "var(--muted)" }}>{s.what}</span>
            </div>
          ))}
        </div>
      ))}

      <div className="card" style={{ marginTop: 16 }}>
        <b>Ir a (pulsa G y luego la letra)</b>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 8, marginTop: 10 }}>
          {irA.map((s) => (
            <div key={s.keys} style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <kbd className="kbd">{s.keys}</kbd>
              <small style={{ color: "var(--muted)" }}>{s.what.replace("Ir a ", "")}</small>
            </div>
          ))}
        </div>
      </div>

      <p style={{ marginTop: 18, color: "var(--muted2)", fontSize: 13 }}>
        Los atajos con letra suelta se pausan mientras escribes en un campo. <Link href="/panel">Volver al panel</Link>
      </p>
    </div>
  );
}
