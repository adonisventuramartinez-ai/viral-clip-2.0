// Atajos de teclado del panel, en un solo lugar para mostrarlos en /atajos y usar el mismo texto.
export type Shortcut = { keys: string; what: string; group: string };

export const SHORTCUTS: Shortcut[] = [
  { keys: "Ctrl / ⌘ + K", what: "Buscador de páginas y acciones", group: "Global" },
  { keys: "?", what: "Abrir la lista de atajos", group: "Global" },
  { keys: "G luego B", what: "Ir a Biblioteca", group: "Ir a" },
  { keys: "G luego E", what: "Ir al Editor de clips", group: "Ir a" },
  { keys: "G luego P", what: "Ir a Centro de mando", group: "Ir a" },
  { keys: "G luego C", what: "Ir a crear con IA", group: "Ir a" },
  { keys: "G luego A", what: "Ir a Analizar video", group: "Ir a" },
  { keys: "G luego V", what: "Ir a En vivo", group: "Ir a" },
  { keys: "G luego L", what: "Ir a Laboratorio viral", group: "Ir a" },
  { keys: "G luego M", what: "Ir a Miniaturas 9:16", group: "Ir a" },
  { keys: "G luego K", what: "Ir a Comparar clips", group: "Ir a" },
  { keys: "G luego D", what: "Ir a Calendario", group: "Ir a" },
  { keys: "G luego T", what: "Ir a Trabajos del worker", group: "Ir a" },
  { keys: "G luego S", what: "Ir a Salud del sistema", group: "Ir a" },
  { keys: "Esc", what: "Cerrar ventanas y menús", group: "Global" },
];
