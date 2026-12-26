"use client";
import { useEffect, useState } from "react";

type Fmt = "misterio" | "historia" | "ciencia" | "dinero" | "3d" | "cine" | "pixar";

const FORMATS: { id: Fmt; emoji: string; name: string; desc: string; color: string; grad: string }[] = [
  {
    id: "misterio", emoji: "🕯️", name: "Misterio",
    desc: "Casos reales, tono oscuro y un giro que deja helado. El que más rápido pega en canales nuevos.",
    color: "#ffd84d", grad: "linear-gradient(160deg,#26313c,#080b10)",
  },
  {
    id: "historia", emoji: "📜", name: "Historia",
    desc: "Hechos increíbles contados como un cuento, con recortes de papel y detalles reales.",
    color: "#e0b054", grad: "linear-gradient(160deg,#f2e6cb,#c2a97e)",
  },
  {
    id: "ciencia", emoji: "🧬", name: "Ciencia",
    desc: "«¿Qué pasaría si…?» explicado paso a paso. Fácil de escribir y muy compartible.",
    color: "#39e6ff", grad: "linear-gradient(160deg,#153458,#04070e)",
  },
  {
    id: "dinero", emoji: "💰", name: "Dinero",
    desc: "Ricos, quiebras y cifras reales. Mejor RPM y público mayor.",
    color: "#ffd15c", grad: "linear-gradient(160deg,#3a301c,#070707)",
  },
  {
    id: "3d", emoji: "🧊", name: "3D",
    desc: "Objetos 3D de verdad girando y acercándose: monedas, cerebro, átomo, planeta o teléfono según lo que cuentes.",
    color: "#ac7eff", grad: "linear-gradient(160deg,#2c1e4c,#05030a)",
  },
  {
    id: "cine", emoji: "🎬", name: "Cine IA",
    desc: "Clips de video generados con IA (gratis), cortes cada 2 s, luz cálida y personajes reales. El look de los shorts que pegan.",
    color: "#ff9f43", grad: "linear-gradient(160deg,#3b2413,#0a0603)",
  },
  {
    id: "pixar", emoji: "🧸", name: "Animación 3D",
    desc: "Cuentos en animación 3D estilo película de estudio: personaje original con ojos grandes y expresivos, luz suave y colores vivos. Video IA real, no dibujos fijos.",
    color: "#ff5d8f", grad: "linear-gradient(160deg,#3a2a7a,#ff9a5a)",
  },
];

const TEMAS: Record<Fmt, string> = {
  misterio: "El hombre que llamó a su casa desde su propio entierro",
  historia: "El estafador que vendió la Torre Eiffel dos veces",
  ciencia: "Qué pasa en tu cuerpo si dejas de dormir 7 días",
  dinero: "El millonario que quebró en 24 horas por una sola firma",
  "3d": "Cómo funciona un teléfono por dentro, explicado en 3D",
  cine: "La condenaron a girar el último engranaje de una máquina",
  pixar: "El robot de la basura que soñaba con ver las estrellas",
};

const GUION_PIXAR = {
  fmt: "pixar" as Fmt, title: "El robot que soñaba con estrellas",
  guion:
    "Cada noche, un pequeño robot recogía la basura de una ciudad que nunca lo miraba. Se llamaba Tuerca y tenía un solo sueño: ver las estrellas. Pero las luces de la ciudad eran tan fuertes que el cielo siempre estaba apagado. Una noche, Tuerca juntó latas, cables y una linterna vieja. Construyó un telescopio torcido en el techo más alto. Cuando por fin apuntó al cielo, la ciudad entera se quedó sin luz por un apagón. Y apareció el cielo más brillante que nadie había visto. Los vecinos salieron a mirar, y por primera vez saludaron al robot. A veces hace falta apagar el ruido para ver lo que brilla.",
};

