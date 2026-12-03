// Cliente HTTP pequeño para el navegador: errores uniformes, sin caché y con tiempo límite.
// Si la API responde { error: "..." } se lanza ese mensaje tal cual para mostrarlo en la UI.

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type Options = RequestInit & { timeoutMs?: number };

export async function fetchJSON<T = unknown>(url: string, opts: Options = {}): Promise<T> {
  const { timeoutMs = 20000, headers, ...rest } = opts;
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      cache: "no-store",
      ...rest,
      headers: { ...(rest.body ? { "Content-Type": "application/json" } : {}), ...headers },
      signal: ctrl.signal,
    });
    const data = await res.json().catch(() => ({} as Record<string, unknown>));
    if (!res.ok) {
      const msg = (data as { error?: string })?.error || `Error ${res.status}`;
      throw new ApiError(msg, res.status);
    }
    return data as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    if ((e as Error)?.name === "AbortError") throw new ApiError("La operación tardó demasiado", 408);
    throw new ApiError("No se pudo conectar con el servidor", 0);
  } finally {
    clearTimeout(t);
  }
}

export function errorText(e: unknown, fallback = "Algo salió mal"): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error && e.message) return e.message;
  return fallback;
}
