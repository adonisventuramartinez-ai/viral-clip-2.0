// Herramientas virales que no necesitan IA: captions de La Casa Alofoke, ideas y score.
// Reglas del proyecto: caption con sentido + hashtags fijos + tema; sin #fyp/#viral/#shorts.

export const FIJOS = ["#lacasadealofoque3", "#casaalofoque"] as const;
export const PROHIBIDOS = ["#fyp", "#foryou", "#viral", "#shorts", "#parati", "#paratí"] as const;

export type TemaId = "misterio" | "historia" | "ciencia" | "dinero" | "3d" | "cine" | "general";

export type Tema = {
  id: TemaId;
  label: string;
  emoji: string;
  tags: string[];
  formatos: string[];
};

export const TEMAS: Tema[] = [
  { id: "misterio", label: "Misterio", emoji: "🕯️", tags: ["#misterio", "#enigmas", "#historiasreales", "#noexplicado"], formatos: ["misterio"] },
  { id: "historia", label: "Historia", emoji: "📜", tags: ["#historia", "#datoshistoricos", "#pasado", "#curiosidades"], formatos: ["historia"] },
  { id: "ciencia", label: "Ciencia", emoji: "🔬", tags: ["#ciencia", "#datoscuriosos", "#aprendeentiktok", "#sabiasque"], formatos: ["ciencia"] },
  { id: "dinero", label: "Dinero", emoji: "💵", tags: ["#dinero", "#finanzaspersonales", "#emprendimiento", "#negocios"], formatos: ["dinero"] },
  { id: "3d", label: "3D", emoji: "🧊", tags: ["#3d", "#animacion", "#render", "#arte3d"], formatos: ["3d"] },
  { id: "cine", label: "Cine IA", emoji: "🎬", tags: ["#cine", "#cineia", "#inteligenciaartificial", "#cortometraje"], formatos: ["cine"] },
  { id: "general", label: "General", emoji: "🎯", tags: ["#entretenimiento", "#parati", "#clips"], formatos: ["misterio", "historia", "ciencia", "dinero", "3d", "cine"] },
];

const ALIAS: Record<string, TemaId> = {
  misterio: "misterio", terror: "misterio", enigma: "misterio",
  historia: "historia", historico: "historia", histórico: "historia",
  ciencia: "ciencia", cientifico: "ciencia", científico: "ciencia",
  dinero: "dinero", finanzas: "dinero", negocio: "dinero", negocios: "dinero",
  "3d": "3d", tresd: "3d", animacion: "3d", animación: "3d",
  cine: "cine", pelicula: "cine", película: "cine", ia: "cine",
};

/** Adivina el tema a partir de lo que escribió el usuario. */
export function temaDe(texto: string): Tema {
  const t = texto.toLowerCase();
  for (const [k, id] of Object.entries(ALIAS)) {
    if (t.includes(k)) return TEMAS.find((x) => x.id === id) || TEMAS[TEMAS.length - 1];
  }
  return TEMAS[TEMAS.length - 1];
}

