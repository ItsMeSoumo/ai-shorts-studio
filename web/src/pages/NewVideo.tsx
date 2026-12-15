import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Clapperboard, Film, KeyRound, Loader2, Scissors } from "lucide-react";
import { DriveFile, driveApi, DriveStatus, fmtTime, Source, sourcesApi } from "@/api";
import { DriveLinkField } from "@/components/DriveLinkField";
import { ModelPicker } from "@/components/ModelPicker";
import { SpeedPicker } from "@/components/SpeedPicker";
import { StylePicker } from "@/components/StylePicker";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

export const COUNTS: { value: number; label: string }[] = [
  { value: 1, label: "1" }, { value: 2, label: "2" }, { value: 3, label: "3" },
  { value: 5, label: "5" }, { value: 10, label: "10" }, { value: 0, label: "Max" },
];

/** Videos come in only as Google Drive links (ADR-0007). */
export function NewVideo({ onCreated }: { onCreated: (s: Source) => void }) {
  const [status, setStatus] = useState<DriveStatus | null>(null);
  const [kind, setKind] = useState<"long" | "single">("long");
  const [file, setFile] = useState<DriveFile | null>(null);
  const [link, setLink] = useState("");
  const [finder, setFinder] = useState<"ai" | "manual">("ai");
  const [target, setTarget] = useState(60);
  const [count, setCount] = useState(3);
  const [style, setStyle] = useState("auto");
  const [notes, setNotes] = useState("");
  const [model, setModel] = useState<string | null>(null);
  const [speed, setSpeed] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    driveApi.status().then(setStatus).catch(() => setStatus({ configured: false }));
  }, []);

  const tooLongForSingle = kind === "single" && file?.duration_s != null && file.duration_s > 120;

  async function start() {
    if (!file) return;
    setBusy(true);
    try {
      const src = await sourcesApi.create(kind === "single"
        ? { link, finder: "single", style, notes, model, speed }
        : { link, finder, target_seconds: target, requested: count });
      toast.success(kind === "single" ? "Downloading, then the editor starts" : "Downloading, then finding moments");
      onCreated(src);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg"><Clapperboard className="size-5" /> Make shorts</CardTitle>
        <CardDescription>Paste the Google Drive link of the video. Nothing is posted without your approval.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {status && !status.configured && <DriveSetupNotice error={status.error} />}

        <Tabs value={kind} onValueChange={(v) => setKind(v as "long" | "single")}>
          <TabsList className="grid h-auto w-full grid-cols-2">
            <TabsTrigger value="long" className="h-auto min-w-0 whitespace-normal"><Film className="size-4" /> Long video → many shorts</TabsTrigger>
            <TabsTrigger value="single" className="h-auto min-w-0 whitespace-normal"><Scissors className="size-4" /> One clip (30–60 s)</TabsTrigger>
          </TabsList>

          <div className="pt-5">
            <DriveLinkField status={status} file={file} onFile={(f, l) => { setFile(f); setLink(l); }}
              hint={status?.email ? `Share the file (Viewer) with ${status.email}, or put it in the Shorts Inbox folder.` : undefined} />
          </div>

          <TabsContent value="long" className="space-y-5 pt-5">
            <Field label="Who picks the moments?">
              <Choice value={finder} onChange={(v) => setFinder(v as "ai" | "manual")}
                items={[["ai", "AI finds clips"], ["manual", "I'll pick the times"]]} />
              <Hint>{finder === "ai" ? "You still tick, edit or add clips before anything is edited."
                : "You get the transcript with times and choose start and end yourself."}</Hint>
            </Field>
            <Field label="Short length">
              <Choice value={String(target)} onChange={(v) => setTarget(Number(v))} items={[["30", "30 s"], ["45", "45 s"], ["60", "60 s"]]} />
              <Hint>Cuts land on sentence ends: 30 s means 26–36 s, 45 s means 40–50 s, 60 s means 50–62 s.</Hint>
            </Field>
            {finder === "ai" && (
              <Field label="How many shorts?">
                <Choice value={String(count)} onChange={(v) => setCount(Number(v))}
                  items={COUNTS.map((c) => [String(c.value), c.label])} />
                <Hint>"Up to": if the video has fewer strong moments you get only those, with a note. Max = every strong moment (capped at 15).</Hint>
              </Field>
            )}
          </TabsContent>

          <TabsContent value="single" className="space-y-5 pt-5">
            {tooLongForSingle && (
              <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
                This video is {fmtTime(file!.duration_s!)} long. Use “Long video → many shorts” instead.
              </p>
            )}
            <Field label="Style"><StylePicker value={style} onChange={setStyle} /></Field>
            <Field label="Editor model">
              <ModelPicker value={model} onChange={setModel} />
              <Hint>Only for this short. Any style works with any model.</Hint>
            </Field>
            <Field label="Presenter speed">
              <SpeedPicker value={speed} onChange={setSpeed} />
              <Hint>Makes the presenter talk a little faster: voice and picture together, same pitch.</Hint>
            </Field>
            <Field label="Notes for the editor (optional)">
              <Textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g. keep it calm, end on 'same address'" />
            </Field>
          </TabsContent>
        </Tabs>

        <Button size="lg" className="w-full" disabled={!file || busy || tooLongForSingle || !status?.configured}
          onClick={start}>
          {busy && <Loader2 className="size-4 animate-spin" />}
          {kind === "single" ? "Start editing" : finder === "ai" ? "Find moments" : "Get the transcript"}
        </Button>
      </CardContent>
    </Card>
  );
}

export function Choice(props: { value: string; onChange: (v: string) => void; items: [string, string][] }) {
  return (
    <ToggleGroup type="single" variant="outline" value={props.value}
      onValueChange={(v) => v && props.onChange(v)} className="flex-wrap justify-start">
      {props.items.map(([v, label]) => (
        <ToggleGroupItem key={v} value={v} className="data-[state=on]:bg-primary data-[state=on]:text-primary-foreground px-4">
          {label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="space-y-2"><Label className="text-sm font-medium">{label}</Label>{children}</div>;
}

function Hint({ children }: { children: React.ReactNode }) {
  return <p className="text-muted-foreground text-xs">{children}</p>;
}

function DriveSetupNotice({ error }: { error?: string }) {
  return (
    <div className="flex gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      <KeyRound className="mt-0.5 size-4 shrink-0" />
      <div>
        <p className="font-medium">Google Drive import isn't set up yet</p>
        <p className="mt-1 text-amber-800">
          {error ?? "Set GOOGLE_SERVICE_ACCOUNT_FILE to the service account's key file, then restart the app."}
        </p>
      </div>
    </div>
  );
}
