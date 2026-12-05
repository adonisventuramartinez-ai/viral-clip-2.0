import { describe, expect, it } from "vitest";
import { toCSV } from "../../lib/csv";

describe("toCSV", () => {
  it("devuelve vacío sin filas", () => expect(toCSV([])).toBe(""));
  it("usa ; y CRLF", () => expect(toCSV([{ a: 1, b: "x" }])).toBe("a;b\r\n1;x"));
  it("escapa comillas y separadores", () => {
    expect(toCSV([{ a: 'di "hola"', b: "x;y" }])).toBe('a;b\r\n"di ""hola""";"x;y"');
  });
  it("aplana saltos de línea y null", () => {
    expect(toCSV([{ a: "l1\nl2", b: null }])).toBe("a;b\r\nl1 l2;");
  });
  it("respeta el orden de columnas pedido", () => {
    expect(toCSV([{ a: 1, b: 2 }], ["b", "a"])).toBe("b;a\r\n2;1");
  });
});
