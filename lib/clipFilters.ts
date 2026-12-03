import type { Clip } from "./types";
import { matches } from "./sort";

export type StatusFilter = "all" | "publicado" | "programado" | "sin_publicar";
export type LengthFilter = "all" | "short" | "medium" | "long";

export function clipStatus(c: Clip): Exclude<StatusFilter, "all"> {
  if (c.publishStatus === "published") return "publicado";
  if (c.publishStatus === "scheduled") return "programado";
  return "sin_publicar";
}

export function clipLength(c: Clip): Exclude<LengthFilter, "all"> {
  const s = Number(c.seconds ?? 0);
  if (s < 30) return "short";
  if (s <= 90) return "medium";
  return "long";
}

export function filterClips(
  clips: Clip[],
  opts: {
    q?: string;
    minScore?: number;
    status?: StatusFilter;
    length?: LengthFilter;
    onlyFav?: boolean;
    favs?: Set<string>;
  } = {}
): Clip[] {
  const { q = "", minScore = 0, status = "all", length = "all", onlyFav = false, favs } = opts;
  return clips.filter((c) => {
    if (Number(c.score) < minScore) return false;
    if (status !== "all" && clipStatus(c) !== status) return false;
    if (length !== "all" && clipLength(c) !== length) return false;
    if (onlyFav && !(favs?.has(c.id) ?? false)) return false;
    return matches(q, c.title, c.reason, c.description, (c.hashtags || []).join(" "), c.pack?.tiktok?.caption);
  });
}

export function countBy<T>(rows: T[], key: (r: T) => string): { key: string; n: number }[] {
  const map = new Map<string, number>();
  for (const r of rows) map.set(key(r), (map.get(key(r)) ?? 0) + 1);
  return [...map.entries()].map(([key, n]) => ({ key, n })).sort((a, b) => b.n - a.n);
}
