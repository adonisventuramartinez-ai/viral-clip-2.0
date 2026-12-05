import { describe, expect, it } from "vitest";
import { compact, fmtBytes, fmtTime } from "../../lib/format";

describe("fmtTime", () => {
  it("formatea minutos y segundos", () => expect(fmtTime(75)).toBe("1:15"));
  it("incluye horas cuando hacen falta", () => expect(fmtTime(3725)).toBe("1:02:05"));
  it("ignora decimales", () => expect(fmtTime(9.9)).toBe("0:09"));
});

describe("compact", () => {
  it("deja números chicos igual", () => expect(compact(950)).toBe("950"));
  it("usa 'mil' y coma decimal", () => expect(compact(1500)).toBe("1,5 mil"));
  it("usa M para millones", () => expect(compact(2_300_000)).toBe("2,3 M"));
  it("tolera basura", () => expect(compact(Number("x"))).toBe("0"));
});

describe("fmtBytes", () => {
  it("bytes, KB, MB y GB", () => {
    expect(fmtBytes(512)).toBe("512 B");
    expect(fmtBytes(2048)).toBe("2.0 KB");
    expect(fmtBytes(5 * 1024 ** 2)).toBe("5.0 MB");
    expect(fmtBytes(3 * 1024 ** 3)).toBe("3.00 GB");
  });
});
