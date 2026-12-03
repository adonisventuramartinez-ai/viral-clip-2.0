// Búsqueda y ordenamiento compartidos por biblioteca, cola y panel.

export type Dir = "asc" | "desc";

export function normalize(s: unknown): string {
  return String(s ?? "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
}

/** true si TODAS las palabras del término aparecen en alguno de los campos. */
export function matches(query: string, ...fields: (string | number | null | undefined)[]): boolean {
  const term = normalize(query);
  if (!term) return true;
  const hay = normalize(fields.filter((f) => f !== null && f !== undefined).join(" "));
  return term.split(/\s+/).every((w) => hay.includes(w));
}

export function sortBy<T>(rows: T[], pick: (r: T) => number | string, dir: Dir = "desc"): T[] {
  const sign = dir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const x = pick(a);
    const y = pick(b);
    if (typeof x === "number" && typeof y === "number") return (x - y) * sign;
    return String(x).localeCompare(String(y), "es") * sign;
  });
}

export function debounce<A extends unknown[]>(fn: (...args: A) => void, ms = 250) {
  let t: ReturnType<typeof setTimeout> | null = null;
  const wrapped = (...args: A) => {
    if (t) clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
  wrapped.cancel = () => { if (t) clearTimeout(t); };
  return wrapped;
}

/** Agrupa por una clave calculada: { clave: filas[] }. */
export function groupBy<T>(rows: T[], key: (r: T) => string): Record<string, T[]> {
  const out: Record<string, T[]> = {};
  for (const r of rows) {
    const k = key(r);
    (out[k] ||= []).push(r);
  }
  return out;
}
