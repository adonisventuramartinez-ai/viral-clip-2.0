"use client";
import { useEffect, useState } from "react";

import { relativeTime } from "@/lib/format";

/** Muestra "hace 2 min" y se refresca solo cada 30 s. */
export default function RelativeTime({ iso, fallback = "nunca" }: { iso?: string | null; fallback?: string }) {
  const [texto, setTexto] = useState(() => (iso ? relativeTime(iso) : fallback));

  useEffect(() => {
    if (!iso) { setTexto(fallback); return; }
    setTexto(relativeTime(iso));
    const t = setInterval(() => setTexto(relativeTime(iso)), 30_000);
    return () => clearInterval(t);
  }, [iso, fallback]);

  return <time dateTime={iso || undefined} title={iso ? new Date(iso).toLocaleString("es-DO") : undefined}>{texto}</time>;
}
