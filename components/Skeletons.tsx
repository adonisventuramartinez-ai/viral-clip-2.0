/** Piezas de carga para no mostrar pantallas en blanco. */
export function CardSkeleton() {
  return (
    <div className="card" style={{ padding: 16 }}>
      <div className="sk" style={{ height: 150, borderRadius: 12 }} />
      <div className="sk" style={{ height: 14, width: "70%", marginTop: 12 }} />
      <div className="sk" style={{ height: 12, width: "45%", marginTop: 8 }} />
    </div>
  );
}

export function ClipsSkeleton({ n = 6 }: { n?: number }) {
  return (
    <div className="clips" aria-busy="true" aria-label="Cargando clips">
      {Array.from({ length: n }).map((_, i) => <CardSkeleton key={i} />)}
    </div>
  );
}

export function RowsSkeleton({ n = 5 }: { n?: number }) {
  return (
    <div aria-busy="true" style={{ display: "grid", gap: 10 }}>
      {Array.from({ length: n }).map((_, i) => (
        <div key={i} className="sk" style={{ height: 54, borderRadius: 12 }} />
      ))}
    </div>
  );
}
