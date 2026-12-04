"use client";
import { useEffect, useState } from "react";

import { FAVS_EVENT, isFav, toggleFav } from "@/lib/favorites";

/** Estrella para marcar un clip como favorito (se guarda en este navegador). */
export default function FavoriteButton({ id, className = "btn sm ghost", iconOnly = false }: { id: string; className?: string; iconOnly?: boolean }) {
  const [on, setOn] = useState(false);

  useEffect(() => {
    setOn(isFav(id));
    const sync = (e: Event) => {
      const d = (e as CustomEvent<{ id: string; on: boolean }>).detail;
      if (d?.id === id) setOn(d.on);
    };
    window.addEventListener(FAVS_EVENT, sync);
    return () => window.removeEventListener(FAVS_EVENT, sync);
  }, [id]);

  return (
    <button type="button" className={className} onClick={() => setOn(toggleFav(id))}
      aria-pressed={on} aria-label={on ? "Quitar de favoritos" : "Marcar como favorito"}
      title={on ? "Quitar de favoritos" : "Marcar como favorito"}
      style={{ color: on ? "#fbbf24" : undefined }}>
      {iconOnly ? (on ? "★" : "☆") : on ? "★ Favorito" : "☆ Favorito"}
    </button>
  );
}
