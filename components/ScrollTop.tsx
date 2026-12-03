"use client";
import { useEffect, useState } from "react";

/** Flecha flotante para volver arriba cuando la página es larga. */
export default function ScrollTop() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    const onScroll = () => setShow(window.scrollY > 600);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  if (!show) return null;
  return (
    <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      aria-label="Volver arriba" title="Volver arriba"
      style={{ position: "fixed", right: 20, bottom: 22, zIndex: 90, width: 42, height: 42, borderRadius: 21,
        border: "1px solid var(--glass-border)", background: "rgba(12,18,36,.9)", color: "var(--text)",
        cursor: "pointer", fontSize: 18, boxShadow: "0 8px 24px rgba(0,0,0,.45)", backdropFilter: "blur(8px)" }}>
      ↑
    </button>
  );
}
