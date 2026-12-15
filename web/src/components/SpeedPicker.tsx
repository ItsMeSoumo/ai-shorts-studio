import { Gauge } from "lucide-react";
import { cn } from "@/lib/utils";

/** Presenter speeds a short may use (ADR-0031); must match app/speed.py SPEEDS. */
export const SPEEDS = [1, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.4, 1.5];

/** From 1.3x a voice can sound rushed: the label says so, so marketing listens with Preview first. */
const label = (s: number) => (s === 1 ? "Normal (1x)" : s >= 1.3 ? `${s}x faster (can sound rushed)` : `${s}x faster`);

/** Pick how fast the presenter talks in the short. null = normal speed (or, with inheritLabel, the batch choice). */
export function SpeedPicker(props: {
  value: number | null;
  onChange: (speed: number | null) => void;
  /** Label of the empty choice, e.g. "Speed: same as below" for one clip in a batch. */
  inheritLabel?: string;
  compact?: boolean;
  className?: string;
}) {
  return (
    <label className={cn("inline-flex items-center gap-1.5 text-sm", props.className)}
      title="Speeds up the presenter's voice and picture together; the voice keeps its pitch">
      {!props.compact && <Gauge className="text-muted-foreground size-4" />}
      {!props.compact && <span className="text-muted-foreground">Speed</span>}
      <select value={props.value ?? ""} aria-label="Presenter speed"
        onChange={(e) => props.onChange(e.target.value === "" ? null : Number(e.target.value))}
        className="border-input bg-background h-8 rounded-md border px-2 text-sm">
        {props.inheritLabel && <option value="">{props.inheritLabel}</option>}
        {SPEEDS.map((s) => <option key={s} value={props.inheritLabel || s !== 1 ? s : ""}>{label(s)}</option>)}
      </select>
    </label>
  );
}

/** Small badge with the presenter speed of a short; nothing at normal speed. */
export function SpeedBadge({ speed, className }: { speed: number | null | undefined; className?: string }) {
  if (!speed || speed === 1) return null;
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium", className)}
      title="Presenter speed">
      <Gauge className="size-3" />{speed}x
    </span>
  );
}
