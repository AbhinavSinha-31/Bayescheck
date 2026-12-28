/** Placeholder blocks with a text alternative. They never imitate real values. */
export function Loading({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div role="status" className="space-y-3 rounded-lg border bg-card p-5">
      <span className="text-muted-foreground">{label}</span>
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} aria-hidden className="h-4 animate-pulse rounded-sm bg-muted" />
      ))}
    </div>
  );
}
