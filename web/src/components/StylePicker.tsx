import { useEffect, useState } from "react";
import { Check, Sparkles } from "lucide-react";
import { api, Style } from "@/api";
import { cn } from "@/lib/utils";

/** Style cards. No status labels: every style is approved (phase B). */
export function StylePicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const [styles, setStyles] = useState<Style[]>([]);
  useEffect(() => {
    api.styles().then(setStyles).catch(() => undefined);
  }, []);
  const chosen = styles.find((s) => s.id === value);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <Option active={value === "auto"} onClick={() => onChange("auto")}
          title={<span className="flex items-center gap-1.5"><Sparkles className="size-3.5" /> Editor chooses</span>}
          note="Picks the best style per clip" />
        {styles.map((s) => (
          <Option key={s.id} active={value === s.id} onClick={() => onChange(s.id)} title={s.name}
            note={s.best_for} />
        ))}
      </div>
      {chosen?.avoid_for && (
        <p className="text-muted-foreground text-xs"><span className="text-foreground font-medium">Avoid for:</span> {chosen.avoid_for}</p>
      )}
    </div>
  );
}

function Option(props: { active: boolean; onClick: () => void; title: React.ReactNode; note: string }) {
  return (
    <button type="button" onClick={props.onClick} title={props.note}
      className={cn("relative rounded-lg border bg-card p-3 text-left transition hover:border-primary/40 hover:shadow-sm",
        props.active && "border-primary ring-primary ring-1")}>
      {props.active && <Check className="text-primary absolute top-2.5 right-2.5 size-4" />}
      <span className="block pr-5 text-sm font-medium">{props.title}</span>
      <span className="text-muted-foreground mt-0.5 line-clamp-2 block text-xs">{props.note}</span>
    </button>
  );
}
