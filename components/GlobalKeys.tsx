"use client";
import { useRouter } from "next/navigation";
import { useMemo } from "react";

import { useHotkeys } from "@/lib/useHotkeys";

/** Atajos globales: "g" + letra para navegar y "?" para la lista. */
export default function GlobalKeys() {
  const router = useRouter();
  const map = useMemo(() => ({
    "g b": () => router.push("/biblioteca"),
    "g e": () => router.push("/editor"),
    "g p": () => router.push("/panel"),
    "g c": () => router.push("/crear-ia"),
    "g a": () => router.push("/analizar"),
    "g v": () => router.push("/en-vivo"),
    "g l": () => router.push("/laboratorio"),
    "g m": () => router.push("/miniaturas"),
    "g k": () => router.push("/comparar"),
    "g d": () => router.push("/calendario"),
    "g t": () => router.push("/trabajos"),
    "g s": () => router.push("/salud"),
    "g q": () => router.push("/cola"),
    "?": () => router.push("/atajos"),
  }), [router]);

  useHotkeys(map);
  return null;
}
