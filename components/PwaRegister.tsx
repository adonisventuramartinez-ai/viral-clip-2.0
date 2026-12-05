"use client";
import { useEffect } from "react";

/** Registra el service worker (PWA) una sola vez, sin romper nada si el navegador no lo soporta. */
export default function PwaRegister() {
  useEffect(() => {
    if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) return;
    const go = () => navigator.serviceWorker.register("/sw").catch(() => {});
    if (document.readyState === "complete") go();
    else window.addEventListener("load", go, { once: true });
  }, []);
  return null;
}
