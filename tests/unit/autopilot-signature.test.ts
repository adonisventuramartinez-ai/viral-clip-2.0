import crypto from "node:crypto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/db", () => ({ supabaseAdmin: {} }));
const { autorizadoWorker } = await import("../../lib/autopilot");

const SECRETO = "secreto-de-prueba";
const body = JSON.stringify({ worker: true });
const firmar = (msg: string) => crypto.createHmac("sha256", SECRETO).update(msg).digest("hex");

beforeEach(() => { process.env.AUTOPILOT_SECRET = SECRETO; });
afterEach(() => { delete process.env.AUTOPILOT_SECRET; delete process.env.AUTOPILOT_ALLOW_LEGACY; });

describe("firma del worker", () => {
  const ahora = 1_900_000_000_000;
  const ts = String(Math.floor(ahora / 1000));

  it("acepta firma con marca de tiempo reciente", () => {
    expect(autorizadoWorker(body, firmar(`${ts}.${body}`), ts, ahora)).toBe(true);
  });
  it("rechaza una petición repetida pasados 5 minutos", () => {
    expect(autorizadoWorker(body, firmar(`${ts}.${body}`), ts, ahora + 6 * 60_000)).toBe(false);
  });
  it("rechaza si cambian el cuerpo o la marca de tiempo", () => {
    expect(autorizadoWorker(body + " ", firmar(`${ts}.${body}`), ts, ahora)).toBe(false);
    expect(autorizadoWorker(body, firmar(`${ts}.${body}`), String(Number(ts) + 1), ahora)).toBe(false);
  });
  it("rechaza firmas mal formadas o secreto ausente", () => {
    expect(autorizadoWorker(body, "xx", ts, ahora)).toBe(false);
    delete process.env.AUTOPILOT_SECRET;
    expect(autorizadoWorker(body, firmar(`${ts}.${body}`), ts, ahora)).toBe(false);
  });
  it("esquema antiguo: acepta por defecto, y se apaga con AUTOPILOT_ALLOW_LEGACY=0", () => {
    expect(autorizadoWorker(body, firmar(body), null, ahora)).toBe(true);
    process.env.AUTOPILOT_ALLOW_LEGACY = "0";
    expect(autorizadoWorker(body, firmar(body), null, ahora)).toBe(false);
  });
});
