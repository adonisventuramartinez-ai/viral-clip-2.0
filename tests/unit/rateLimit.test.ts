import { describe, expect, it } from "vitest";
import { addFail, blockedFor, clearFails, clientIp } from "../../lib/rateLimit";

describe("rate limit en memoria", () => {
  it("bloquea tras 5 fallos y libera al limpiar", () => {
    const k = "test:ip1";
    const now = Date.now();
    for (let i = 0; i < 5; i++) addFail(k, now);
    expect(blockedFor(k, now)).toBeGreaterThan(0);
    clearFails(k);
    expect(blockedFor(k, now)).toBe(0);
  });
  it("el bloqueo expira con la ventana", () => {
    const k = "test:ip2";
    const now = Date.now();
    for (let i = 0; i < 5; i++) addFail(k, now);
    expect(blockedFor(k, now + 16 * 60_000)).toBe(0);
  });
  it("prefiere x-real-ip sobre x-forwarded-for", () => {
    const req = new Request("http://x", { headers: { "x-real-ip": "1.1.1.1", "x-forwarded-for": "9.9.9.9" } });
    expect(clientIp(req)).toBe("1.1.1.1");
  });
});