const GUIONES: { fmt: Fmt; title: string; guion: string }[] = [
  GUION_PIXAR,
  {
    fmt: "misterio", title: "La llamada de las 3 AM",
    guion:
      "A las 3 de la mañana, Rosa contestó el teléfono y escuchó la voz de su hijo. El problema: su hijo llevaba cuatro horas muerto. La policía revisó la llamada y venía de un teléfono enterrado con él. Nadie supo explicarlo. Los técnicos dijeron que era imposible: la línea estaba cortada desde el entierro. Rosa guardó el teléfono en un cajón y nunca volvió a contestar. Tres años después, el mismo número volvió a sonar. Esta vez, desde su propia casa. Si te pasara, ¿contestarías?",
  },
  {
    fmt: "historia", title: "Vendió la Torre Eiffel dos veces",
    guion:
      "En 1925, un estafador vendió la Torre Eiffel. Dos veces. Victor Lustig leyó que mantener la torre costaba una fortuna y tuvo una idea. Falsificó documentos oficiales y citó a cinco magnates del metal en el hotel más lujoso de París. Les dijo que el gobierno la vendería en secreto para evitar el escándalo. André Poisson pagó una fortuna en efectivo y sobornos. Lustig huyó a Viena con el dinero. Pero un mes después volvió y la vendió otra vez. La segunda víctima estaba tan avergonzada que nunca llamó a la policía. Lustig terminó sus días en Alcatraz. Nunca subestimes a un hombre con un buen traje y una mala idea.",
  },
  {
    fmt: "ciencia", title: "7 días sin dormir",
    guion:
      "Si dejas de dormir siete días, tu cuerpo empieza a apagarse por partes. El día uno solo estás cansado. El día dos tu cuerpo baja las defensas y empiezas a ver cosas que no están. El día tres tu cerebro deja de formar recuerdos: vives en presente, sin pasado inmediato. El día cuatro aparecen temblores, sudor frío y latidos irregulares. El día cinco tu sistema inmune falla y una gripe normal se vuelve peligrosa. Ningún ser humano ha aguantado más de once días sin dormir, y no fue por voluntad: fue un récord médico. Dormir no es perder el tiempo. Es la única forma que tiene tu cerebro de limpiarse.",
  },
  {
    fmt: "dinero", title: "Quebró con 3 millones",
    guion:
      "Un hombre ganó tres millones de dólares en un año. Al año siguiente no tenía ni para el alquiler. Se llamaba Marcus y vendía cursos de inversión. El dinero entraba tan rápido que empezó a gastarlo antes de que llegara. Compró dos carros, una casa y un yate que casi no usaba. Cuando las ventas bajaron, no tenía ahorros: todo estaba en cuotas. Vendió la casa para pagar el yate. Vendió el yate para pagar los carros. En seis meses debía más de lo que había ganado. Hoy da charlas sobre finanzas y repite una frase: el dinero que no guardas, no es tuyo. ¿Tú guardas o gastas primero?",
  },
  {
    fmt: "3d", title: "Tu teléfono por dentro",
    guion:
      "Tu teléfono cabe en una mano, pero por dentro parece una ciudad pequeña. La pantalla no emite una sola imagen: enciende millones de puntos de colores diminutos. Cada punto se llama píxel y cambia de color miles de veces por segundo. Debajo está la batería, que guarda energía química y la suelta poco a poco. El chip es el cerebro: mide lo mismo que una uña y hace miles de millones de cuentas por segundo. La antena manda y recibe ondas invisibles que viajan a la velocidad de la luz. Y todo eso funciona con menos energía que una bombilla vieja. Ahora mira tu teléfono: acabas de ver lo que casi nadie ve.",
  },
  {
    fmt: "cine", title: "El último engranaje",
    guion:
      "La condenaron a girar el último engranaje de una máquina. Nadie le dijo para qué servía. Solo que si se detenía, todo se apagaba. Al principio eran turnos de ocho horas. Después fueron doce. Después ya no había turnos: había una sola mujer y un engranaje que no dejaba de pedir vueltas. Un día se detuvo a mirarlo. Dentro del metal vio su propio reflejo, envejecido, girando. Comprendió que la máquina no producía nada: solo la mantenía ocupada. Y aun así volvió a empujar. Porque el miedo a detenerse pesaba más que el cansancio.",
  },
];

