"use client";
import { useEffect, useState } from "react";

/**
 * Aviso discreto cuando se cae la conexión.
 * Evita que el usuario crea que un botón «no hace nada» mientras está sin red.
 */
export default function OfflineBanner() {
  const [offline, setOffline] = useState(false);
  const [volvio, setVolvio] = useState(false);

  useEffect(() => {
    const update = () => {
      const down = typeof navigator !== "undefined" && navigator.onLine === false;
      setOffline(down);
      if (!down) {
        setVolvio(true);
        setTimeout(() => setVolvio(false), 4000);
      }
    };
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  if (!offline && !volvio) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      style={{
        position: "fixed", left: "50%", bottom: 18, transform: "translateX(-50%)", zIndex: 90,
        padding: "10px 16px", borderRadius: 999, fontSize: 13, fontWeight: 600,
        background: offline ? "rgba(244,63,94,.95)" : "rgba(16,185,129,.95)", color: "#fff",
        boxShadow: "0 10px 30px rgba(0,0,0,.35)", pointerEvents: "none", whiteSpace: "nowrap",
      }}
    >
      {offline ? "Sin conexión · los cambios no se guardarán hasta que vuelvas" : "Conexión recuperada"}
    </div>
  );
}
