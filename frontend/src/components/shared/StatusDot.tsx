import { cn } from "@/utils/cn";

export type Tone = "success" | "warning" | "error" | "neutral";

const tones: Record<Tone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  error: "bg-destructive",
  neutral: "bg-input",
};

/** Decorative: always place it next to text that says the same thing. */
export function StatusDot({ tone }: { tone: Tone }) {
  return <span aria-hidden className={cn("size-2 shrink-0 rounded-full", tones[tone])} />;
}
