import { describe, expect, it } from "vitest";
import { motivo, normalizarReglas, ordenarBandeja, REGLAS_BASE, siguienteIndice, validarAccion } from "../../lib/bandeja";

const ID = "123e4567-e89b-12d3-a456-426614174000";
const ID2 = "223e4567-e89b-12d3-a456-426614174000";

describe("normalizarReglas", () => {
  it("vacío = valores base", () => {
    expect(normalizarReglas(null)).toEqual(REGLAS_BASE);
    expect(normalizarReglas([1, 2])).toEqual(REGLAS_BASE);
    expect(normalizarReglas("x")).toEqual(REGLAS_BASE);
  });
  it("recorta absurdos y rechaza NaN o texto", () => {
    expect(normalizarReglas({ min_score: 500 }).min_score).toBe(100);
    expect(normalizarReglas({ min_score: -3 }).min_score).toBe(0);
    expect(normalizarReglas({ min_score: "abc" }).min_score).toBe(80);
    expect(normalizarReglas({ min_score: NaN }).min_score).toBe(80);
    expect(normalizarReglas({ min_score: "" }).min_score).toBe(80);
  });
  it("min mayor que max vuelve a lo base", () => {
    const r = normalizarReglas({ min_sec: 100, max_sec: 20 });
    expect([r.min_sec, r.max_sec]).toEqual([15, 90]);
  });
  it("auto_reject solo con true exacto", () => {
    expect(normalizarReglas({ auto_reject: "false" }).auto_reject).toBe(false);
    expect(normalizarReglas({ auto_reject: 1 }).auto_reject).toBe(false);
    expect(normalizarReglas({ auto_reject: true }).auto_reject).toBe(true);
  });
  it("palabras limpias y en minúscula", () => {
    expect(normalizarReglas({ banned_words: [" Gratis ", "", 5, null, "ESTAFA"] }).banned_words).toEqual(["gratis", "estafa"]);
  });
  it("redes: ignora desconocidas y repetidas; vacío = todas", () => {
    expect(normalizarReglas({ networks: ["tiktok", "youtube", "youtube"] }).networks).toEqual(["youtube"]);
    expect(normalizarReglas({ networks: ["tiktok"] }).networks).toEqual(["facebook", "instagram", "youtube"]);
  });
  it("min_networks no pasa del número de redes", () => {
    expect(normalizarReglas({ networks: ["youtube"], min_networks: 3 }).min_networks).toBe(1);
  });
  it("es idempotente", () => {
    const r = normalizarReglas({ min_score: 70, banned_words: ["a"], networks: ["facebook"] });
    expect(normalizarReglas(r)).toEqual(r);
  });
});

describe("validarAccion", () => {
  it("aprobar y rechazar con ids válidos (sin repetir)", () => {
    expect(validarAccion({ decision: "aprobar", ids: [ID, ID] })).toEqual({ ok: true, tipo: "decidir", decision: "approved", ids: [ID] });
    expect(validarAccion({ decision: "rechazar", ids: [ID, ID2] })).toEqual({ ok: true, tipo: "decidir", decision: "rejected", ids: [ID, ID2] });
  });
  it("rechaza decisiones raras, ids vacíos, inválidos o demasiados", () => {
    expect(validarAccion({ decision: "approved", ids: [ID] }).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar", ids: [] }).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar", ids: ["1; drop table clips"] }).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar", ids: [ID, 5] }).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar", ids: Array(51).fill(ID) }).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar" }).ok).toBe(false);
  });
  it("exige exactamente una acción", () => {
    expect(validarAccion({}).ok).toBe(false);
    expect(validarAccion(null).ok).toBe(false);
    expect(validarAccion({ decision: "aprobar", ids: [ID], fabrica: { enabled: true } }).ok).toBe(false);
  });
  it("fabrica: enabled debe ser boolean y hace falta algo que cambiar", () => {
    expect(validarAccion({ fabrica: { enabled: "true" } }).ok).toBe(false);
    expect(validarAccion({ fabrica: {} }).ok).toBe(false);
    expect(validarAccion({ fabrica: "x" }).ok).toBe(false);
    expect(validarAccion({ fabrica: { enabled: true } })).toEqual({ ok: true, tipo: "fabrica", enabled: true });
  });
  it("fabrica: las reglas llegan normalizadas", () => {
    const a = validarAccion({ fabrica: { reglas: { min_score: 999, auto_reject: "yes" } } });
    expect(a.ok && a.tipo === "fabrica" && a.reglas?.min_score).toBe(100);
    expect(a.ok && a.tipo === "fabrica" && a.reglas?.auto_reject).toBe(false);
  });
});

describe("motivo / orden / cursor", () => {
  it("motivo usa lo que escribió el motor, si no, deduce", () => {
    expect(motivo({ reasons: ["puntaje 70", "dura 5 s"] }, 70, 0)).toBe("puntaje 70 · dura 5 s");
    expect(motivo(null, 90, 2)).toBe("2 riesgo(s) marcado(s) por la IA");
    expect(motivo(undefined, null, 0)).toBe("sin puntaje");
    expect(motivo(undefined, 90, 0)).toBe("esperando tu revisión");
  });
  it("ordena: sin riesgos y con más puntaje primero; sin puntaje al final; no muta", () => {
    const xs = [{ id: "a", score: 90, riesgos: 1 }, { id: "b", score: null, riesgos: 0 }, { id: "c", score: 70, riesgos: 0 }, { id: "d", score: 85, riesgos: 0 }];
    expect(ordenarBandeja(xs).map((x) => x.id)).toEqual(["d", "c", "a", "b"]);
    expect(xs[0].id).toBe("a");
  });
  it("cursor tras quitar un clip", () => {
    expect(siguienteIndice(0, 1)).toBe(-1);
    expect(siguienteIndice(0, 3)).toBe(0);
    expect(siguienteIndice(2, 3)).toBe(1);
    expect(siguienteIndice(1, 3)).toBe(1);
  });
});
