// Favoritos de clips en el navegador. Sirven para filtrar rápido sin tocar la base.
const KEY = "cf_favs";
export const FAVS_EVENT = "cf-favs";

export function getFavs(): Set<string> {
  try {
    const raw = localStorage.getItem(KEY);
    const arr = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(arr) ? arr.map(String) : []);
  } catch {
    return new Set();
  }
}

export function isFav(id: string): boolean {
  return getFavs().has(id);
}

export function toggleFav(id: string): boolean {
  const favs = getFavs();
  const on = !favs.has(id);
  if (on) favs.add(id);
  else favs.delete(id);
  try {
    localStorage.setItem(KEY, JSON.stringify([...favs]));
    window.dispatchEvent(new CustomEvent(FAVS_EVENT, { detail: { id, on } }));
  } catch {
    /* almacenamiento lleno o bloqueado */
  }
  return on;
}
