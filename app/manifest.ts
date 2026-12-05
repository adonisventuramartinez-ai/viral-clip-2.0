import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ClipForge — clips virales",
    short_name: "ClipForge",
    description: "Convierte streams y videos en clips verticales con subtítulos, listos para TikTok, Reels y Shorts.",
    start_url: "/",
    display: "standalone",
    background_color: "#0b0b12",
    theme_color: "#6366f1",
    orientation: "portrait",
    lang: "es",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Crear clip", url: "/crear" },
      { name: "Biblioteca", url: "/biblioteca" },
      { name: "Reciclaje", url: "/reciclaje" },
    ],
  };
}
