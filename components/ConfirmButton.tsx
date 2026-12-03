"use client";
import { useState } from "react";

/** Botón de dos pasos: el primero pregunta, el segundo ejecuta. Evita borrar sin querer. */
export default function ConfirmButton({ onConfirm, children, confirmText = "¿Seguro? Pulsa otra vez", className = "btn sm ghost danger", disabled }: {
  onConfirm: () => void | Promise<void>;
  children: React.ReactNode;
  confirmText?: string;
  className?: string;
  disabled?: boolean;
}) {
  const [armado, setArmado] = useState(false);
  const [busy, setBusy] = useState(false);

  async function click() {
    if (!armado) {
      setArmado(true);
      setTimeout(() => setArmado(false), 4000);
      return;
    }
    setBusy(true);
    try { await onConfirm(); } finally { setBusy(false); setArmado(false); }
  }

  return (
    <button type="button" className={className} onClick={click} disabled={disabled || busy}
      data-armed={armado || undefined}>
      {busy ? "Un momento…" : armado ? confirmText : children}
    </button>
  );
}
