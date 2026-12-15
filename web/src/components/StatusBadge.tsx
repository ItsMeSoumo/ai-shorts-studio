import { JobStatus, SOURCE_LABEL, SourceStatus, STATUS_LABEL } from "@/api";
import { cn } from "@/lib/utils";

const TONE = {
  busy: "bg-blue-50 text-blue-700 ring-blue-200",
  wait: "bg-amber-50 text-amber-800 ring-amber-200",
  good: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  bad: "bg-red-50 text-red-700 ring-red-200",
  plain: "bg-muted text-muted-foreground ring-border",
};

const JOB_TONE: Record<JobStatus, keyof typeof TONE> = {
  queued: "busy", running: "busy", waiting_limit: "wait", done: "wait", needs_human: "wait",
  failed: "bad", approved: "good", rejected: "bad", stopped: "plain",
};
const SOURCE_TONE: Record<SourceStatus, keyof typeof TONE> = {
  queued: "busy", analyzing: "busy", cut_requested: "busy", cutting: "busy", ready: "wait", failed: "bad",
};

export function StatusBadge(props: { job?: JobStatus; source?: SourceStatus; className?: string; big?: boolean }) {
  const tone = props.job ? JOB_TONE[props.job] : props.source ? SOURCE_TONE[props.source] : "plain";
  const label = props.job ? STATUS_LABEL[props.job] : props.source ? SOURCE_LABEL[props.source] : "";
  const pulsing = tone === "busy";
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset",
      TONE[tone], props.big && "px-3 py-1 text-sm", props.className)}>
      {pulsing && <span className="size-1.5 animate-pulse rounded-full bg-current" />}
      {label}
    </span>
  );
}
