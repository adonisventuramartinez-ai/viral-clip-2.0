/** Puntaje viral 0-100 con color. */
export default function ScoreBadge({ score, size = 13 }: { score: number; size?: number }) {
  const n = Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
  const color = n >= 80 ? "var(--emerald2)" : n >= 60 ? "var(--cyan2)" : n >= 40 ? "var(--orange)" : "var(--red2)";
  return (
    <span title={`Puntaje viral: ${n}/100`}
      style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: size, color, fontWeight: 700 }}>
      <span aria-hidden style={{ width: 8, height: 8, borderRadius: 8, background: color, boxShadow: `0 0 8px ${color}` }} />
      {n}
    </span>
  );
}
