import { useEffect, useState } from "react";
import { Clock } from "lucide-react";
import { LimitStatus, limitsApi } from "@/api";
import { every } from "@/lib/visibility";

const WINDOW_TEXT: Record<string, string> = { seven_day: "weekly", five_hour: "5-hour" };

/** "Sat 6 Dec, 8:30 am" in the viewer's own time zone. */
function resetTime(epochSeconds: number): string {
  return new Date(epochSeconds * 1000).toLocaleString(undefined, {
    weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit",
  });
}

/** Why a queued job does not start: the worker holds new jobs while Claude's usage window is nearly full
 * (LIMIT_PAUSE_UTILIZATION). Shows nothing when the worker is free. */
export function LimitNotice({ what = "New jobs" }: { what?: string }) {
  const [s, setS] = useState<LimitStatus | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () => limitsApi.get().then((x) => alive && setS(x)).catch(() => undefined);
    load();
    const stop = every(load, 60_000);
    return () => { alive = false; stop(); };
  }, []);
  if (!s?.paused || !s.until) return null;
  const used = s.utilization != null ? ` (${Math.round(s.utilization * 100)}% used)` : "";
  const window_ = s.window ? `${WINDOW_TEXT[s.window] ?? s.window} ` : "";
  return (
    <p className="flex items-start gap-2 rounded-md bg-amber-50 p-2 text-xs text-amber-900">
      <Clock className="mt-0.5 size-3.5 shrink-0" />
      <span>{what} wait for the Claude {window_}usage limit{used}. It resets on <b>{resetTime(s.until)}</b>, then they start by
        themselves.</span>
    </p>
  );
}
