import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatCount } from "@/utils/format";

interface PagerProps {
  /** What is counted, such as "Rows". */
  label: string;
  offset: number;
  limit: number;
  total: number;
  onChange: (offset: number) => void;
}

export function Pager({ label, offset, limit, total, onChange }: PagerProps) {
  const last = Math.max(0, Math.floor((total - 1) / limit) * limit);
  const steps = [
    { name: "First", icon: ChevronsLeft, to: 0, disabled: offset === 0 },
    { name: "Previous", icon: ChevronLeft, to: Math.max(0, offset - limit), disabled: offset === 0 },
    { name: "Next", icon: ChevronRight, to: offset + limit, disabled: offset >= last },
    { name: "Last", icon: ChevronsRight, to: last, disabled: offset >= last },
  ];
  return (
    <nav aria-label={`${label} pages`} className="flex items-center gap-1">
      <p role="status" className="mr-2 text-muted-foreground tabular-nums">
        {label} {formatCount(total === 0 ? 0 : offset + 1)}–
        {formatCount(Math.min(offset + limit, total))} of {formatCount(total)}
      </p>
      {steps.map(({ name, icon: Icon, to, disabled }) => (
        <Button
          key={name}
          variant="ghost"
          size="icon"
          className="size-8"
          aria-label={`${name} ${label.toLowerCase()}`}
          // Not "disabled", which would drop keyboard focus on reaching the last page.
          aria-disabled={disabled}
          onClick={() => !disabled && onChange(to)}
        >
          <Icon className={disabled ? "opacity-35" : undefined} />
        </Button>
      ))}
    </nav>
  );
}
