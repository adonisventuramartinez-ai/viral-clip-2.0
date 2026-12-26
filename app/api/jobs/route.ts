import { randomUUID } from "node:crypto";
import { NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase";
import { insertJob } from "@/lib/jobs";

export const dynamic = "force-dynamic";
export const revalidate = 0;
export const fetchCache = "force-no-store";

const ACTIVE = ["queued", "downloading", "recording", "transcribing", "analyzing", "clipping"];
// VercelFunctions admite ~4.5 MB por request. Los videos más grandes se suben directo a Storage
// con /api/uploads/sign y aquí solo llega la ruta (upload_path).
const MAX_INLINE_MB = 4;
const VIDEO_EXT: Record<string, string> = {
  mp4: "video/mp4", m4v: "video/mp4", mov: "video/quicktime",
  webm: "video/webm", mkv: "video/x-matroska", avi: "video/x-msvideo",
};

function parseMaybeJson(v: unknown) {
  if (typeof v !== "string" || !v.trim()) return v ?? null;
  try { return JSON.parse(v); } catch { return null; }
}

export async function POST(req: Request) {
  const ct = req.headers.get("content-type") || "";
  const isForm = ct.includes("multipart/form-data") || ct.includes("application/x-www-form-urlencoded");
  const form = isForm ? await req.formData().catch(() => null) : null;
  const body: Record<string, unknown> = form ? {} : ((await req.json().catch(() => ({}))) ?? {});
  const get = (key: string): unknown => (form ? form.get(key) ?? undefined : body[key]);

  const kind = String(get("kind") ?? "vod_url");
  const urlRaw = get("url");
  const url = typeof urlRaw === "string" ? urlRaw.trim() : "";
  const upload_path = String(get("upload_path") ?? "").trim();
  const fileVal = form?.get("file");
  const file = fileVal && typeof fileVal !== "string" && typeof (fileVal as File).arrayBuffer === "function"
    ? (fileVal as File) : null;

  if (!["vod_url", "live", "transform", "text_to_video", "story_video", "historia_animada", "explicativo", "analyze"].includes(kind)) {
    return NextResponse.json({ error: "Tipo de trabajo no válido" }, { status: 400 });
  }

  const flag = (v: unknown) => v === true || v === 1 || v === "1" || v === "true";

  // --- Validación de la entrada -------------------------------------------------
  if (kind === "explicativo") {
    const tema = String(get("tema") ?? "").trim();
    if (!flag(get("demo")) && tema.length < 4) {
      return NextResponse.json({ error: "Escribe el tema del video explicativo o usa la demo." }, { status: 400 });
    }
    if (tema.length > 300) return NextResponse.json({ error: "El tema es muy largo (maximo 300 caracteres)." }, { status: 400 });
  } else if (kind === "historia_animada") {
    const tema = String(get("tema") ?? "").trim();
    const guion = String(get("guion") ?? "").trim();
    if (!flag(get("demo")) && tema.length < 4 && guion.length < 20) {
      return NextResponse.json({ error: "Escribe de qué va la historia, pega un guion o usa la demo." }, { status: 400 });
    }
    if (tema.length > 300) return NextResponse.json({ error: "El tema es muy largo (máximo 300 caracteres)." }, { status: 400 });
    if (guion.length > 6000) return NextResponse.json({ error: "El guion es muy largo (máximo 6000 caracteres)." }, { status: 400 });
  } else if (kind === "story_video") {
    const temaRaw = get("tema");
    const tema = typeof temaRaw === "string" ? temaRaw.trim() : "";
    const guionRaw = get("guion");
    const guion = typeof guionRaw === "string" ? guionRaw.trim() : "";
    if (tema.length < 4 && guion.length < 20) {
      return NextResponse.json({ error: "Escribe de qué va el short o pega un guion." }, { status: 400 });
    }
    if (tema.length > 300) return NextResponse.json({ error: "El tema es muy largo (máximo 300 caracteres)." }, { status: 400 });
    if (guion.length > 4000) return NextResponse.json({ error: "El guion es muy largo (máximo 4000 caracteres)." }, { status: 400 });
  } else if (kind === "text_to_video") {
    const promptRaw = get("prompt");
    const prompt = typeof promptRaw === "string" ? promptRaw.trim() : "";
    if (prompt.length < 5 || prompt.length > 600) {
      return NextResponse.json({ error: "Escribe una descripción de entre 5 y 600 caracteres." }, { status: 400 });
    }
  } else if (kind === "transform") {
    if (!file && !upload_path && !url) {
      return NextResponse.json({ error: "Sube un video o pega un link directo .mp4 para transformarlo." }, { status: 400 });
    }
    if (url && (!/^https?:\/\/\S+$/i.test(url) || url.length > 2000)) {
      return NextResponse.json({ error: "El link del video no es válido (debe empezar con https://)" }, { status: 400 });
    }
    if (upload_path && !/^incoming\/[0-9a-f-]{36}\.[a-z0-9]{2,5}$/i.test(upload_path)) {
      return NextResponse.json({ error: "La ruta del archivo subido no es válida. Vuelve a subirlo." }, { status: 400 });
    }
    if (file && !file.size) {
      return NextResponse.json({ error: "El archivo está vacío." }, { status: 400 });
    }
  } else {
    if (!url) return NextResponse.json({ error: kind === "live" ? "Falta el link del directo" : "Falta el link del video" }, { status: 400 });
    if (!/^https?:\/\/\S+$/i.test(url) || url.length > 500) {
      return NextResponse.json({ error: "El link no es válido (debe empezar con https://)" }, { status: 400 });
    }
  }

  const range_from = get("range_from") || null;
  const range_to = get("range_to") || null;
  const clip_seconds = get("clip_seconds") ?? 45;
  const clips = get("clips") ?? 15;
  const quality = get("quality") ?? "1080p";
  const review_minutes = get("review_minutes") ?? 2;
  const layout = get("layout") ?? "crop";
  const custom_crop = parseMaybeJson(get("custom_crop"));
  const clipper = get("clipper");
  const content_type = get("content_type") ?? "auto";
  const game = get("game");
  const progress_bar = get("progress_bar");
  const brand_template = get("brand_template");
  const bleep = get("bleep") ?? "auto";
  const loudnorm = get("loudnorm") ?? "auto";
  const zoom = get("zoom") ?? "auto";
  const slowmo = get("slowmo") ?? "auto";
  const tighten = get("tighten") ?? "auto";
  const max_new = get("max_new") ?? 3;
  const title = typeof get("title") === "string" ? String(get("title")).slice(0, 200) : "";

  // Crear con IA: el prompt viaja en el payload; el worker decide los 4 segmentos de 15 s.
  const IA_STYLES = ["realista", "anime", "cyberpunk", "cartoon", "3d"];
  const promptIA = kind === "text_to_video" ? String(get("prompt") ?? "").trim().slice(0, 600) : "";
  const styleIA = IA_STYLES.includes(String(get("style") ?? "")) ? String(get("style")) : "realista";
  const musicIA = get("music") === true || get("music") === "true" || get("music") === "1" || get("music") === "on";

  // Shorts contados: el guion lo escribe la IA en el worker a partir del tema (o se usa el que pegues).
  const STORY_FORMATS = ["misterio", "historia", "ciencia", "dinero", "3d", "cine", "pixar"];
  const storyFormat = STORY_FORMATS.includes(String(get("format") ?? "")) ? String(get("format")) : "misterio";
  const storyTema = kind === "story_video" ? String(get("tema") ?? "").trim().slice(0, 300) : "";
  const storyGuion = kind === "story_video" ? String(get("guion") ?? "").trim().slice(0, 4000) : "";
  const storyVoice = ["hombre", "mujer"].includes(String(get("voice") ?? "")) ? String(get("voice")) : "hombre";
  const storySeconds = Math.min(90, Math.max(25, Number(get("seconds")) || 65));
  const storySeries = kind === "story_video" ? String(get("serie") ?? get("series") ?? "").trim().slice(0, 80) : "";
  const storyEpisode = Math.min(99, Math.max(1, Number(get("episode") ?? get("parte") ?? 1) || 1));
  const storyEpisodes = Math.min(99, Math.max(1, Number(get("total_episodes") ?? get("episodes") ?? get("capitulos") ?? 1) || 1));
  const storyCta = kind === "story_video" ? String(get("cta") ?? "").trim().slice(0, 140) : "";

  // Opciones opcionales de animación HyperFrames (HTML + GSAP -> MP4).
  const HF_PRESETS = ["cinematic", "punchy", "minimal"];
  const HF_CONTRASTS = ["dark", "light", "alternate"];
  const hfCards = get("cards") === undefined ? true : flag(get("cards"));
  const hfScenes = get("hf_scenes") === undefined ? true : flag(get("hf_scenes"));
  const hfPresetRaw = String(get("hf_preset") ?? "").trim().toLowerCase();
  const hfPreset = HF_PRESETS.includes(hfPresetRaw) ? hfPresetRaw : "";
  const hfContrastRaw = String(get("hf_contrast") ?? "").trim().toLowerCase();
  const hfContrast = HF_CONTRASTS.includes(hfContrastRaw) ? hfContrastRaw : "";
  const hfStamp = typeof get("hf_stamp") === "string" ? String(get("hf_stamp")).trim().slice(0, 24) : "";
  const hfOpts: Record<string, unknown> = {
    cards: hfCards,
    ...(hfPreset ? { hf_preset: hfPreset } : {}),
    ...(hfContrast ? { hf_contrast: hfContrast } : {}),
    ...(hfStamp ? { hf_stamp: hfStamp } : {}),
  };

  // Explicativo animado: hook + pasos + CTA.
  const expl = kind === "explicativo" ? {
    explicativo: true,
    tema: String(get("tema") ?? "").trim().slice(0, 300),
    voice: storyVoice,
    steps: Math.min(5, Math.max(3, Number(get("steps")) || 4)),
    cta: String(get("cta") ?? "").trim().slice(0, 80),
    demo: flag(get("demo")),
    hf_scenes: hfScenes,
    ...hfOpts,
  } : null;

  // Historias animadas: tiene sus propios límites (15-60 s).
  const anim = kind === "historia_animada" ? {
    historia_animada: true,
    tema: String(get("tema") ?? "").trim().slice(0, 300),
    guion: String(get("guion") ?? "").trim().slice(0, 6000),
    voice: storyVoice,
    seconds: Math.min(60, Math.max(15, Number(get("seconds")) || 30)),
    cta: String(get("cta") ?? "").trim().slice(0, 90),
    demo: flag(get("demo")),
    ...hfOpts,
  } : null;

  const num = (v: unknown, d: number, lo: number, hi: number) => {
    const n = Number(v);
    return Number.isFinite(n) ? Math.min(hi, Math.max(lo, Math.round(n))) : d;
  };
  const safe: Record<string, unknown> = {
    clip_seconds: Number(clip_seconds) === 0 || clip_seconds === "auto" ? 0 : num(clip_seconds, 45, 15, 120),
    clips: num(clips, 5, 1, 50),
    quality: ["720p", "1080p", "1440p", "2160p"].includes(String(quality)) ? String(quality) : "1080p",
    review_minutes: num(review_minutes, 2, 1, 10),
    ...(kind === "live" ? { max_new: num(max_new, 3, 1, 10) } : {}),
  };
  const safeType = ["auto", "reality", "podcast", "entrevista", "juego", "gta", "gta6", "gta_rp", "directo"]
    .includes(String(content_type)) ? String(content_type) : "auto";
  const safeGame = typeof game === "string" && game.trim() ? game.trim().slice(0, 60) : null;
  const tri = (v: unknown) => (v === "1" || v === true ? "1" : v === "0" || v === false ? "0" : "auto");
  const safeTpl = typeof brand_template === "string" && /^[a-z0-9-]{1,40}$/.test(brand_template) ? brand_template : null;
  const originalOn = !(get("original") === "0" || get("original") === false);
  const safeLayout = ["crop", "casa", "split", "split_eq", "split_game", "blur", "duo", "original"].includes(String(layout)) ? String(layout) : "crop";
  const finalLayout = kind === "transform" || kind === "text_to_video" || kind === "story_video" ? "crop" : safeLayout;
  const options: Record<string, unknown> = {
    content_type: safeType, game: safeGame, progress_bar: progress_bar === true || progress_bar === "true" || progress_bar === "1",
    brand_template: safeTpl, bleep: tri(bleep), loudnorm: tri(loudnorm), zoom: tri(zoom), slowmo: tri(slowmo), tighten: tri(tighten),
    layout: finalLayout,   // el worker también lo lee del payload, no solo de la columna sources.layout
  };
  if (kind === "transform") options.original = originalOn;
  if (kind === "analyze") options.analyze = true;
  if (kind === "text_to_video") Object.assign(options, { prompt: promptIA, style: styleIA, music: musicIA });
  if (kind === "story_video") Object.assign(options, {
    story_video: true, tema: storyTema, guion: storyGuion, format: storyFormat, voice: storyVoice, seconds: storySeconds,
    series: storySeries, episode: storyEpisode, total_episodes: storyEpisodes, cta: storyCta,
  });
  if (anim) Object.assign(options, anim);
  if (expl) Object.assign(options, expl);
  Object.assign(safe, options);

  const db = serverClient();
  if (!db) return NextResponse.json({ ok: true, demo: true, message: "Modo demo: conecta Supabase para encolar de verdad." });

  // --- Archivo del modo Transformar ---------------------------------------------
  let storedPath: string | null = null;
  let finalUrl = url;
  if (kind === "transform") {
    const signed = async (path: string) => {
      const r = await db.storage.from("uploads").createSignedUrl(path, 86400);
      const d = r.data as { signedUrl?: string; signedURL?: string } | null;
      return d?.signedUrl || d?.signedURL || "";
    };
    if (file) {
      if (file.size > MAX_INLINE_MB * 1024 * 1024) {
        return NextResponse.json({
          error: `El archivo pesa ${(file.size / 1024 / 1024).toFixed(1)} MB. Sube videos de más de ${MAX_INLINE_MB} MB desde la opción "Subir directo a Storage" o usa un link .mp4.`,
        }, { status: 413 });
      }
      if (file.type && !file.type.startsWith("video/")) {
        return NextResponse.json({ error: "El archivo debe ser un video." }, { status: 400 });
      }
      const ext = (file.name.split(".").pop() || "mp4").toLowerCase();
      const useExt = VIDEO_EXT[ext] ? ext : "mp4";
      storedPath = `incoming/${randomUUID()}.${useExt}`;
      const { error: upErr } = await db.storage.from("uploads").upload(
        storedPath, await file.arrayBuffer(), { contentType: VIDEO_EXT[useExt], upsert: false },
      );
      if (upErr) return NextResponse.json({ error: `No pude guardar el video: ${upErr.message}` }, { status: 500 });
      finalUrl = url || await signed(storedPath);
    } else if (upload_path) {
      storedPath = upload_path;
      finalUrl = url || await signed(upload_path);
    }
    if (!finalUrl) return NextResponse.json({ error: "No se pudo preparar la URL del video para el worker." }, { status: 500 });
  }

  if (kind === "live") {
    const { data: running } = await db.from("sources").select("id").eq("kind", "live").in("status", ACTIVE).limit(1);
    if (running && running.length) {
      return NextResponse.json({ error: "Ya hay un directo grabando. Páralo antes de empezar otro." }, { status: 409 });
    }
  }

  const row: Record<string, unknown> = {
    kind: kind === "analyze" ? "vod_url" : (kind === "story_video" || kind === "historia_animada" || kind === "explicativo") ? "text_to_video" : kind,
    url: finalUrl.trim() || null,
    range_from,
    range_to,
    status: "queued",
    layout: finalLayout,
    custom_crop,
    clipper: typeof clipper === "string" && clipper.trim() ? clipper.trim().slice(0, 40) : null,
  };
  if (kind === "transform") {
    row.storage_path = storedPath;
    row.title = title || null;
  } else if (kind === "text_to_video") {
    row.title = promptIA.slice(0, 100);
  } else if (kind === "historia_animada") {
    row.title = (anim?.tema || "Historia animada").slice(0, 100);
  } else if (kind === "explicativo") {
    row.title = (expl?.tema || "Video explicativo").slice(0, 100);
  } else if (kind === "story_video") {
    row.title = (storyTema || storyGuion).slice(0, 100);
  }
  // Si aún no corriste 0005_calidad.sql no existe la columna "options": se reintenta sin ella.
  let ins = await db.from("sources").insert({ ...row, options }).select("id").single();
  if (ins.error && /options/i.test(ins.error.message)) ins = await db.from("sources").insert(row).select("id").single();
  const { data: source, error } = ins;
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });

  const jobType: "download" | "record" | "transform" | "text_to_video" | "analyze" =
    kind === "analyze" ? "analyze"
    : kind === "text_to_video" || kind === "story_video" || kind === "historia_animada" || kind === "explicativo" ? "text_to_video"
    : kind === "transform" ? "transform"
    : kind === "live" ? "record" : "download";
  const payload = expl ? expl : anim
    ? anim
    : kind === "story_video"
    ? { story_video: true, tema: storyTema, guion: storyGuion, format: storyFormat, voice: storyVoice, seconds: storySeconds, series: storySeries, episode: storyEpisode, total_episodes: storyEpisodes, cta: storyCta, ...hfOpts }
    : kind === "text_to_video"
    ? { prompt: promptIA, style: styleIA, music: musicIA, text_to_video: true, clips: 4, clip_seconds: 15, total_seconds: 60, brand_template: safeTpl, ...hfOpts }
    : kind === "transform" ? { ...safe, transform: true, upload_path: storedPath, title }
    : safe;
  const { error: jobErr } = await insertJob(db, { source_id: source.id, payload }, jobType);
  if (jobErr) return NextResponse.json({ error: jobErr.message }, { status: 500 });

  return NextResponse.json({ ok: true, source_id: source.id, kind });
}

