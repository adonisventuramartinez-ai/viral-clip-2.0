"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAV, NAV_GROUPS } from "@/lib/nav";

const I = (d: string) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
);

// La barra lateral sale de lib/nav.ts: una sola lista para el menú y el buscador (Ctrl+K).
// Así ninguna página nueva se queda sin acceso.
export default function Sidebar() {
  const path = usePathname();
  if (path === "/login") return null;
  return (
    <aside className="side">
      <div style={{ textAlign: "center", padding: "8px 0 12px", borderBottom: "1px solid var(--glass-border)", marginBottom: 8 }}>
        <div style={{ fontSize: 22, fontWeight: 800, background: "var(--grad)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent", backgroundClip: "text", letterSpacing: "-0.03em" }}>CF</div>
        <div style={{ fontSize: 9, color: "var(--muted)", letterSpacing: "0.1em", textTransform: "uppercase", marginTop: 2 }}>ClipForge</div>
      </div>
      {NAV_GROUPS.map((group) => {
        const items = NAV.filter((i) => i.group === group);
        if (!items.length) return null;
        return (
          <div key={group} style={{ marginTop: 10 }}>
            <div style={{ fontSize: 9, color: "var(--muted2)", letterSpacing: "0.12em", textTransform: "uppercase", padding: "4px 8px 6px" }}>
              {group}
            </div>
            {items.map((item) => (
              <Link key={item.href} href={item.href}
                className={path === item.href || path.startsWith(`${item.href}/`) ? "on" : ""}>
                {I(item.d)}
                {item.label}
              </Link>
            ))}
          </div>
        );
      })}
    </aside>
  );
}
