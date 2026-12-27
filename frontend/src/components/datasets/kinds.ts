import { Binary, CalendarClock, CircleDashed, Hash, Tags, Type, type LucideIcon } from "lucide-react";

import type { ColumnKind } from "@/types/api";

export const KINDS: Record<ColumnKind, { label: string; icon: LucideIcon }> = {
  numeric: { label: "Number", icon: Hash },
  boolean: { label: "True or false", icon: Binary },
  datetime: { label: "Date or time", icon: CalendarClock },
  categorical: { label: "Category", icon: Tags },
  text: { label: "Text", icon: Type },
  empty: { label: "Empty", icon: CircleDashed },
};
