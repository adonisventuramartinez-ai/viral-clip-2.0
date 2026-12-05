import { afterEach, describe, expect, it } from "vitest";
import { nextSlot } from "../../lib/slots";

afterEach(() => {
  delete process.env.POST_SLOTS;
  delete process.env.POST_TZ_OFFSET;
});

describe("nextSlot", () => {
  it("elige el siguiente horario libre (UTC, sin desfase)", () => {
    process.env.POST_TZ_OFFSET = "0";
    const d = nextSlot([], new Date("2030-01-01T10:00:00Z"));
    expect(d?.toISOString()).toBe("2030-01-01T12:30:00.000Z");
  });
  it("salta horarios ocupados (hueco mínimo)", () => {
    process.env.POST_TZ_OFFSET = "0";
    const d = nextSlot(["2030-01-01T12:30:00Z"], new Date("2030-01-01T10:00:00Z"));
    expect(d?.toISOString()).toBe("2030-01-01T19:00:00.000Z");
  });
  it("pasa al día siguiente si ya no quedan horarios hoy", () => {
    process.env.POST_TZ_OFFSET = "0";
    const d = nextSlot([], new Date("2030-01-01T23:00:00Z"));
    expect(d?.toISOString()).toBe("2030-01-02T12:30:00.000Z");
  });
  it("usa las horas aprendidas si existen", () => {
    process.env.POST_TZ_OFFSET = "0";
    const d = nextSlot([], new Date("2030-01-01T10:00:00Z"), ["15:00"]);
    expect(d?.toISOString()).toBe("2030-01-01T15:00:00.000Z");
  });
  it("devuelve null con horarios inválidos", () => {
    process.env.POST_SLOTS = "xx";
    expect(nextSlot([], new Date())).toBeNull();
  });
});
