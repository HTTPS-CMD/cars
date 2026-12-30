import { Badge, type BadgeTone } from "@/components/ui/misc";

const TONES: Record<string, BadgeTone> = {
  // generic
  active: "success", approved: "success", verified: "success", paid: "success", succeeded: "success", completed: "success", delivered: "success",
  confirmed: "primary", published: "success", sent: "success", resolved: "success", processed: "success", accepted: "success", ok: "success",
  rewarded: "success", collected: "success", awarded: "success",
  pending: "warning", awaiting_confirmation: "warning", awaiting_approval: "warning", requested: "warning", submitted: "primary", open: "primary",
  needs_documents: "warning", upcoming: "warning", queued: "warning", pending_payment: "warning", partially_paid: "warning", unpaid: "warning",
  waiting_user: "warning", under_review: "primary", countered: "accent", in_progress: "primary", inspection: "primary", received: "primary",
  checked_in: "primary", preparing: "primary", ready_to_ship: "primary", shipped: "primary", in_transit: "primary", awaiting_parts: "accent",
  parts_ordered: "accent", parts_received: "primary", quality_check: "primary", ready: "success", processing: "primary", issued: "primary",
  claimed: "accent", return_requested: "accent", scheduled: "primary", credit: "neutral",
  rejected: "danger", cancelled: "danger", failed: "danger", suspended: "danger", overdue: "danger", expired: "neutral", void: "neutral",
  no_show: "danger", gave_up: "danger", withdrawn: "neutral", returned: "neutral", refunded: "neutral", partially_refunded: "accent",
  inactive: "neutral", draft: "neutral", closed: "neutral", deactivated: "neutral", hidden: "neutral", reversed: "neutral", unknown: "neutral",
  ended: "neutral", superseded: "neutral", not_requested: "neutral", pending_review: "warning", skipped: "neutral",
};

export function StatusBadge({ status, label }: { status?: string | null; label?: string | null }) {
  if (!status) return null;
  return (
    <Badge tone={TONES[status] ?? "neutral"}>
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" aria-hidden />
      {label || status}
    </Badge>
  );
}
