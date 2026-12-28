import { cn } from "@/utils/cn";

/** Decorative: always place it next to the percentage it shows. */
export function Bar({ percent, className }: { percent: number; className?: string }) {
  return (
    <span aria-hidden className="block h-1.5 overflow-hidden rounded-full bg-muted">
      <span
        className={cn("block h-full rounded-full bg-primary", percent > 0 && "min-w-0.5", className)}
        style={{ width: `${percent}%` }}
      />
    </span>
  );
}
