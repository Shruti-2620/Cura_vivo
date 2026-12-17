import { Badge } from "./Badge";

const STATUS_MAP: Record<
  string,
  { label: string; tone: "neutral" | "citrus" | "wait" | "danger" | "ok"; breathe?: boolean }
> = {
  EXECUTING: { label: "Running", tone: "citrus", breathe: true },
  RUNNING: { label: "Running", tone: "citrus", breathe: true },
  PENDING: { label: "Queued", tone: "neutral" },
  PLANNING: { label: "Planning", tone: "neutral" },
  WAITING_FOR_APPROVAL: { label: "Needs approve", tone: "wait" },
  WAITING_FOR_REPLY: { label: "Needs reply", tone: "wait" },
  WAITING_FOR_INTEGRATION: { label: "Needs connect", tone: "wait" },
  COMPLETED: { label: "Done", tone: "ok" },
  DONE: { label: "Done", tone: "ok" },
  FAILED: { label: "Failed", tone: "danger" },
  ERROR: { label: "Failed", tone: "danger" },
  CANCELLED: { label: "Stopped", tone: "neutral" },
};

export function StatusPill({ status }: { status?: string | null }) {
  const key = String(status || "").toUpperCase();
  const mapped = STATUS_MAP[key] || {
    label: key || "—",
    tone: "neutral" as const,
  };
  return (
    <Badge
      tone={mapped.tone}
      className={mapped.breathe ? "animate-status-breathe" : ""}
    >
      {mapped.label}
    </Badge>
  );
}