/** Limpia hashtags prohibidos y duplicados, conservando el orden. */
export function limpiarTags(tags: string[]): string[] {
  const out: string[] = [];
  const vistos = new Set<string>();
  for (const raw of tags) {
    const tag = raw.trim().startsWith("#") ? raw.trim() : `#${raw.trim()}`;
    const key = tag.toLowerCase().replace(/[^#a-z0-9áéíóúñü]/gi, "");
    if (!key || key === "#") continue;
    if ((PROHIBIDOS as readonly string[]).includes(key)) continue;
    if (vistos.has(key)) continue;
    vistos.add(key);
    out.push(tag);
  }
  return out;
}

/**
 * Caption del directo:
 *  - una frase corta con sentido (la que escribe el usuario, limpia),
 *  - si aparece Monchy o Cadena, se nombra,
 *  - hashtags fijos y del tema,
 *  - nunca #fyp/#viral/#shorts.
 */
export function buildCaption(opts: { frase: string; tema?: string; monchy?: boolean; cadena?: boolean; extra?: string }): string {
  const tema = temaDe(opts.tema || opts.frase || "");
  const frase = opts.frase.trim().replace(/\s+/g, " ");
  const nombres = [opts.monchy ? "Monchy" : "", opts.cadena ? "Cadena" : ""].filter(Boolean);
  const conNombres = frase && nombres.length && !nombres.every((n) => frase.toLowerCase().includes(n.toLowerCase()))
    ? `${frase} · ${nombres.join(" y ")}`
    : frase;
  const extra = (opts.extra || "")
    .split(/[\s,]+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => (s.startsWith("#") ? s : `#${s}`));
  const tags = limpiarTags([...FIJOS, ...tema.tags.slice(0, 3), ...extra]);
  return [conNombres, tags.join(" ")].filter(Boolean).join("\n\n");
}

export type IdeaFormato = "misterio" | "historia" | "ciencia" | "dinero" | "3d" | "cine";

const PLANTILLAS: Record<IdeaFormato, string[]> = {
  misterio: [
    "Un detalle que todos vieron y nadie entendió: {tema}. ¿Qué pasó realmente?",
    "La versión oficial dice una cosa; los archivos dicen otra. Hoy: {tema}.",
    "Tres personas contaron lo mismo sobre {tema}. No se conocían.",
    "Lo que encontraron buscando {tema} no debía estar ahí.",
  ],
  historia: [
    "Esto pasó con {tema} y casi nadie lo cuenta en las escuelas.",
    "El error que cambió la historia de {tema} para siempre.",
    "Un documento de hace 100 años menciona {tema}. Y no cuadra.",
    "La decisión más cara de la historia empezó con {tema}.",
  ],
  ciencia: [
    "Tu cuerpo hace esto cada vez que piensas en {tema}.",
    "La ciencia acaba de explicar {tema} y no es lo que creías.",
    "Si {tema} te parece simple, mira lo que pasa a escala atómica.",
    "Un experimento con {tema} rompió lo que dábamos por hecho.",
  ],
  dinero: [
    "Nadie te explica esto sobre {tema} y te está costando dinero.",
    "Con $10 y {tema} se puede empezar. El problema es el orden.",
    "El error de {tema} que casi todos cometen el primer mes.",
    "Así se ve {tema} cuando lo haces bien desde el principio.",
  ],
  "3d": [
    "Esto es {tema} en 3D: cada pieza se mueve de verdad.",
    "Un viaje dentro de {tema}, sin salir de la pantalla.",
    "Así se arma {tema} pieza por pieza. Mira el final.",
    "La cámara entra en {tema}. Lo que sigue no es un render estático.",
  ],
  cine: [
    "Un corto sobre {tema}. 30 segundos. Sin una sola cara.",
    "La última escena de {tema} cambia todo lo anterior.",
    "Si {tema} fuera una película, empezaría así.",
    "Una historia de {tema} contada solo con imágenes y voz.",
  ],
};

/** Ideas de gancho por formato. Devuelve 8 (4 plantillas x 2 variantes de tema). */
export function ideasFor(formato: IdeaFormato, tema: string): string[] {
  const t = tema.trim() || "el tema";
  const base = PLANTILLAS[formato] || PLANTILLAS.misterio;
  const out = base.map((p) => p.replace(/\{tema\}/g, t));
  const emojis = ["🔥", "👀", "🧠", "⏳"];
  return [...out, ...out.map((p, i) => `${emojis[i % emojis.length]} ${p}`)];
}

export type ScoreInput = {
  seconds: number;
  hook: number;      // 0-100: fuerza del gancho
  claridad: number;  // 0-100: se entiende sin contexto
  emocion: number;   // 0-100: risa, miedo, sorpresa…
  cierre: number;    // 0-100: llamada a la acción / remate
};

export type PlanSlot = {
  dia: string;
  fecha: string;
  formato: IdeaFormato;
  idea: string;
  hora: string;
};

const DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"];

/**
 * Plan de 7 días: reparte los formatos elegidos y saca una idea distinta por hueco.
 * No publica nada; solo ordena el trabajo para no improvisar cada día.
 */
export function planSemanal(opts: {
  formatos: IdeaFormato[];
  tema?: string;
  porDia?: number;
  hora?: string;
  desde?: Date;
}): PlanSlot[] {
  const formatos = opts.formatos.length ? opts.formatos : (["misterio"] as IdeaFormato[]);
  const porDia = Math.max(1, Math.min(3, opts.porDia ?? 2));
  const hora = opts.hora || "19:00";
  const desde = opts.desde ?? new Date();
  const out: PlanSlot[] = [];
  let n = 0;
  for (let d = 0; d < 7; d++) {
    const fecha = new Date(desde.getFullYear(), desde.getMonth(), desde.getDate() + d);
    for (let k = 0; k < porDia; k++) {
      const formato = formatos[n % formatos.length];
      const ideas = ideasFor(formato, opts.tema || "");
      const idea = ideas[n % ideas.length];
      out.push({
        dia: DIAS[fecha.getDay() === 0 ? 6 : fecha.getDay() - 1],
        fecha: fecha.toISOString().slice(0, 10),
        formato,
        idea,
        hora,
      });
      n++;
    }
  }
  return out;
}

/** Estimador simple (no promete viralidad): mezcla duración y cuatro señales. */
export function estimateScore({ seconds, hook, claridad, emocion, cierre }: ScoreInput) {
  const dur = Number(seconds) || 0;
  // Ventana ideal 18-45 s; fuera de eso baja suave.
  const durFactor = dur <= 0 ? 0.7
    : dur < 12 ? 0.72
    : dur < 18 ? 0.9
    : dur <= 45 ? 1
    : dur <= 75 ? 0.9
    : dur <= 120 ? 0.78
    : 0.62;
  const señales = (hook * 0.34 + claridad * 0.24 + emocion * 0.26 + cierre * 0.16);
  const score = Math.round(Math.max(0, Math.min(100, señales * durFactor)));
  const tips: string[] = [];
  if (hook < 70) tips.push("El gancho debe resolver el «por qué sigo viendo» en los primeros 2 segundos.");
  if (claridad < 70) tips.push("Quita contexto que no se entienda sin haber visto el video original.");
  if (emocion < 70) tips.push("Sube la emoción: sorpresa, tensión o humor; lo neutro no se comparte.");
  if (cierre < 60) tips.push("Cierra con una frase que invite a comentar o a ver la parte 2.");
  if (dur > 75) tips.push("Para Reels/Shorts, prueba cortar a 30-45 s y dejar el resto para otra parte.");
  if (dur > 0 && dur < 15) tips.push("Muy corto: da tiempo a que el gancho respire (18-30 s suele funcionar mejor).");
  if (tips.length === 0) tips.push("Buen equilibrio. Prueba dos miniaturas y dos títulos distintos.");
  return { score, durFactor, tips };
}
