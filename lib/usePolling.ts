"use client";
import { useCallback, useEffect, useRef, useState } from "react";

import { fetchJSON } from "@/lib/api";

type Options = {
  /** Milisegundos entre consultas (0 = no repetir). */
  every?: number;
  /** Pausa los refrescos cuando la pestaña no está visible. */
  pauseHidden?: boolean;
  enabled?: boolean;
};

/**
 * Polling con pausa: no golpea el servidor con la pestaña en segundo plano,
 * expone refresh() para el botón manual y lastAt para mostrar "actualizado hace X".
 */
export function usePolling<T>(url: string, { every = 0, pauseHidden = true, enabled = true }: Options = {}) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [lastAt, setLastAt] = useState<number | null>(null);
  const alive = useRef(true);

  const refresh = useCallback(async () => {
    try {
      const json = await fetchJSON<T>(url);
      if (!alive.current) return;
      setData(json);
      setError("");
      setLastAt(Date.now());
    } catch (e) {
      if (alive.current) setError((e as Error).message);
    } finally {
      if (alive.current) setLoading(false);
    }
  }, [url]);

  useEffect(() => {
    alive.current = true;
    if (!enabled) return () => { alive.current = false; };
    refresh();
    if (!every) return () => { alive.current = false; };
    const t = setInterval(() => {
      if (pauseHidden && typeof document !== "undefined" && document.hidden) return;
      refresh();
    }, every);
    const onVis = () => {
      if (!document.hidden) refresh();
    };
    document.addEventListener("visibilitychange", onVis);
    return () => {
      alive.current = false;
      clearInterval(t);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [refresh, every, pauseHidden, enabled]);

  return { data, error, loading, lastAt, refresh };
}
