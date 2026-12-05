import { describe, expect, it } from "vitest";
import { groupBy, matches, normalize, sortBy } from "../../lib/sort";

describe("normalize / matches", () => {
  it("quita acentos y mayúsculas", () => expect(normalize("  ÁrBol ")).toBe("arbol"));
  it("busca todas las palabras en cualquier campo", () => {
    expect(matches("pelea vivo", "Pelea en vivo", 3)).toBe(true);
    expect(matches("pelea xyz", "Pelea en vivo")).toBe(false);
  });
  it("búsqueda vacía acepta todo", () => expect(matches("", "lo que sea")).toBe(true));
});

describe("sortBy / groupBy", () => {
  const rows = [{ n: 2 }, { n: 3 }, { n: 1 }];
  it("ordena sin mutar", () => {
    expect(sortBy(rows, (r) => r.n, "asc").map((r) => r.n)).toEqual([1, 2, 3]);
    expect(rows.map((r) => r.n)).toEqual([2, 3, 1]);
  });
  it("agrupa por clave", () => {
    const g = groupBy([{ k: "a" }, { k: "b" }, { k: "a" }], (r) => r.k);
    expect(g.a).toHaveLength(2);
    expect(g.b).toHaveLength(1);
  });
});
