"use client";

import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/misc";

export function ConfirmButton({ children, title, description, onConfirm, variant = "default", size = "sm", confirmText = "تأیید", reason, reasonLabel = "توضیحات / دلیل", disabled, loading }:
  { children: ReactNode; title: string; description?: string; onConfirm: (reason: string) => unknown; variant?: any; size?: any; confirmText?: string;
    reason?: "required" | "optional"; reasonLabel?: string; disabled?: boolean; loading?: boolean }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button variant={variant} size={size} onClick={() => setOpen(true)} disabled={disabled} loading={loading}>{children}</Button>
      <DialogContent title={title} description={description} size="sm">
        {reason && (
          <div>
            <Label htmlFor="confirm-reason">{reasonLabel}{reason === "required" && " *"}</Label>
            <Textarea id="confirm-reason" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
        )}
        <DialogFooter>
          <Button variant="ghost" onClick={() => setOpen(false)}>انصراف</Button>
          <Button variant={variant === "outline" || variant === "ghost" ? "default" : variant} loading={busy} disabled={reason === "required" && !text.trim()}
            onClick={async () => {
              setBusy(true);
              try {
                await onConfirm(text);
                setOpen(false);
                setText("");
              } catch {
                /* errors are surfaced by the caller's toast */
              } finally {
                setBusy(false);
              }
            }}>
            {confirmText}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
