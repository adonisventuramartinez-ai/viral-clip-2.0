import "./globals.css";
import type { Metadata } from "next";
import Sidebar from "@/components/Sidebar";
import Topbar from "@/components/Topbar";
import AppFooter from "@/components/AppFooter";
import CommandPalette from "@/components/CommandPalette";
import GlobalKeys from "@/components/GlobalKeys";
import OfflineBanner from "@/components/OfflineBanner";
import ScrollTop from "@/components/ScrollTop";
import Toaster from "@/components/Toaster";
import { supabaseConfigured } from "@/lib/supabase";

export const metadata: Metadata = { title: "ClipForge · convertí tus streams en clips virales", description: "Vertical, con subtítulos y listo para TikTok, Reels y Shorts." };

// Evita el destello blanco al cargar con tema claro guardado.
const THEME_BOOT = `try{var t=localStorage.getItem('cf_theme');if(t==='claro')document.documentElement.dataset.theme='claro'}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet" />
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
      </head>
      <body>
        <div className="app">
          <Sidebar />
          <div className="main">
            <Topbar />
            <div className="page">
              {!supabaseConfigured && (
                <div className="banner">Modo demo: Supabase no está conectado. Copia <code>.env.example</code> a <code>.env.local</code> y agrega tus llaves.</div>
              )}
              {children}
              <AppFooter />
            </div>
          </div>
        </div>
        <CommandPalette />
        <GlobalKeys />
        <OfflineBanner />
        <ScrollTop />
        <Toaster />
      </body>
    </html>
  );
}
