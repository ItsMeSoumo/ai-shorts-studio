import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

/** A simple horizontal step tracker: done steps get a tick, the current one is highlighted. */
export function Steps({ steps, current, failed }: { steps: string[]; current: number; failed?: boolean }) {
  return (
    <ol className="flex flex-wrap items-center gap-x-2 gap-y-2 text-sm">
      {steps.map((label, i) => {
        const done = i < current;
        const now = i === current;
        return (
          <li key={label} className="flex items-center gap-2">
            <span className={cn("flex size-6 items-center justify-center rounded-full border text-xs font-semibold",
              done && "border-primary bg-primary text-primary-foreground",
              now && !failed && "border-primary text-primary ring-primary/20 ring-4",
              now && failed && "border-destructive text-destructive",
              !done && !now && "text-muted-foreground")}>
              {done ? <Check className="size-3.5" /> : i + 1}
            </span>
            <span className={cn(now ? "font-medium" : "text-muted-foreground")}>{label}</span>
            {i < steps.length - 1 && <span className="bg-border mx-1 hidden h-px w-6 sm:block" />}
          </li>
        );
      })}
    </ol>
  );
}
