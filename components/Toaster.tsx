"use client";
import { useEffect, useState } from "react";

import { TOAST_EVENT, type ToastItem } from "@/lib/toast";

const COLORS: Record<ToastItem["kind"], { bg: string; border: string; icon: string }> = {
  info: { bg: "rgba(12,18,36,.96)", border: "rgba(99,102,241,.55)", icon: "ℹ️" },
  ok: { bg: "rgba(6,32,24,.96)", border: "rgba(16,185,129,.55)", icon: "✅" },
  warn: { bg: "rgba(40,28,6,.96)", border: "rgba(245,158,11,.55)", icon: "⚠️" },
  error: { bg: "rgba(40,8,18,.96)", border: "rgba(244,63,94,.55)", icon: "⛔" },
};

export default function Toaster() {
  const [items, setItems] = useState<ToastItem[]>([]);

  useEffect(() => {
    function onToast(e: Event) {
      const item = (e as CustomEvent<ToastItem>).detail;
      if (!item) return;
      setItems((prev) => [...prev.slice(-4), item]);
      setTimeout(() => setItems((prev) => prev.filter((x) => x.id !== item.id)), item.ms);
    }
    window.addEventListener(TOAST_EVENT, onToast);
    return () => window.removeEventListener(TOAST_EVENT, onToast);
  }, []);

  if (items.length === 0) return null;
  return (
    <div aria-live="polite" aria-atomic="false"
      style={{ position: "fixed", right: 18, bottom: 18, zIndex: 300, display: "grid", gap: 8, width: "min(360px, 92vw)" }}>
      {items.map((t) => {
        const c = COLORS[t.kind];
        return (
          <div key={t.id} role="status"
            onClick={() => setItems((prev) => prev.filter((x) => x.id !== t.id))}
            style={{ display: "flex", gap: 10, alignItems: "flex-start", padding: "11px 13px", borderRadius: 12,
              background: c.bg, border: `1px solid ${c.border}`, boxShadow: "0 12px 32px rgba(0,0,0,.5)",
              color: "var(--text)", fontSize: 13, lineHeight: 1.35, cursor: "pointer", backdropFilter: "blur(8px)" }}>
            <span aria-hidden>{c.icon}</span>
            <span style={{ flex: 1 }}>{t.text}</span>
          </div>
        );
      })}
    </div>
  );
}
