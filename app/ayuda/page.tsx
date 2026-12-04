import Link from "next/link";

export const metadata = { title: "Ayuda · ClipForge" };

const PASOS = [
  { href: "/laboratorio", label: "Laboratorio viral", text: "Saca el gancho, el título, el guion y el caption antes de grabar." },
  { href: "/miniaturas", label: "Miniaturas 9:16", text: "Genera la portada a 1080×1920 con la paleta del formato." },
  { href: "/crear-ia", label: "Crear con IA", text: "Short desde un prompt, o analiza un video/directo en Crear / Analizar." },
  { href: "/biblioteca", label: "Biblioteca", text: "Revisa los clips, marca favoritos y ajusta lo que haga falta." },
  { href: "/comparar", label: "Comparar clips", text: "Pon hasta 4 lado a lado y publica primero el de mejor score." },
  { href: "/programas", label: "Programas o Calendario", text: "Elige hora y revisa la semana completa antes de publicar." },
  { href: "/panel", label: "Centro de mando", text: "Confirma que el worker está vivo y que no hay errores en cola." },
  { href: "/trabajos", label: "Trabajos del worker", text: "Si algo falló, mira el error y reintenta. Los directos no se tocan." },
];

const FAQ: { q: string; a: string; href?: string; cta?: string }[] = [
  {
    q: "¿Cómo creo clips de un video?",
    a: "En Crear pega el link, elige cuántos clips y la calidad, y toca Analizar video. El worker descarga, transcribe y corta; el resultado aparece en la Biblioteca.",
    href: "/crear", cta: "Ir a Crear",
  },
  {
    q: "¿Cómo funciona En vivo?",
    a: "Pega el link de un directo de YouTube, Twitch o Kick. La app graba, transcribe y busca momentos virales cada pocos minutos, usando también el chat.",
    href: "/en-vivo", cta: "Abrir En vivo",
  },
  {
    q: "¿Qué significa el % viral?",
    a: "Es una estimación según gancho, emoción, reacción del chat y claridad del clip. No promete viralidad: sirve para ordenar cuál revisar primero.",
  },
  {
    q: "¿Cómo se publica el directo?",
    a: "Siempre con MONEY TOOLS. Nunca uses Publicador Múltiple. El caption lleva una frase corta con sentido, los hashtags de la casa y los del tema; sin #fyp, #viral ni #shorts.",
    href: "/autopiloto", cta: "Ver piloto automático",
  },
  {
    q: "¿Qué es Pasar a narrado?",
    a: "Crea una versión con voz narrando el contexto encima del clip. Útil cuando el momento se entiende mejor con una explicación corta.",
  },
  {
    q: "¿Qué es Transformar?",
    a: "Convierte un video externo (TikTok, Instagram, MP4) en un clip vertical 1080×1920 con voz narradora, contexto, dramómetro, encuesta A/B y logo.",
    href: "/crear", cta: "Transformar un video",
  },
  {
    q: "¿Qué es Crear con IA?",
    a: "Genera un video corto desde un prompt de texto. Elige estilo (realista, anime, cyberpunk, cartoon, 3D) y música opcional. Necesita HF_TOKEN en worker/.env.",
    href: "/crear-ia", cta: "Crear con IA",
  },
  {
    q: "El worker aparece apagado o lento, ¿qué hago?",
    a: "Mira el chip de la barra superior y entra a Salud del sistema. Si el latido tiene más de 2 minutos, revisa el contenedor clipforge-worker; no lo recrees sin necesidad.",
    href: "/salud", cta: "Salud del sistema",
  },
  {
    q: "Un trabajo quedó colgado o dio error, ¿qué hago?",
    a: "Entra a Trabajos del worker: ves qué está corriendo, el error exacto y puedes reintentar o borrar. Los directos (record) no se reintentan desde ahí para no grabar dos veces. Para colgados usa Reencolar en el Centro de mando.",
    href: "/trabajos", cta: "Ver trabajos",
  },
  {
    q: "¿Dónde están los atajos de teclado?",
    a: "En Atajos, o pulsa G y luego una letra. Ctrl/⌘ + K abre el buscador global en cualquier pantalla.",
    href: "/atajos", cta: "Ver atajos",
  },
];

export default function Ayuda() {
  return (
    <div>
      <h1 style={{ margin: 0 }}>Ayuda</h1>
      <p style={{ color: "var(--muted)", margin: "6px 0 0" }}>
        Flujo recomendado y respuestas rápidas. Si algo no cuadra, empieza por{" "}
        <Link href="/salud">Salud del sistema</Link>.
      </p>

      <div className="card" style={{ marginTop: 18 }}>
        <b>Flujo recomendado</b>
        <div style={{ display: "grid", gap: 10, marginTop: 12 }}>
          {PASOS.map((p, i) => (
            <div key={p.href} style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
              <span aria-hidden style={{
                width: 26, height: 26, borderRadius: 13, display: "grid", placeItems: "center",
                background: "rgba(99,102,241,.18)", color: "var(--violet)", fontWeight: 800, fontSize: 13, flex: "0 0 auto",
              }}>{i + 1}</span>
              <div>
                <Link href={p.href} style={{ fontWeight: 600 }}>{p.label}</Link>
                <div style={{ color: "var(--muted)", fontSize: 13, lineHeight: 1.45 }}>{p.text}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid2" style={{ marginTop: 16 }}>
        {FAQ.map((f) => (
          <div key={f.q} className="card">
            <h4 style={{ margin: 0 }}>{f.q}</h4>
            <p style={{ color: "var(--muted)", marginTop: 8, lineHeight: 1.55, fontSize: 14 }}>{f.a}</p>
            {f.href && f.cta && <Link href={f.href} className="btn sm ghost">{f.cta}</Link>}
          </div>
        ))}
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <b>Reglas de la casa</b>
        <ul style={{ color: "var(--muted)", margin: "8px 0 0", paddingLeft: 18, lineHeight: 1.6, fontSize: 14 }}>
          <li>Publicar con <b>MONEY TOOLS</b>; nunca con Publicador Múltiple.</li>
          <li>Caption con sentido + <code>#lacasadealofoque3</code> y <code>#casaalofoque</code> + hashtags del tema.</li>
          <li>Nada de <code>#fyp</code>, <code>#viral</code> ni <code>#shorts</code>.</li>
          <li>No exponer llaves, tokens ni contraseñas en capturas o mensajes.</li>
          <li>Un solo <code>clipforge-worker</code> healthy; evitar reinicios y recreaciones sin motivo.</li>
        </ul>
      </div>
    </div>
  );
}
