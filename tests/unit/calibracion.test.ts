import { describe, expect, it } from "vitest";
import { describirRho, esUuid, etiquetaAngulo, etiquetaResultado, validarAccion, veredicto, type Informe } from "../../lib/calibracion";

const base: Informe = { clips: 10, need: 25, baseline_rho: 0.1, cv_rho: null, accepted: false, reason: "x", bands: [] };
const ID = "123e4567-e89b-12d3-a456-426614174000";

describe("validarAccion", () => {
  it("acepta aplicar boolean", () => {
    expect(validarAccion({ aplicar: true })).toEqual({ ok: true, aplicar: true });
    expect(validarAccion({ aplicar: false })).toEqual({ ok: true, aplicar: false });
  });
  it("rechaza aplicar que no es boolean (no se confunde 'false' con true)", () => {
    expect(validarAccion({ aplicar: "false" }).ok).toBe(false);
    expect(validarAccion({ aplicar: 1 }).ok).toBe(false);
  });
  it("acepta experimento con uuid", () => {
    expect(validarAccion({ experimento: ID })).toEqual({ ok: true, experimento: ID });
  });
  it("rechaza ids raros (inyección, vacío)", () => {
    expect(validarAccion({ experimento: "1; drop table clips" }).ok).toBe(false);
    expect(validarAccion({ experimento: "" }).ok).toBe(false);
    expect(validarAccion({ experimento: 5 }).ok).toBe(false);
  });
  it("exige exactamente una acción", () => {
    expect(validarAccion({}).ok).toBe(false);
    expect(validarAccion({ aplicar: true, experimento: ID }).ok).toBe(false);
    expect(validarAccion(null).ok).toBe(false);
    expect(validarAccion("hola").ok).toBe(false);
  });
});

describe("esUuid", () => {
  it("distingue uuids", () => {
    expect(esUuid(ID)).toBe(true);
    expect(esUuid(ID + "x")).toBe(false);
    expect(esUuid(undefined)).toBe(false);
  });
});

describe("veredicto", () => {
  it("sin informe: espera", () => expect(veredicto(null).tono).toBe("espera"));
  it("pocos clips: dice cuántos faltan", () => {
    const v = veredicto(base);
    expect(v.tono).toBe("espera");
    expect(v.falta).toBe(15);
    expect(v.texto).toContain("Faltan 15");
  });
  it("datos suficientes pero sin mejora: el score actual está bien", () => {
    expect(veredicto({ ...base, clips: 40, cv_rho: 0.1 }).tono).toBe("sin-senal");
  });
  it("modelo aceptado: listo", () => {
    expect(veredicto({ ...base, clips: 40, cv_rho: 0.5, accepted: true }).tono).toBe("listo");
  });
});

describe("textos", () => {
  it("describirRho", () => {
    expect(describirRho(null)).toBe("sin datos");
    expect(describirRho(0.02)).toBe("casi nula");
    expect(describirRho(0.2)).toBe("débil");
    expect(describirRho(0.4)).toBe("moderada");
    expect(describirRho(0.7)).toBe("fuerte");
    expect(describirRho(-0.4)).toBe("moderada pero al revés");
  });
  it("etiquetaAngulo", () => {
    expect(etiquetaAngulo("pregunta")).toBe("Pregunta");
    expect(etiquetaAngulo("raro")).toBe("—");
    expect(etiquetaAngulo(null)).toBe("—");
  });
  it("etiquetaResultado", () => {
    expect(etiquetaResultado({ estado: "pendiente", ganador: null, mejora: null })).toContain("worker");
    expect(etiquetaResultado({ estado: "cerrado", ganador: "B", mejora: 0.256 })).toBe("Ganó el gancho nuevo (+26 %)");
    expect(etiquetaResultado({ estado: "cerrado", ganador: "A", mejora: 0.3 })).toContain("original");
    expect(etiquetaResultado({ estado: "cerrado", ganador: "empate", mejora: 0.05 })).toContain("Empate");
  });
});
