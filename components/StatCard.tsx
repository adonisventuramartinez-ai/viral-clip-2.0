import Link from "next/link";

/** Tarjeta de número grande para dashboards. */
export default function StatCard({ label, value, hint, href, tone = "violet" }: {
  label: string;
  value: string | number;
  hint?: string;
  href?: string;
  tone?: "violet" | "cyan" | "green" | "orange" | "red";
}) {
  const colors: Record<string, string> = {
    violet: "var(--violet2)", cyan: "var(--cyan2)", green: "var(--emerald2)",
    orange: "var(--orange)", red: "var(--red2)",
  };
  const body = (
    <div className="stat" style={{ height: "100%" }}>
      <span style={{ color: "var(--muted)", fontSize: 12, letterSpacing: ".04em", textTransform: "uppercase" }}>{label}</span>
      <b style={{ color: colors[tone], fontSize: 30, lineHeight: 1.1, marginTop: 4 }}>{value}</b>
      {hint && <small style={{ color: "var(--muted2)" }}>{hint}</small>}
    </div>
  );
  return href ? <Link href={href} style={{ textDecoration: "none", color: "inherit" }}>{body}</Link> : body;
}
