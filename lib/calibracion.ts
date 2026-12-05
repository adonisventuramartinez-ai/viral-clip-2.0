// Calibración del score viral + A/B de ganchos (Parte 4): lógica pura que comparten la API y la pantalla /calibracion.

export type Banda = { band: string; clips: number; ratio: number | null };
export type Informe = {
  clips: number;
  need: number;
  baseline_rho: number;
  cv_rho: number | null;
  p_value?: number | null;
  accepted: boolean;
  reason: string;
  bands: Banda[];
  generated_at?: string;
};
export type Experimento = {
  id: string;
  clip_a: string;
  clip_b: string | null;
  hook_b: string | null;
  angulo_b: string | null;
  estado: "pendiente" | "abierto" | "cerrado" | "error";
  ganador: "A" | "B" | "empate" | null;
  mejora: number | null;
  error: string | null;
  creado_en: string;
};

export type Veredicto = { tono: "espera" | "sin-senal" | "listo"; titulo: string; texto: string; falta: number };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const esUuid = (v: unknown): v is string => typeof v === "string" && UUID.test(v);

/** Valida el cuerpo del POST: o { aplicar: boolean } o { experimento: uuid de clip }. Nunca las dos a la vez. */
export function validarAccion(b: unknown): { ok: true; aplicar: boolean } | { ok: true; experimento: string } | { ok: false; error: string } {
  const o = (b && typeof b === "object" ? b : {}) as Record<string, unknown>;
  const tieneAplicar = "aplicar" in o;
  const tieneExp = "experimento" in o;
  if (tieneAplicar === tieneExp) return { ok: false, error: "Manda solo 'aplicar' o solo 'experimento'" };
  if (tieneAplicar) {
    if (typeof o.aplicar !== "boolean") return { ok: false, error: "'aplicar' debe ser true o false" };
    return { ok: true, aplicar: o.aplicar };
  }
  if (!esUuid(o.experimento)) return { ok: false, error: "Clip no válido" };
  return { ok: true, experimento: o.experimento };
}

/** Qué decirle a la persona según el informe. Sin dramatizar: con pocos datos, lo dice claro. */
export function veredicto(inf: Informe | null | undefined): Veredicto {
  if (!inf) return { tono: "espera", titulo: "Todavía no hay informe", texto: "El worker lo calcula solo cada 6 horas cuando hay publicaciones con números.", falta: 0 };
  if (inf.clips < inf.need) {
    const falta = inf.need - inf.clips;
    return { tono: "espera", titulo: "Aún faltan datos", texto: `Hay ${inf.clips} clips publicados con 2+ días de números; hacen falta ${inf.need}. Faltan ${falta}.`, falta };
  }
  if (!inf.accepted) return { tono: "sin-senal", titulo: "El score actual está bien", texto: inf.reason, falta: 0 };
  return { tono: "listo", titulo: "Hay una mejora real", texto: inf.reason, falta: 0 };
}

/** Texto corto de una correlación (−1 a 1) para no obligar a nadie a saber qué es Spearman. */
export function describirRho(r: number | null | undefined): string {
  if (r == null || Number.isNaN(r)) return "sin datos";
  const a = Math.abs(r);
  const fuerza = a < 0.1 ? "casi nula" : a < 0.3 ? "débil" : a < 0.5 ? "moderada" : "fuerte";
  return r < -0.1 ? `${fuerza} pero al revés` : fuerza;
}

export function etiquetaAngulo(a: string | null | undefined): string {
  const m: Record<string, string> = { pregunta: "Pregunta", numero: "Número", contradiccion: "Contradicción", promesa: "Promesa", curiosidad: "Curiosidad" };
  return (a && m[a]) || "—";
}

export function etiquetaResultado(e: Pick<Experimento, "estado" | "ganador" | "mejora">): string {
  if (e.estado === "pendiente") return "Esperando al worker";
  if (e.estado === "error") return "Falló";
  if (e.estado === "abierto") return "Midiendo (hacen falta 2 días de números)";
  if (e.ganador === "B") return `Ganó el gancho nuevo (+${Math.round((e.mejora ?? 0) * 100)} %)`;
  if (e.ganador === "A") return `Ganó el original (+${Math.round((e.mejora ?? 0) * 100)} %)`;
  return "Empate: sin ventaja clara";
}
