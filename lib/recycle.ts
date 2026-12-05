// Reciclaje inteligente: misma lógica que worker/recycle.py, para la web.
export type Stat = { views?: number | null; likes?: number | null; comments?: number | null; shares?: number | null };
export type Candidate = {
  id: string;
  title: string | null;
  viral_score: number | null;
  viral?: { hooks?: unknown[] } | null;
  created_at: string;
  stats?: Stat;
};
export type Pick = { clipId: string; title: string; views: number; engagement: number; motivo: string; score: number | null };

export const engagement = (s: Stat = {}) =>
  Number(s.views ?? 0) + 3 * Number(s.likes ?? 0) + 8 * Number(s.comments ?? 0) + 10 * Number(s.shares ?? 0);

export function eligible(rows: Candidate[], now = new Date(), days = 7, minViews = 200, maxItems = 20): Pick[] {
  const cutoff = now.getTime() - Math.max(1, days) * 86_400_000;
  const out: Pick[] = [];
  for (const r of rows ?? []) {
    const created = new Date(r.created_at).getTime();
    const views = Number(r.stats?.views ?? 0);
    if (!Number.isFinite(created) || created > cutoff || views < minViews) continue;
    out.push({
      clipId: r.id,
      title: String(r.title ?? "").slice(0, 120),
      views,
      engagement: engagement(r.stats),
      motivo: `${views.toLocaleString("es")} vistas en ${Math.max(0, Math.floor((now.getTime() - created) / 86_400_000))} días`,
      score: r.viral_score,
    });
  }
  out.sort((a, b) => b.engagement - a.engagement || (b.score ?? 0) - (a.score ?? 0));
  return out.slice(0, Math.max(1, maxItems));
}

export function chooseHook(clip: Candidate): string {
  const title = String(clip?.title ?? "").trim();
  const hooks = Array.isArray(clip?.viral?.hooks) ? (clip!.viral!.hooks as unknown[]) : [];
  const norm = (v: string) => v.toLowerCase().replace(/\s+/g, " ").trim();
  for (const raw of hooks) {
    const h = String(raw ?? "").replace(/\s+/g, " ").trim().slice(0, 90);
    if (h.length >= 8 && norm(h) !== norm(title)) return h;
  }
  return title.slice(0, 90);
}
