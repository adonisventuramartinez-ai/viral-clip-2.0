"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

/** Pie discreto con versión desplegada y enlaces útiles. */
export default function AppFooter() {
  const path = usePathname();
  const [info, setInfo] = useState<{ commit?: string; env?: string } | null>(null);

  useEffect(() => {
    if (path === "/login") return;
    let alive = true;
    fetch("/api/version", { cache: "no-store" })
      .then((r) => r.json())
      .then((j) => { if (alive) setInfo(j); })
      .catch(() => null);
    return () => { alive = false; };
  }, [path]);

  if (path === "/login") return null;

  return (
    <footer style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between",
      marginTop: 28, paddingTop: 14, borderTop: "1px solid var(--line)", color: "var(--muted2)", fontSize: 12 }}>
      <span>
        ClipForge 2.0 · <code>{info?.commit || "local"}</code>
        {info?.env ? ` · ${info.env}` : ""}
      </span>
      <span style={{ display: "flex", gap: 14 }}>
        <Link href="/atajos" style={{ color: "inherit" }}>Atajos</Link>
        <Link href="/salud" style={{ color: "inherit" }}>Salud</Link>
        <Link href="/ayuda" style={{ color: "inherit" }}>Ayuda</Link>
      </span>
    </footer>
  );
}
