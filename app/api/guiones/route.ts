import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

type Opt = { title: string; hook: string; guion: string; cta: string; format: string };

function pick<T>(arr: T[], i: number){ return arr[i % arr.length]; }

function localOptions(tema: string): Opt[] {
  const t = tema.trim() || "un secreto que nadie te cont?";
  const clean = t.replace(/[.?!]+$/g, "");
  const hooks = [
    `Nadie te dijo esto sobre ${clean}...`,
    `Esto pas? cuando ${clean}...`,
    `Cre?an que ${clean} era mentira, hasta que pas? esto.`,
  ];
  const formats = ["misterio", "historia", "3d"];
  const ctas = ["Comenta PARTE 2 y s?gueme", "Sigue para la pr?xima parte", "Guarda esto y comenta qu? har?as t?"];
  return hooks.map((hook, i) => ({
    title: (clean.slice(0, 52) + (i===0?"":" - Parte 1")).slice(0, 100),
    hook,
    cta: pick(ctas, i),
    format: pick(formats, i),
    guion: [
      hook,
      `Al principio todo parec?a normal, pero hab?a una se?al que nadie quiso ver.`,
      `Cuando descubrieron la verdad, ya era tarde para volver atr?s.`,
      `El giro fue que la decisi?n m?s peque?a cambi? todo lo que ven?a despu?s.`,
      `Y lo peor es que esto apenas comienza.`,
      pick(ctas, i) + ".",
    ].join(" "),
  }));
}

async function groqOptions(tema: string): Promise<Opt[] | null> {
  const key = process.env.GROQ_API_KEY || process.env.GROQ_KEY;
  if (!key) return null;
  const prompt = `Crea 3 opciones de guion viral en espa?ol dominicano/neutro para un video corto vertical.
Tema: ${tema}
Devuelve SOLO JSON v?lido: {"options":[{"title":"...","hook":"...","guion":"...","cta":"...","format":"misterio|historia|ciencia|dinero|3d"}]}
Reglas: hook fuerte en primera frase, 45-90 segundos cuando se narra, giro, cierre con CTA, sin emojis.`;
  const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` },
    body: JSON.stringify({
      model: process.env.GROQ_MODEL || "llama-3.1-8b-instant",
      messages: [{ role: "user", content: prompt }],
      temperature: 0.8,
      response_format: { type: "json_object" },
    }),
  });
  if (!r.ok) return null;
  const data: any = await r.json();
  const text = data?.choices?.[0]?.message?.content || "";
  const parsed = JSON.parse(text);
  const opts = Array.isArray(parsed?.options) ? parsed.options : [];
  const clean = opts.slice(0,3).map((o: any, i: number) => ({
    title: String(o?.title || `Opci?n ${i+1}`).slice(0,100),
    hook: String(o?.hook || "").slice(0,140),
    guion: String(o?.guion || "").slice(0,4000),
    cta: String(o?.cta || "Sigue para la pr?xima parte").slice(0,140),
    format: String(o?.format || "misterio").slice(0,20),
  })).filter((o: Opt) => o.guion.length > 20);
  return clean.length ? clean : null;
}

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}));
  const tema = String((body as any)?.tema || "").trim().slice(0, 300);
  if (tema.length < 4) return NextResponse.json({ error: "Escribe un tema." }, { status: 400 });
  try {
    const options = (await groqOptions(tema)) || localOptions(tema);
    return NextResponse.json({ ok: true, options, source: process.env.GROQ_API_KEY ? "ai" : "local" });
  } catch {
    return NextResponse.json({ ok: true, options: localOptions(tema), source: "local" });
  }
}