const PLANTILLA = `GANCHO (0-3 s): una frase que detenga el scroll.
Ej. «Este hombre vendió la Torre Eiffel… dos veces.»

CONTEXTO (3-8 s): quién, dónde y cuándo.
Ej. «París, 1925. Victor Lustig era un estafador con buen traje.»

DESARROLLO (8-35 s): los hechos, uno por escena, con un detalle real.
Ej. «Falsificó documentos oficiales y citó a cinco magnates del metal.»

GIRO (35-45 s): la revelación que nadie esperaba.
Ej. «Pero un mes después volvió… y la vendió otra vez.»

CIERRE (45-50 s): una pregunta o frase que provoque comentar.
Ej. «¿Tú caerías?»`;

export default function CrearIA() {
  const [fmt, setFmt] = useState<Fmt>("misterio");
  const [tema, setTema] = useState("");
  const [guion, setGuion] = useState("");
  const [voice, setVoice] = useState("hombre");
  const [seconds, setSeconds] = useState(65);
  const [serie, setSerie] = useState("");
  const [episode, setEpisode] = useState(1);
  const [totalEpisodes, setTotalEpisodes] = useState(1);
  const [cta, setCta] = useState("Sigue para la próxima parte");
  const [hfCards, setHfCards] = useState(true);
  const [hfPreset, setHfPreset] = useState<"cinematic" | "punchy" | "minimal">("cinematic");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  // Modo antiguo (video generado 100% con IA)
  const [promptIA, setPromptIA] = useState("");
  const [styleIA, setStyleIA] = useState("realista");
  const [busyIA, setBusyIA] = useState(false);
  const [msgIA, setMsgIA] = useState<{ ok: boolean; text: string } | null>(null);

  async function crear(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (tema.trim().length < 4 && guion.trim().length < 20) {
      setMsg({ ok: false, text: "Escribe el tema o pega un guion." });
      return;
    }
    setBusy(true); setMsg(null);
    try {
      const res = await fetch("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind: "story_video", tema, guion, format: fmt, voice, seconds,
          serie, episode, total_episodes: totalEpisodes, cta,
          cards: hfCards, hf_preset: hfPreset,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.demo) { setMsg({ ok: true, text: data.message }); setBusy(false); return; }
      if (!res.ok) { setMsg({ ok: false, text: data.error ?? "No se pudo encolar el short." }); setBusy(false); return; }
      window.location.href = "/biblioteca";
    } catch {
      setMsg({ ok: false, text: "No se pudo conectar con el servidor." });
      setBusy(false);
    }
  }

  async function crearIA(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (promptIA.trim().length < 5) { setMsgIA({ ok: false, text: "Escribe una descripción de al menos 5 caracteres." }); return; }
    setBusyIA(true); setMsgIA(null);
    try {
      const res = await fetch("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind: "text_to_video", prompt: promptIA, style: styleIA, music: true,
          cards: hfCards, hf_preset: hfPreset,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.demo) { setMsgIA({ ok: true, text: data.message }); setBusyIA(false); return; }
      if (!res.ok) { setMsgIA({ ok: false, text: data.error ?? "No se pudo encolar el video." }); setBusyIA(false); return; }
      window.location.href = "/biblioteca";
    } catch {
      setMsgIA({ ok: false, text: "No se pudo conectar con el servidor." });
      setBusyIA(false);
    }
  }

  const activo = FORMATS.find((f) => f.id === fmt)!;

    return (
    <>
      <div className="hero-pro">
        <div className="eyebrow">Crear videos 3D / historias / explicativos</div>
        <h1>Crear con IA (modo pro)</h1>
        <p>Convierte un tema en un video vertical listo para publicar: guion, voz, escenas, subt?tulos, CTA y serie por cap?tulos.</p>
        <div className="toolbar" style={{marginTop:12}}>
          <span className="badge">3D / Cine / Historia</span>
          <span className="badge green">Guion autom?tico</span>
          <span className="badge orange">Serie + CTA</span>
        </div>
      </div>
      <div className="stepper">
        <div className="step"><div className="n">1</div><div className="t">Tema</div><div className="d">Escribe la idea o hook.</div></div>
        <div className="step"><div className="n">2</div><div className="t">Guion</div><div className="d">Genera 3 opciones y elige.</div></div>
        <div className="step"><div className="n">3</div><div className="t">Formato</div><div className="d">3D, historia, cine, etc.</div></div>
        <div className="step"><div className="n">4</div><div className="t">Publicar</div><div className="d">Render + kit de publicaci?n.</div></div>
      </div>
      <p className="sub" style={{ marginTop: -6 }}>
        Todos los formatos abren con una <b>tarjeta de gancho animada</b> y cierran con una
        <b> tarjeta final</b>, cada uno con su propia paleta. No hay que activar nada.
      </p>

      {/* ---------------- 1. FORMATO ---------------- */}
      <h2 style={{ fontSize: 16, margin: "4px 0 12px", color: "var(--muted)" }}>1 · Formato</h2>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", gap: 12, marginBottom: 22 }}>
        {FORMATS.map((f) => {
          const on = f.id === fmt;
          return (
            <button
              key={f.id}
              type="button"
              onClick={() => setFmt(f.id)}
              style={{
                textAlign: "left", cursor: "pointer", borderRadius: 14, padding: 14,
                background: f.grad, color: f.id === "historia" ? "#22303c" : "#eef3fb",
                border: on ? `2px solid ${f.color}` : "2px solid rgba(255,255,255,.10)",
                boxShadow: on ? `0 0 0 3px ${f.color}22, 0 10px 26px #0008` : "0 6px 18px #0005",
                minHeight: 132, transition: "all .18s ease", position: "relative",
              }}
            >
              <div style={{ fontSize: 24 }}>{f.emoji}</div>
              <div style={{ fontWeight: 800, fontSize: 16, margin: "4px 0 6px", color: on ? f.color : undefined }}>
                {f.name}
              </div>
              <div style={{ fontSize: 11.5, lineHeight: 1.35, opacity: .8 }}>{f.desc}</div>
              {on && (
                <span style={{ position: "absolute", top: 10, right: 12, fontSize: 15, color: f.color }}>✓</span>
              )}
            </button>
          );
        })}
      </div>

      {/* ---------------- 2. TEMA / GUION ---------------- */}
      <form className="card" onSubmit={crear} style={{ maxWidth: 820 }}>
        <h2 style={{ fontSize: 16, margin: "0 0 14px" }}>2 · De qué va el short</h2>

        <label htmlFor="tema">Tema (una línea)</label>
        <input
          id="tema"
          value={tema}
          onChange={(e) => setTema(e.target.value)}
          placeholder={`Ej. ${TEMAS[fmt]}`}
          maxLength={300}
        />
        <small style={{ display: "block", color: "var(--muted)", marginTop: 6 }}>
          Con esto la IA escribe el guion completo: gancho, desarrollo, giro y cierre.
        </small>

        <div style={{ display:"flex", gap:8, marginTop:10, flexWrap:"wrap" }}>
          <button type="button" className="btn ghost" onClick={generarIdeas} disabled={loadingIdeas || tema.trim().length < 4}>
            {loadingIdeas ? "Generando ideas..." : "Generar 3 guiones (elegir 1)"}
          </button>
          <button type="button" className="btn ghost" onClick={() => { setEpisode((e)=>Math.min(99,e+1)); setMsg({ok:true,text:Listo: episodio . Cambia el tema/guion y genera.}); }}>
            Siguiente parte (+1)
          </button>
        </div>
        {ideas.length > 0 && (
          <div style={{ marginTop: 12, display:"grid", gap:10 }}>
            {ideas.map((op, i) => (
              <div key={i} className="card" style={{ padding:12 }}>
                <div style={{ fontWeight:700, marginBottom:6 }}>{i+1}. {op.title}</div>
                <div className="muted" style={{ fontSize:13, marginBottom:8 }}><b>Hook:</b> {op.hook}</div>
                <div className="muted" style={{ fontSize:13, marginBottom:8 }}>{op.guion.slice(0,180)}...</div>
                <button type="button" className="btn primary" onClick={() => { setGuion(op.guion); setCta(op.cta || cta); if (["misterio","historia","ciencia","dinero","3d"].includes(op.format)) setFmt(op.format as Fmt); setMsg({ok:true,text:Guion  seleccionado. Revisa y dale Generar.}); window.scrollTo({top:0,behavior:"smooth"}); }}>
                  Usar este guion
                </button>
              </div>
            ))}
          </div>
        )}
        <label htmlFor="guion" style={{ marginTop: 18 }}>Guion propio (opcional)</label>
        <textarea
          id="guion"
          value={guion}
          onChange={(e) => setGuion(e.target.value)}
          placeholder={`Pega aquí tu guion si ya lo tienes. Si lo dejas vacío, se usa el tema.\n\n${PLANTILLA}`}
          rows={6}
          maxLength={4000}
        />
        <small style={{ display: "block", color: "var(--muted)", marginTop: 6 }}>
          {guion.length}/4000 · Si pegas un guion, se usa tal cual y se parte en escenas.
        </small>

        <div style={{ border: "1px solid var(--line)", borderRadius: 12, padding: 14, marginTop: 18 }}>
          <b style={{ display: "block", marginBottom: 10 }}>Serie / Monetización (opcional)</b>
          <label htmlFor="serie">Nombre de la serie</label>
          <input id="serie" value={serie} onChange={(e) => setSerie(e.target.value)} placeholder="Ej. Secretos 3D" maxLength={80} />
          <div className="row" style={{ gridTemplateColumns: "1fr 1fr 1fr", marginTop: 12 }}>
            <div>
              <label htmlFor="episode">Episodio</label>
              <input id="episode" type="number" min={1} max={99} value={episode} onChange={(e) => setEpisode(Number(e.target.value) || 1)} />
            </div>
            <div>
              <label htmlFor="totalEpisodes">Total episodios</label>
              <input id="totalEpisodes" type="number" min={1} max={99} value={totalEpisodes} onChange={(e) => setTotalEpisodes(Number(e.target.value) || 1)} />
            </div>
            <div>
              <label htmlFor="cta">CTA</label>
              <input id="cta" value={cta} onChange={(e) => setCta(e.target.value)} placeholder="Sigue para la próxima parte" maxLength={140} />
            </div>
          </div>
          <small style={{ display: "block", color: "var(--muted)", marginTop: 8 }}>
            Si pones episodio/serie, el título sale como “Parte X/Y” y el cierre incluye tu CTA.
          </small>
        </div>
        <div className="row" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 18 }}>
          <div>
            <label htmlFor="voice">Voz</label>
            <select id="voice" value={voice} onChange={(e) => setVoice(e.target.value)}>
              <option value="hombre">Hombre · dominicana (Emilio)</option>
              <option value="mujer">Mujer · dominicana (Ramona)</option>
            </select>
          </div>
          <div>
            <label htmlFor="seconds">Duración</label>
            <select id="seconds" value={seconds} onChange={(e) => setSeconds(Number(e.target.value))}>
              <option value={30}>30 s</option>
              <option value={45}>45 s</option>
              <option value={60}>60 s</option>
              <option value={65}>65 s · cumple el mínimo de 1 min de TikTok</option>
              <option value={75}>75 s</option>
              <option value={90}>90 s</option>
            </select>
          </div>
        </div>

        <div style={{ border: "1px solid var(--line)", borderRadius: 12, padding: 14, marginTop: 18 }}>
          <b style={{ display: "block", marginBottom: 10 }}>Animación HyperFrames (HTML + GSAP)</b>
          <div className="row" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "end" }}>
            <label style={{ display: "flex", gap: 8, alignItems: "center", cursor: "pointer", margin: 0 }}>
              <input type="checkbox" checked={hfCards} onChange={(e) => setHfCards(e.target.checked)} style={{ width: "auto" }} />
              <span>Tarjetas animadas (gancho + cierre)</span>
            </label>
            <div>
              <label htmlFor="hfPreset">Ritmo de animación</label>
              <select id="hfPreset" value={hfPreset} onChange={(e) => setHfPreset(e.target.value as "cinematic" | "punchy" | "minimal")}>
                <option value="cinematic">Cinematográfico (blur suave + barrido)</option>
                <option value="punchy">Impacto viral (spring rápido)</option>
                <option value="minimal">Minimal (limpio y rápido)</option>
              </select>
            </div>
          </div>
        </div>

        <div style={{ border: "1px solid var(--line)", borderRadius: 12, padding: 14, margin: "18px 0", lineHeight: 1.55, fontSize: 13, color: "var(--muted)" }}>
          Se genera con <b style={{ color: "var(--text)" }}>{activo.emoji} {activo.name}</b>: voz edge-tts, escenas
          dibujadas en el worker, zoom lento y subtítulos quemados. Todo local y gratis. Tarda 2–5 minutos.
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button className="btn" disabled={busy}>
            {busy ? "Encolando…" : `🎬 Crear short de ${activo.name.toLowerCase()}`}
          </button>
          <button
            type="button" className="btn ghost" disabled={!tema && !guion}
            onClick={() => { setTema(""); setGuion(""); }}
          >
            Limpiar
          </button>
        </div>
        {msg && <div className={`banner ${msg.ok ? "ok" : ""}`} style={{ marginTop: 14, marginBottom: 0 }}>{msg.text}</div>}
      </form>

      {/* ---------------- 3. GUIONES LISTOS ---------------- */}
      <h2 style={{ fontSize: 16, margin: "28px 0 12px", color: "var(--muted)" }}>3 · Guiones listos (cópialos)</h2>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(260px,1fr))", gap: 12 }}>
        {GUIONES.map((g) => {
          const f = FORMATS.find((x) => x.id === g.fmt)!;
          return (
            <div key={g.title} className="card" style={{ padding: 16, display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ fontSize: 11, fontWeight: 800, letterSpacing: 1, color: f.color }}>
                {f.emoji} {f.name.toUpperCase()}
              </div>
              <div style={{ fontWeight: 700 }}>{g.title}</div>
              <div style={{ fontSize: 12.5, color: "var(--muted)", lineHeight: 1.45, flex: 1 }}>
                &ldquo;{g.guion.slice(0, 130)}…&rdquo;
              </div>
              <button
                type="button" className="btn ghost sm" style={{ alignSelf: "flex-start" }}
                onClick={() => {
                  setFmt(g.fmt); setGuion(g.guion);
                  window.scrollTo({ top: 340, behavior: "smooth" });
                }}
              >
                Usar este guion
              </button>
            </div>
          );
        })}
      </div>

      <details className="card" style={{ marginTop: 16, padding: 18 }}>
        <summary style={{ cursor: "pointer", fontWeight: 700 }}>
          📋 Plantilla de guion con gancho (estructura que funciona)
        </summary>
        <pre style={{ whiteSpace: "pre-wrap", fontSize: 13, lineHeight: 1.6, color: "var(--muted)", marginTop: 14, fontFamily: "inherit" }}>
{PLANTILLA}
        </pre>
        <p style={{ fontSize: 13, color: "var(--muted)", lineHeight: 1.6 }}>
          Regla de oro: el <b style={{ color: "var(--text)" }}>gancho</b> tiene que funcionar sin contexto.
          Si la primera frase no sorprende, no importa lo bueno que sea el resto.
        </p>
      </details>

      {/* ---------------- modo antiguo ---------------- */}
      <details className="card" style={{ marginTop: 16, padding: 18 }}>
        <summary style={{ cursor: "pointer", fontWeight: 700 }}>
          ✨ Modo antiguo: video generado 100% con IA (requiere HF_TOKEN)
        </summary>
        <form onSubmit={crearIA} style={{ marginTop: 16 }}>
          <label htmlFor="promptIA">Descripción de la escena</label>
          <textarea
            id="promptIA" value={promptIA} onChange={(e) => setPromptIA(e.target.value)}
            placeholder="Ej. Un gato montando en monopatín por una calle de Miami al atardecer"
            rows={4} maxLength={600}
          />
          <div style={{ marginTop: 14, maxWidth: 260 }}>
            <label htmlFor="styleIA">Estilo visual</label>
            <select id="styleIA" value={styleIA} onChange={(e) => setStyleIA(e.target.value)}>
              <option value="realista">Realista · cinematográfico</option>
              <option value="anime">Anime · ilustrado</option>
              <option value="cyberpunk">Cyberpunk · neón</option>
              <option value="cartoon">Cartoon · colorido</option>
              <option value="3d">3D · render animado</option>
            </select>
          </div>
          <button className="btn ghost" style={{ marginTop: 16 }} disabled={busyIA}>
            {busyIA ? "Generando…" : "Crear video de 60 s"}
          </button>
          {msgIA && <div className={`banner ${msgIA.ok ? "ok" : ""}`} style={{ marginTop: 14, marginBottom: 0 }}>{msgIA.text}</div>}
        </form>
      </details>
    </>
  );
}
