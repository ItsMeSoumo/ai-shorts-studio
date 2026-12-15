import { useEffect, useState } from "react";
import { Cpu } from "lucide-react";
import { EditorModels, modelLabel, modelsApi } from "@/api";
import { cn } from "@/lib/utils";

let cached: Promise<EditorModels> | null = null;
function loadModels(): Promise<EditorModels> {
  cached ??= modelsApi.get().catch((e) => {
    cached = null;
    throw e;
  });
  return cached;
}

const HINT: Record<string, string> = {
  sonnet: "faster, uses less of the Claude limit",
  opus: "best quality, uses about twice the Claude limit",
};

/** Pick the editor model for one short (or a batch). "" = the server default. Never tied to a style. */
export function ModelPicker(props: {
  value: string | null;
  onChange: (model: string | null) => void;
  /** Label of the empty choice, e.g. "Same as above" for one clip in a batch. */
  inheritLabel?: string;
  compact?: boolean;
  className?: string;
}) {
  const [info, setInfo] = useState<EditorModels | null>(null);
  useEffect(() => {
    loadModels().then(setInfo).catch(() => undefined);
  }, []);
  if (!info) return null;
  const empty = props.inheritLabel ?? `Default (${modelLabel(info.default)})`;
  const hint = props.value ? HINT[modelLabel(props.value).split(" ")[0].toLowerCase()] : undefined;

  return (
    <label className={cn("inline-flex items-center gap-1.5 text-sm", props.className)}
      title={hint ?? "The Claude model that edits this short"}>
      {!props.compact && <Cpu className="text-muted-foreground size-4" />}
      {!props.compact && <span className="text-muted-foreground">Model</span>}
      <select value={props.value ?? ""} onChange={(e) => props.onChange(e.target.value || null)}
        aria-label="Editor model"
        className="border-input bg-background h-8 rounded-md border px-2 text-sm">
        <option value="">{empty}</option>
        {info.models.map((m) => <option key={m} value={m}>{modelLabel(m)}</option>)}
      </select>
      {!props.compact && hint && <span className="text-muted-foreground hidden text-xs sm:inline">{hint}</span>}
    </label>
  );
}

/** Small badge with the model a short was made with. */
export function ModelBadge({ model, className }: { model: string | null | undefined; className?: string }) {
  if (!model) return null;
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium", className)}
      title={model}>
      <Cpu className="size-3" />{modelLabel(model)}
    </span>
  );
}