// GET /api/jobs?status=error&limit=80 → trabajos recientes para /trabajos.
// Solo lectura: no toca la cola. Los contadores son globales (no dependen del filtro).
const ESTADOS = ["queued", "running", "error", "done", "cancelled"];

export async function GET(req: Request) {
  const db = serverClient();
  if (!db) return NextResponse.json({ demo: true, jobs: [], counts: { queued: 0, running: 0, error: 0, done: 0 } });

  const url = new URL(req.url);
  const status = String(url.searchParams.get("status") || "");
  const limit = Math.min(200, Math.max(1, Number(url.searchParams.get("limit")) || 80));

  try {
    let q = db
      .from("jobs")
      .select("id,type,status,attempts,max_attempts,last_error,created_at,locked_at,run_after,source_id,sources(title)");
    if (ESTADOS.includes(status)) q = q.eq("status", status);
    const { data, error } = await q.order("created_at", { ascending: false }).limit(limit);
    if (error) throw error;

    const cuenta = async (s: string) => {
      const { count } = await db.from("jobs").select("id", { count: "exact", head: true }).eq("status", s);
      return count ?? 0;
    };
    const [queued, running, errorN, done] = await Promise.all([
      cuenta("queued"), cuenta("running"), cuenta("error"), cuenta("done"),
    ]);

    const jobs = (data ?? []).map((j: any) => ({
      id: j.id,
      type: j.type,
      status: j.status,
      attempts: j.attempts ?? 0,
      max_attempts: j.max_attempts ?? 3,
      last_error: j.last_error ?? null,
      created_at: j.created_at ?? null,
      locked_at: j.locked_at ?? null,
      run_after: j.run_after ?? null,
      source_id: j.source_id ?? null,
      source: j.sources?.title ?? null,
    }));

    return NextResponse.json({ jobs, counts: { queued, running, error: errorN, done } });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 500 });
  }
}
