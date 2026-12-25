// Navegación única para la barra lateral y el buscador (Ctrl+K).
export type NavItem = { href: string; label: string; group: string; d: string };

export const NAV: NavItem[] = [
  // Crear
  { href: "/crear", label: "Proyecto", group: "Crear", d: "M4 5h16v14H4zM4 9h16M9 5v14" },
  { href: "/crear-ia", label: "Crear con IA", group: "Crear", d: "M5 19l10-10M15 5l1-3 1 3 3 1-3 1-1 3-1-3-3-1zM4 4l1 3 3 1-3 1-1 3-1-3-3-1 3-1z" },
  { href: "/historias", label: "Historias animadas", group: "Crear", d: "M5 3h14v18H5zM9 9h.01M15 9h.01M9 14c2 2 4 2 6 0" },
  { href: "/analizar", label: "Analizar video", group: "Crear", d: "M4 5h16v14H4zM10 9l5 3-5 3z" },
  { href: "/viral", label: "Hacerlo viral", group: "Crear", d: "M12 3c1 3 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z" },
  { href: "/bandeja", label: "Bandeja de aprobación", group: "Crear", d: "M3 13h5l1 3h6l1-3h5M5 13l2-8h10l2 8v6H5z" },
  { href: "/laboratorio", label: "Laboratorio viral", group: "Crear", d: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7 15h10" },
  { href: "/miniaturas", label: "Miniaturas 9:16", group: "Crear", d: "M3 5h18v14H3zM3 15l5-5 4 4 3-3 6 6M16 9h.01" },
  { href: "/buscador", label: "Buscador viral", group: "Crear", d: "M11 3a8 8 0 1 0 4.9 14.3l4.4 4.4 1.4-1.4-4.4-4.4A8 8 0 0 0 11 3zm0 2a6 6 0 1 1 0 12 6 6 0 0 1 0-12z" },

  // Analizar
  { href: "/estadisticas", label: "Retención", group: "Analizar", d: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3" },
  { href: "/calibracion", label: "Calibración y A/B", group: "Analizar", d: "M12 3v3M12 18v3M3 12h3M18 12h3M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z" },
  { href: "/comparar", label: "Comparar clips", group: "Analizar", d: "M6 4v16M18 4v16M6 9h5M13 15h5" },
  { href: "/mi-pagina", label: "Mi página", group: "Analizar", d: "M3 12l4-4 4 4 5-6 5 6M3 20h18" },
  { href: "/en-vivo", label: "En vivo", group: "Analizar", d: "M12 12m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M7.5 7.5a6 6 0 0 0 0 9M16.5 7.5a6 6 0 0 1 0 9M4.5 4.5a10 10 0 0 0 0 15M19.5 4.5a10 10 0 0 1 0 15" },

  // Publicar
  { href: "/conectar", label: "Conectar cuentas", group: "Publicar", d: "M9 7V3M15 7V3M7 7h10v4a5 5 0 0 1-10 0zM12 16v5" },
  { href: "/facebook", label: "Facebook", group: "Publicar", d: "M12 2C6.477 2 2 6.477 2 12c0 4.991 3.657 9.128 8.438 9.878v-6.987h-2.54V12h2.54V9.797c0-2.506 1.492-3.89 3.777-3.89 1.094 0 2.238.195 2.238.195v2.46h-1.26c-1.243 0-1.63.771-1.63 1.562V12h2.773l-.443 2.89h-2.33v6.988C18.343 21.128 22 16.991 22 12c0-5.523-4.477-10-10-10z" },
  { href: "/autopiloto", label: "Piloto automático", group: "Publicar", d: "M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2zM9 20h6M10 22h4" },
  { href: "/programas", label: "Programas", group: "Publicar", d: "M4 7h16v11H4zM8 3l4 4 4-4" },
  { href: "/calendario", label: "Calendario", group: "Publicar", d: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M8 14h2M12 14h2M16 14h2" },
  { href: "/auto", label: "Clips automáticos", group: "Publicar", d: "M13 2L4 14h7l-1 8 9-12h-7z" },
  { href: "/cola", label: "Cola", group: "Publicar", d: "M8 6h12M8 12h12M8 18h12M3.5 6h.01M3.5 12h.01M3.5 18h.01" },

  // Biblioteca
  { href: "/biblioteca", label: "Biblioteca", group: "Biblioteca", d: "M5 4h4v16H5zM11 4h4v16h-4zM17 6l3 .8-3.5 13.2-3-.8" },
  { href: "/editor", label: "Editor", group: "Biblioteca", d: "M4 20h16M6 16l9-9 3 3-9 9H6zM14 6l3-3 3 3-3 3" },
  { href: "/resumen", label: "Crear resumen", group: "Biblioteca", d: "M4 4h16v16H4zM8 8h8M8 12h8M8 16h5" },

  // Sistema
  { href: "/panel", label: "Centro de mando", group: "Sistema", d: "M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 8h6V4h-6z" },
  { href: "/trabajos", label: "Trabajos del worker", group: "Sistema", d: "M4 7h16v13H4zM8 4v6M12 4v6M16 4v6M8 14h8M8 17h5" },
  { href: "/actividad", label: "Actividad", group: "Sistema", d: "M3 12h4l2-5 3 10 2-5h5" },
  { href: "/salud", label: "Salud del sistema", group: "Sistema", d: "M3 12h4l2-5 3 10 2-5h5" },
  { href: "/atajos", label: "Atajos de teclado", group: "Sistema", d: "M4 7h16v10H4zM8 11h.01M12 11h.01M16 11h.01M8 14h8" },
  { href: "/ajustes", label: "Ajustes IA", group: "Sistema", d: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19 12l2-1-2-4-2 1a7 7 0 0 0-2-1l-.5-2h-5L9 8a7 7 0 0 0-2 1L5 8l-2 4 2 1a7 7 0 0 0 0 2l-2 1 2 4 2-1a7 7 0 0 0 2 1l.5 2h5l.5-2a7 7 0 0 0 2-1l2 1 2-4-2-1" },
  { href: "/ayuda", label: "Ayuda", group: "Sistema", d: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.8.4-1 1-1 1.7M12 17h.01" },
];

export const NAV_GROUPS = ["Crear", "Analizar", "Publicar", "Biblioteca", "Sistema"];
