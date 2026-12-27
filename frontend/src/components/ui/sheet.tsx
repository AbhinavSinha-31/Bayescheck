import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/utils/cn";

interface SheetProps {
  trigger: ReactNode;
  title: string;
  description: string;
  side: "left" | "right";
  children: ReactNode;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** A panel that slides in from the side, with focus trapping and Escape handled by Radix. */
export function Sheet({
  trigger,
  title,
  description,
  side,
  children,
  open,
  onOpenChange,
}: SheetProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-foreground/25" />
        <Dialog.Content
          className={cn(
            "fixed inset-y-0 z-50 flex w-80 max-w-[85vw] flex-col bg-card shadow-xl transition-transform duration-200 starting:translate-x-0",
            side === "left"
              ? "left-0 border-r starting:-translate-x-full"
              : "right-0 border-l starting:translate-x-full",
          )}
        >
          <div className="flex h-14 shrink-0 items-center justify-between border-b pr-2 pl-5">
            <Dialog.Title className="font-semibold">{title}</Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          <Dialog.Description className="sr-only">{description}</Dialog.Description>
          <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
