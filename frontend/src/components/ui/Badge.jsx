const TONES = {
  neutral: "bg-zinc-800/80 text-zinc-300 border-zinc-700",
  success: "bg-emerald-950/60 text-emerald-300 border-emerald-800/60",
  warning: "bg-amber-950/60 text-amber-300 border-amber-800/60",
  danger: "bg-red-950/70 text-red-300 border-red-800/70",
  info: "bg-zinc-800 text-zinc-100 border-zinc-600",
};

const STATUS_TONE_MAP = {
  active: "success",
  completed: "success",
  paid: "success",
  approved: "success",
  success: "success",
  pending: "warning",
  partial: "warning",
  in_progress: "info",
  lead: "info",
  on_leave: "warning",
  high: "warning",
  urgent: "danger",
  low: "neutral",
  medium: "info",
  inactive: "neutral",
  cancelled: "danger",
  rejected: "danger",
  failed: "danger",
  admin: "danger",
  employee: "neutral",
};

export function Badge({ children, tone, className = "" }) {
  const key = String(children || "").toLowerCase().replace(/\s+/g, "_");
  const resolved = tone || STATUS_TONE_MAP[key] || "neutral";

  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium capitalize ${
        TONES[resolved] || TONES.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}
