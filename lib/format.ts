export function fmtTime(sec: number): string {
  const t = Math.floor(sec);
  const h = Math.floor(t / 3600);
  const m = Math.floor((t % 3600) / 60);
  const s = t % 60;
  const ss = String(s).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

export const STATUS_LABEL: Record<string, string> = {
  queued: "En cola",
  downloading: "Descargando el video",
  recording: "Grabando",
  transcribing: "Transcribiendo",
  analyzing: "Buscando momentos virales",
  clipping: "Creando clips",
  done: "Listo",
  error: "Error",
  stopped: "Detenido",
};

export const ACTIVE = ["queued", "downloading", "recording", "transcribing", "analyzing", "clipping"];

/** "hace 3 min", "hace 2 h", "hace 4 días"… para fechas ISO. */
export function relativeTime(iso?: string | null, now = Date.now()): string {
  if (!iso) return "nunca";
  const t = new Date(iso).getTime();
  if (!Number.isFinite(t)) return "nunca";
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 10) return "ahora mismo";
  if (s < 60) return `hace ${s} s`;
  const m = Math.round(s / 60);
  if (m < 60) return `hace ${m} min`;
  const h = Math.round(m / 60);
  if (h < 24) return `hace ${h} h`;
  const d = Math.round(h / 24);
  return d === 1 ? "ayer" : `hace ${d} días`;
}

/** 12800 → "12,8 mil"; 1500000 → "1,5 M". */
export function compact(n: number): string {
  const v = Number(n) || 0;
  if (Math.abs(v) < 1000) return String(Math.round(v));
  if (Math.abs(v) < 1_000_000) return `${(v / 1000).toFixed(1).replace(".", ",")} mil`;
  return `${(v / 1_000_000).toFixed(1).replace(".", ",")} M`;
}

export function fmtBytes(bytes: number): string {
  const v = Number(bytes) || 0;
  if (v < 1024) return `${Math.round(v)} B`;
  if (v < 1024 ** 2) return `${(v / 1024).toFixed(1)} KB`;
  if (v < 1024 ** 3) return `${(v / 1024 ** 2).toFixed(1)} MB`;
  return `${(v / 1024 ** 3).toFixed(2)} GB`;
}
