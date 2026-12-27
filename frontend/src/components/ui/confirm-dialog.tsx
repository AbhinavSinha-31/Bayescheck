import * as Dialog from "@radix-ui/react-dialog";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

interface ConfirmDialogProps {
  trigger: ReactNode;
  title: string;
  children: ReactNode;
  error?: string;
  confirmLabel: string;
  pending: boolean;
  onConfirm: () => void;
}

/** Asks before something that cannot be undone. Focus starts on Cancel, the safe answer. */
export function ConfirmDialog({
  trigger,
  title,
  children,
  error,
  confirmLabel,
  pending,
  onConfirm,
}: ConfirmDialogProps) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 animate-appear bg-foreground/25" />
        <Dialog.Content
          role="alertdialog"
          className="fixed inset-x-4 top-[20vh] z-50 mx-auto max-w-md animate-appear rounded-lg border bg-card p-5 shadow-xl"
        >
          <Dialog.Title className="font-semibold">{title}</Dialog.Title>
          <Dialog.Description asChild>
            <div className="mt-1.5 break-words text-muted-foreground">{children}</div>
          </Dialog.Description>
          {error && (
            <p role="alert" className="mt-3 rounded-md border border-destructive/40 p-3">
              {error}
            </p>
          )}
          <div className="mt-5 flex justify-end gap-2">
            <Dialog.Close asChild>
              <Button variant="outline">Cancel</Button>
            </Dialog.Close>
            <Button variant="destructive" onClick={onConfirm} disabled={pending}>
              {confirmLabel}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
