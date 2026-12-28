import type { ComponentProps } from "react";

import { cn } from "@/utils/cn";

export function Select({ className, ...props }: ComponentProps<"select">) {
  return (
    <select
      className={cn("h-8 rounded-md border border-input bg-card px-2", className)}
      {...props}
    />
  );
}
