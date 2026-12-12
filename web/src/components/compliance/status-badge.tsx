import { CheckCircle2, AlertTriangle, XCircle, Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ComplianceVerdict } from "@/types/panoptes";

interface StatusBadgeProps {
  status: ComplianceVerdict | string;
  className?: string;
  compact?: boolean;
}

const STATUS_META: Record<
  ComplianceVerdict,
  {
    label: string;
    shortLabel: string;
    classes: string;
    Icon: typeof CheckCircle2;
  }
> = {
  PASS: {
    label: "PASS",
    shortLabel: "PASS",
    classes:
      "border-[var(--status-pass-border)] bg-[var(--status-pass-surface)] text-[var(--status-pass)]",
    Icon: CheckCircle2,
  },
  FAIL: {
    label: "FAIL",
    shortLabel: "FAIL",
    classes:
      "border-[var(--status-fail-border)] bg-[var(--status-fail-surface)] text-[var(--status-fail)]",
    Icon: XCircle,
  },
  REVIEW: {
    label: "REVIEW REQUIRED",
    shortLabel: "REVIEW",
    classes:
      "border-[var(--status-review-border)] bg-[var(--status-review-surface)] text-[var(--status-review)]",
    Icon: AlertTriangle,
  },
  EXEMPT: {
    label: "EXEMPT",
    shortLabel: "EXEMPT",
    classes:
      "border-[var(--status-exempt-border)] bg-[var(--status-exempt-surface)] text-[var(--status-exempt)]",
    Icon: Info,
  },
};

export function StatusBadge({ status, className, compact = false }: StatusBadgeProps) {
  const normalized = (status?.toUpperCase() || "FAIL") as ComplianceVerdict;
  const meta = STATUS_META[normalized] ?? STATUS_META.FAIL;
  const Icon = meta.Icon;

  return (
    <Badge
      variant="outline"
      className={cn(
        "inline-flex items-center gap-1.5 font-semibold tracking-wide whitespace-nowrap",
        meta.classes,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{compact ? meta.shortLabel : meta.label}</span>
    </Badge>
  );
}
