// Bandeja de aprobación rápida + modo fábrica (Parte 5). Lógica pura compartida por la API y la pantalla /bandeja.
// Espeja worker/fabrica.py (normalize_rules): si cambias un límite allí, cámbialo aquí.

export const REDES = ["facebook", "instagram", "youtube"] as const;
export type Red = (typeof REDES)[number];

export type Reglas = {
  min_score: number;
  reject_below: number;
  auto_reject: boolean;
  max_risks: number;
  min_sec: number;
  max_sec: number;
  banned_words: string[];
  min_networks: number;
  networks: Red[];
  max_per_run: number;
};

export const REGLAS_BASE: Reglas = {
  min_score: 80, reject_below: 35, auto_reject: false, max_risks: 0, min_sec: 15, max_sec: 90,
  banned_words: [], min_networks: 1, networks: [...REDES], max_per_run: 10,
};

const num = (v: unknown, lo: number, hi: number, def: number): number => {
  const x = typeof v === "number" ? v : typeof v === "string" && v.trim() !== "" ? Number(v) : NaN;
  return Number.isFinite(x) ? Math.max(lo, Math.min(hi, x)) : def;
};

/** Reglas siempre válidas. Lo desconocido se ignora y lo absurdo se recorta (igual que el worker). */
export function normalizarReglas(raw: unknown): Reglas {
  const r = (raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}) as Record<string, unknown>;
  const b = REGLAS_BASE;
  let min_sec = num(r.min_sec, 1, 600, b.min_sec);
  let max_sec = num(r.max_sec, 1, 600, b.max_sec);
  if (max_sec < min_sec) { min_sec = b.min_sec; max_sec = b.max_sec; }
  const palabras = Array.isArray(r.banned_words)
    ? r.banned_words.filter((w): w is string => typeof w === "string" && w.trim() !== "").map((w) => w.trim().toLowerCase().slice(0, 40)).slice(0, 50)
    : [];
  const redes = Array.isArray(r.networks) ? Array.from(new Set(r.networks.filter((n): n is Red => (REDES as readonly string[]).includes(n as string)))) : [];
  const networks = redes.length ? redes : [...REDES];
  return {
    min_score: num(r.min_score, 0, 100, b.min_score),
    reject_below: num(r.reject_below, 0, 100, b.reject_below),
    auto_reject: r.auto_reject === true,
    max_risks: Math.trunc(num(r.max_risks, 0, 20, b.max_risks)),
    min_sec, max_sec,
    banned_words: palabras,
    min_networks: Math.trunc(num(r.min_networks, 1, networks.length, b.min_networks)),
    networks,
    max_per_run: Math.trunc(num(r.max_per_run, 1, 50, b.max_per_run)),
  };
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export type Accion =
  | { ok: true; tipo: "decidir"; decision: "approved" | "rejected"; ids: string[] }
  | { ok: true; tipo: "fabrica"; enabled?: boolean; reglas?: Reglas }
  | { ok: false; error: string };

/** Valida el POST: { decision: "aprobar"|"rechazar", ids: [uuid…] } o { fabrica: { enabled?, reglas? } }. */
export function validarAccion(b: unknown): Accion {
  const o = (b && typeof b === "object" && !Array.isArray(b) ? b : {}) as Record<string, unknown>;
  const hayDecision = "decision" in o, hayFabrica = "fabrica" in o;
  if (hayDecision === hayFabrica) return { ok: false, error: "Manda solo 'decision' o solo 'fabrica'" };
  if (hayDecision) {
    if (o.decision !== "aprobar" && o.decision !== "rechazar") return { ok: false, error: "La decisión debe ser 'aprobar' o 'rechazar'" };
    if (!Array.isArray(o.ids) || o.ids.length === 0) return { ok: false, error: "Falta elegir clips" };
    if (o.ids.length > 50) return { ok: false, error: "Máximo 50 clips por vez" };
    if (!o.ids.every((i) => typeof i === "string" && UUID.test(i))) return { ok: false, error: "Hay un clip no válido" };
    return { ok: true, tipo: "decidir", decision: o.decision === "aprobar" ? "approved" : "rejected", ids: Array.from(new Set(o.ids as string[])) };
  }
  const f = (o.fabrica && typeof o.fabrica === "object" && !Array.isArray(o.fabrica) ? o.fabrica : null) as Record<string, unknown> | null;
  if (!f) return { ok: false, error: "'fabrica' debe ser un objeto" };
  if ("enabled" in f && typeof f.enabled !== "boolean") return { ok: false, error: "'enabled' debe ser true o false" };
  if (!("enabled" in f) && !("reglas" in f)) return { ok: false, error: "Nada que cambiar" };
  return { ok: true, tipo: "fabrica", ...("enabled" in f ? { enabled: f.enabled as boolean } : {}), ...("reglas" in f ? { reglas: normalizarReglas(f.reglas) } : {}) };
}

export type DecisionFabrica = { decision?: "approve" | "review" | "reject"; reasons?: string[]; networks_ok?: string[]; at?: string } | null | undefined;

/** Texto corto de por qué un clip espera en la bandeja. */
export function motivo(f: DecisionFabrica, score: number | null, riesgos: number): string {
  if (f?.reasons && f.reasons.length) return f.reasons.join(" · ");
  if (riesgos > 0) return `${riesgos} riesgo(s) marcado(s) por la IA`;
  if (score == null) return "sin puntaje";
  return "esperando tu revisión";
}

/** Ordena la bandeja: primero lo que más vale la pena mirar (puntaje alto sin riesgos). Sin puntaje, al final. */
export function ordenarBandeja<T extends { score: number | null; riesgos: number }>(xs: T[]): T[] {
  return [...xs].sort((a, b) => {
    if ((a.score == null) !== (b.score == null)) return a.score == null ? 1 : -1;
    if (a.riesgos !== b.riesgos) return a.riesgos - b.riesgos;
    return (b.score ?? 0) - (a.score ?? 0);
  });
}

/** Siguiente posición del cursor al quitar el clip `i` de una lista de `n`. -1 si no queda nada. */
export function siguienteIndice(i: number, n: number): number {
  const quedan = n - 1;
  if (quedan <= 0) return -1;
  return Math.min(Math.max(i, 0), quedan - 1);
}
