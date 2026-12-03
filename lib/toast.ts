// Avisos flotantes (toasts) sin librerías: un evento global y un componente que escucha.
export type ToastKind = "info" | "ok" | "error" | "warn";

export type ToastItem = { id: number; kind: ToastKind; text: string; ms: number };

export const TOAST_EVENT = "cf-toast";

let seq = 0;

type ToastFn = ((text: string, kind?: ToastKind, ms?: number) => void) & {
  ok: (text: string, ms?: number) => void;
  error: (text: string, ms?: number) => void;
  warn: (text: string, ms?: number) => void;
  info: (text: string, ms?: number) => void;
};

function emitir(text: string, kind: ToastKind = "info", ms = 3800) {
  if (typeof window === "undefined") return;
  const item: ToastItem = { id: ++seq, kind, text: String(text).slice(0, 220), ms };
  window.dispatchEvent(new CustomEvent<ToastItem>(TOAST_EVENT, { detail: item }));
}

export const toast = emitir as ToastFn;

toast.ok = (text: string, ms?: number) => emitir(text, "ok", ms);
toast.error = (text: string, ms?: number) => emitir(text, "error", ms);
toast.warn = (text: string, ms?: number) => emitir(text, "warn", ms);
toast.info = (text: string, ms?: number) => emitir(text, "info", ms);

export default toast;
