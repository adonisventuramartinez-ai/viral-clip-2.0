import Link from "next/link";

/** Bloque de "no hay nada todavía" con una acción clara. */
export default function EmptyState({ icon = "🎬", title, hint, href, cta }: {
  icon?: string;
  title: string;
  hint?: string;
  href?: string;
  cta?: string;
}) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "38px 22px", marginTop: 16 }}>
      <div style={{ fontSize: 40, lineHeight: 1 }}>{icon}</div>
      <b style={{ display: "block", fontSize: 18, marginTop: 10 }}>{title}</b>
      {hint && <p style={{ color: "var(--muted)", maxWidth: 460, margin: "8px auto 0", lineHeight: 1.5 }}>{hint}</p>}
      {href && cta && <Link href={href} className="btn" style={{ marginTop: 16 }}>{cta}</Link>}
    </div>
  );
}
