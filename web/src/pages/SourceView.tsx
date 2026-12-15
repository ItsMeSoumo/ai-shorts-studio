import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import {
  ArrowLeft, Check, ExternalLink, Loader2, Play, Plus, RefreshCw, ScrollText, Search, Square, Trash2, TriangleAlert, X,
} from "lucide-react";
import { Clip, driveApi, fmtSize, fmtTime, JobStatus, parseTime, Pick, Source, sourcesApi, STATUS_LABEL } from "@/api";
import { StatusBadge } from "@/components/StatusBadge";
import { Steps } from "@/components/Steps";
import { ModelBadge, ModelPicker } from "@/components/ModelPicker";
import { SpeedPicker } from "@/components/SpeedPicker";
import { StylePicker } from "@/components/StylePicker";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { Choice, COUNTS } from "@/pages/NewVideo";
import { later } from "@/lib/visibility";

interface Edit {
  start: string;
  end: string;
  title: string;
  checked: boolean;
  model?: string | null;   // this short's own model; null = the batch model below
  speed?: number | null;   // this short's own presenter speed; null = the batch speed below
}

const RANGE: Record<number, [number, number]> = { 30: [26, 36], 60: [50, 62] };

function stepOf(src: Source): number {
  const st = src.stage ?? "";
  if (src.finder === "single") return src.job_id ? 1 : 0;
  if (src.status === "queued" || st.startsWith("Downloading") || st.startsWith("Waiting to download")) return 0;
  if (src.status === "analyzing") return st.startsWith("AI is") ? 2 : 1;
  if (src.status === "ready") return src.jobs > 0 ? 4 : 3;
  if (src.status === "cut_requested" || src.status === "cutting") return 4;
  return src.downloaded ? 1 : 0;
}

/** Shortlist for one Drive video: tick, edit or add clips, preview them, then make one short per clip. */
export function SourceView({ id }: { id: string }) {
  const [src, setSrc] = useState<Source | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [edits, setEdits] = useState<Record<string, Edit>>({});
  const [own, setOwn] = useState<Edit[]>([]);
  const [showMore, setShowMore] = useState(false);
  const [preview, setPreview] = useState<Range | null>(null);
  const [style, setStyle] = useState("auto");
  const [notes, setNotes] = useState("");
  const [model, setModel] = useState<string | null>(null);   // default for every ticked clip
  const [speed, setSpeed] = useState<number | null>(null);   // presenter speed for every ticked clip (ADR-0031)
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    let cancel: (() => void) | undefined;
    const load = async () => {
      try {
        const s = await sourcesApi.get(id);
        if (!alive) return;
        setSrc(s);
        const editing = s.clips?.some((c) => c.job_status === "queued" || c.job_status === "running");
        if (s.active || editing) cancel = later(load, s.active ? 2000 : 5000);
      } catch (e) {
        if (alive) setError(e instanceof Error ? e.message : String(e));
      }
    };
    load();
    return () => {
      alive = false;
      cancel?.();
    };
  }, [id, busy]);

  useEffect(() => {
    if (!src?.clips) return;
    setEdits((old) => {
      const next: Record<string, Edit> = {};
      for (const c of src.clips!) {
        if (c.state !== "suggested" && c.state !== "failed") continue;
        next[c.id] = old[c.id] ?? { start: fmtTime(c.start), end: fmtTime(c.end), title: c.title,
          checked: c.state === "suggested" && !!c.shortlisted };
      }
      return next;
    });
  }, [src]);

  const picks = useMemo(() => {
    const out: (Pick & { bad?: boolean })[] = [];
    const add = (e: Edit, cid?: string) => {
      if (!e.checked) return;
      const s = parseTime(e.start), en = parseTime(e.end);
      out.push({ id: cid, start: s ?? NaN, end: en ?? NaN, title: e.title, model: e.model ?? null, speed: e.speed ?? null,
        bad: s == null || en == null });
    };
    Object.entries(edits).forEach(([cid, e]) => add(e, cid));
    own.forEach((e) => add(e));
    return out;
  }, [edits, own]);

  if (error) return <p className="text-destructive">{error}</p>;
  if (!src) return <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Loading…</p>;

  const single = src.finder === "single";
  const clips = src.clips ?? [];
  const pickable = (c: Clip) => c.state === "suggested" || c.state === "failed";
  const main = clips.filter((c) => !pickable(c) || c.shortlisted || c.origin === "manual" || c.state === "failed");
  const more = clips.filter((c) => !main.includes(c));
  const ready = src.status === "ready" && !single;
  const soft = src.height != null && src.height < 1080;
  const steps = single ? ["Download", "Editing"]
    : ["Download", "Transcribe", src.finder === "ai" ? "Find moments" : "Transcript", "Pick clips", "Editing"];

  async function make() {
    if (picks.some((p) => p.bad)) return toast.error("Fix the times marked in red (use m:ss.s, e.g. 3:25.0)");
    setBusy(true);
    try {
      setSrc(await sourcesApi.make(id, picks.map(({ bad: _bad, ...p }) => p), style, notes, model, speed));
      setOwn([]);
      toast.success(`Cutting ${picks.length} clip${picks.length === 1 ? "" : "s"}; each becomes its own short`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <a href="#/" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> All videos
      </a>

      <Card className="shadow-sm">
        <CardHeader className="gap-4 sm:flex sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 space-y-1">
            <CardTitle className="truncate text-xl">{src.file_name}</CardTitle>
            <CardDescription className="flex flex-wrap items-center gap-x-2">
              {src.duration_s != null && <span>{fmtTime(src.duration_s)}</span>}
              {src.size ? <span>· {fmtSize(src.size)}</span> : null}
              {src.width && <span>· {src.width}×{src.height}</span>}
              {!single && <span>· {src.finder === "ai" ? "AI finds clips" : "You pick the clips"} · {src.target_seconds} s shorts</span>}
              {src.finder === "ai" && <span>· asked for {src.requested === 0 ? "Max" : src.requested}</span>}
              {src.drive_id && (
                <a className="text-primary inline-flex items-center gap-1 hover:underline" href={driveApi.link(src.drive_id)}
                  target="_blank" rel="noreferrer">· Drive <ExternalLink className="size-3" /></a>
              )}
            </CardDescription>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <StatusBadge source={src.status} big />
            <DeleteVideoButton source={src} onDeleted={() => { toast.success("Video deleted"); window.location.hash = "#/"; }}
              trigger={<Button variant="outline" size="sm"><Trash2 className="size-4" /> Delete</Button>} />
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <Steps steps={steps} current={stepOf(src)} failed={src.status === "failed"} />
          {src.active && (
            <div className="bg-muted/60 space-y-2 rounded-lg p-3">
              <p className="flex items-center gap-2 text-sm"><Loader2 className="size-4 animate-spin" /> {src.stage ?? "Working…"}</p>
              {src.progress != null && <Progress value={src.progress} />}
              <p className="text-muted-foreground text-xs">This page updates by itself.</p>
            </div>
          )}
          {src.error && <Notice tone="bad">{src.error}</Notice>}
          {soft && <Notice tone="warn">This video is {src.height}p. Cropping it to vertical 1080×1920 will look soft; 1080p or 4K is better.</Notice>}
          {src.message && <Notice tone="good">{src.message}</Notice>}
          {single && src.job_id && (
            <Button asChild><a href={`#/jobs/${encodeURIComponent(src.job_id)}`}>Open the short <ArrowLeft className="size-4 rotate-180" /></a></Button>
          )}
          {!single && <ShortsPanel clips={clips} cutting={src.status === "cutting" || src.status === "cut_requested"} />}
        </CardContent>
      </Card>

      {!single && (src.downloaded || src.clip_count > 0) && (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(320px,440px)_1fr]">
          <Card className="shadow-sm lg:sticky lg:top-20">
            <CardHeader><CardTitle className="text-base">Preview</CardTitle>
              <CardDescription>Click “Preview” on a clip to play just that part.</CardDescription></CardHeader>
            <CardContent>
              {src.downloaded ? <PreviewPlayer url={sourcesApi.videoUrl(src.id)} range={preview} /> : (
                <p className="text-sm text-muted-foreground">
                  To save space, the downloaded video is removed from this server one day after it was last used.
                  Your clips are kept. When you make shorts, the video is downloaded from Google Drive again.
                </p>
              )}
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card className="shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Clips</CardTitle>
                <CardDescription>Ticked clips are cut and edited. Change times if a cut is a little off.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {clips.length === 0 && !src.active && (
                  <p className="text-muted-foreground text-sm">No clips yet. Add your own below{src.transcript?.length ? " or pick sentences in the transcript" : ""}.</p>
                )}
                {main.map((c) => (
                  <ClipCard key={c.id} clip={c} edit={edits[c.id]} target={src.target_seconds}
                    onEdit={(e) => setEdits((all) => ({ ...all, [c.id]: e }))} onPreview={(r: Range) => setPreview({ ...r, speed: r.speed ?? speed ?? 1 })} />
                ))}
                {more.length > 0 && (
                  <Button variant="link" className="px-0" onClick={() => setShowMore((v) => !v)}>
                    {showMore ? "Hide" : "Show"} {more.length} more (weaker, or over the count)
                  </Button>
                )}
                {showMore && more.map((c) => (
                  <ClipCard key={c.id} clip={c} edit={edits[c.id]} target={src.target_seconds}
                    onEdit={(e) => setEdits((all) => ({ ...all, [c.id]: e }))} onPreview={(r: Range) => setPreview({ ...r, speed: r.speed ?? speed ?? 1 })} />
                ))}

                {ready && (
                  <div className="space-y-3 border-t pt-4">
                    <p className="text-sm font-medium">Your own clips</p>
                    {own.map((e, i) => (
                      <OwnClip key={i} edit={e} target={src.target_seconds}
                        onEdit={(n) => setOwn((o) => o.map((x, k) => (k === i ? n : x)))}
                        onRemove={() => setOwn((o) => o.filter((_, k) => k !== i))} onPreview={(r: Range) => setPreview({ ...r, speed: r.speed ?? speed ?? 1 })} />
                    ))}
                    <Button variant="outline" size="sm"
                      onClick={() => setOwn((o) => [...o, { start: "", end: "", title: "", checked: true }])}>
                      <Plus className="size-4" /> Add a clip by time
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>

            {ready && (
              <Card className="border-primary/30 shadow-sm">
                <CardHeader>
                  <CardTitle className="text-base">Make the shorts</CardTitle>
                  <CardDescription>Each ticked clip is cut from the video and edited as its own short. You review each one before posting.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <StylePicker value={style} onChange={setStyle} />
                  <div className="space-y-1">
                    <ModelPicker value={model} onChange={setModel} />
                    <p className="text-muted-foreground text-xs">For every ticked clip. A clip can pick its own model in its card. Any style works with any model.</p>
                  </div>
                  <div className="space-y-1">
                    <SpeedPicker value={speed} onChange={setSpeed} />
                    <p className="text-muted-foreground text-xs">Makes the presenter talk a little faster (voice and picture together, same pitch). A clip can pick its own speed in its card.</p>
                  </div>
                  <div className="space-y-2">
                    <Label>Notes for the editor (optional, used for every clip)</Label>
                    <Textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. keep it calm" />
                  </div>
                  <Button size="lg" className="w-full" disabled={busy || picks.length === 0} onClick={make}>
                    {busy && <Loader2 className="size-4 animate-spin" />}
                    Make {picks.length} short{picks.length === 1 ? "" : "s"}
                  </Button>
                </CardContent>
              </Card>
            )}

            {!src.active && <FindAgain src={src} onDone={setSrc} />}
          </div>
        </div>
      )}

      {!single && !!src.transcript?.length && (
        <Transcript items={src.transcript} canPick={ready} onPreview={(r: Range) => setPreview({ ...r, speed: r.speed ?? speed ?? 1 })}
          onPick={(s, e) => { setOwn((o) => [...o, { start: fmtTime(s), end: fmtTime(e), title: "", checked: true }]); toast.success("Clip added under “Your own clips”"); }} />
      )}
    </div>
  );
}

function Notice({ tone, children }: { tone: "good" | "warn" | "bad"; children: React.ReactNode }) {
  const cls = { good: "border-emerald-200 bg-emerald-50 text-emerald-800 font-medium",
    warn: "border-amber-200 bg-amber-50 text-amber-900", bad: "border-red-200 bg-red-50 text-red-800" }[tone];
  return <div className={cn("flex gap-2 rounded-lg border p-3 text-sm", cls)}>
    {tone === "good" ? <Check className="mt-0.5 size-4 shrink-0" /> : <TriangleAlert className="mt-0.5 size-4 shrink-0" />}
    <span>{children}</span></div>;
}

export function DeleteVideoButton({ source, onDeleted, trigger }: { source: Source; onDeleted: () => void; trigger: React.ReactNode }) {
  const [busy, setBusy] = useState(false);
  async function go() {
    setBusy(true);
    try {
      await sourcesApi.remove(source.id);
      onDeleted();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete “{source.file_name}”?</AlertDialogTitle>
          <AlertDialogDescription>
            This removes the downloaded video, its transcript and the clip list from this app. The file in Google Drive is
            not touched, and shorts already sent to the editor ({source.jobs}) stay.
            {source.active && " The download or analysis that is running now stops."}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={go} disabled={busy} className="bg-destructive hover:bg-destructive/90 text-white">
            Delete video
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

const JOB_TONE: Partial<Record<JobStatus, string>> = {
  queued: "bg-slate-100 text-slate-700", running: "bg-blue-100 text-blue-800",
  waiting_limit: "bg-amber-100 text-amber-900", done: "bg-emerald-100 text-emerald-800",
  needs_human: "bg-amber-100 text-amber-900", failed: "bg-red-100 text-red-800",
  approved: "bg-emerald-100 text-emerald-800", rejected: "bg-slate-100 text-slate-700",
  stopped: "bg-slate-100 text-slate-700",
};

/** Step 5 at a glance: every short made from this video, its state, and a way into its editing page at once. */
export function ShortsPanel({ clips, cutting }: { clips: Clip[]; cutting: boolean }) {
  const made = clips.filter((c) => c.state === "to_cut" || c.state === "queued" || c.job_id || (c.state === "failed" && c.error));
  if (!made.length) return null;
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">Shorts from this video</p>
      <ul className="divide-y rounded-lg border">
        {made.map((c) => {
          const label = c.job_status ? STATUS_LABEL[c.job_status]
            : c.state === "to_cut" ? (cutting ? "Cutting…" : "Waiting to be cut")
            : c.state === "failed" ? "Cut failed" : "Starting…";
          const tone = c.job_status ? JOB_TONE[c.job_status] : c.state === "failed" ? JOB_TONE.failed : "bg-slate-100 text-slate-700";
          const busy = c.job_status === "running" || c.job_status === "queued" || (!c.job_status && c.state === "to_cut");
          return (
            <li key={c.id} className="flex flex-wrap items-center gap-3 px-3 py-2">
              <span className="text-muted-foreground w-28 shrink-0 font-mono text-xs">{fmtTime(c.start)} → {fmtTime(c.end)}</span>
              <span className="min-w-0 flex-1 truncate text-sm">{c.title || (c.origin === "manual" ? "Your clip" : "Untitled")}</span>
              <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium", tone)}>
                {busy && <Loader2 className="size-3 animate-spin" />}{label}
              </span>
              {c.job_id ? (
                <Button asChild size="sm" variant={c.job_status === "running" ? "default" : "outline"}>
                  <a href={`#/jobs/${encodeURIComponent(c.job_id)}`}>
                    {c.job_status === "running" || c.job_status === "queued" ? "Watch editing" : "Open"} <ArrowLeft className="size-4 rotate-180" />
                  </a>
                </Button>
              ) : c.state === "failed" && c.error ? (
                <span className="text-destructive w-full text-xs">{c.error}</span>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** A part of the long video to preview; `speed` plays it as fast as the short will be (ADR-0031). */
type Range = { start: number; end: number; speed?: number | null };

function ClipCard(props: { clip: Clip; edit?: Edit; target: number; onEdit: (e: Edit) => void;
  onPreview: (r: Range) => void }) {
  const { clip: c, edit } = props;
  const start = edit ? parseTime(edit.start) : c.start;
  const end = edit ? parseTime(edit.end) : c.end;
  return (
    <div className={cn("rounded-xl border p-4 transition", edit?.checked ? "border-primary bg-primary/[0.03] shadow-sm" : "bg-card")}>
      <div className="flex items-start gap-3">
        {edit ? <Checkbox className="mt-0.5" checked={edit.checked} onCheckedChange={(v) => props.onEdit({ ...edit, checked: v === true })} />
          : <Check className="mt-0.5 size-4 text-emerald-600" />}
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{c.title || (c.origin === "manual" ? "Your clip" : "Untitled")}</p>
            {c.score != null && <Badge variant={c.strong ? "default" : "secondary"}>{c.score}/10</Badge>}
            <Badge variant="outline">{c.origin === "ai" ? "AI" : "You"}</Badge>
            {!edit && <ModelBadge model={c.model} />}
          </div>
          {edit?.checked && (
            <div className="flex flex-wrap gap-2">
              <ModelPicker compact value={edit.model ?? null} inheritLabel="Model: same as below"
                onChange={(m) => props.onEdit({ ...edit, model: m })} />
              <SpeedPicker compact value={edit.speed ?? null} inheritLabel="Speed: same as below"
                onChange={(v) => props.onEdit({ ...edit, speed: v })} />
            </div>
          )}
          <TimeRow start={edit?.start} end={edit?.end} fixed={!edit ? [c.start, c.end] : undefined} target={props.target}
            onStart={(v) => edit && props.onEdit({ ...edit, start: v })} onEnd={(v) => edit && props.onEdit({ ...edit, end: v })}
            onPreview={start != null && end != null && end > start
              ? () => props.onPreview({ start, end, speed: edit?.speed }) : undefined}
            dur={start != null && end != null ? end - start : null} speed={edit?.speed} />
          {c.hook && <p className="text-sm italic">“{c.hook}”</p>}
          {c.why && <p className="text-muted-foreground text-sm">{c.why}</p>}
          {!!c.claims?.length && (
            <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900"><b>Check before posting:</b> {c.claims.join("; ")}</p>
          )}
          {c.warning && <p className="text-muted-foreground text-xs">{c.warning}</p>}
          {c.text && <details className="text-sm"><summary className="text-muted-foreground cursor-pointer text-xs">Show the words</summary>
            <p className="text-muted-foreground mt-1 leading-relaxed">{c.text}</p></details>}
          {c.job_id && (
            <a className="text-primary inline-flex items-center gap-1 text-sm font-medium hover:underline" href={`#/jobs/${encodeURIComponent(c.job_id)}`}>
              Short: {c.job_status ? STATUS_LABEL[c.job_status] : "open"} →</a>
          )}
          {c.state === "to_cut" && <p className="text-muted-foreground text-xs">Waiting to be cut…</p>}
          {c.state === "failed" && c.error && <p className="text-destructive text-xs">Cut failed: {c.error}. Tick it to try again.</p>}
        </div>
      </div>
    </div>
  );
}

function OwnClip(props: { edit: Edit; target: number; onEdit: (e: Edit) => void; onRemove: () => void;
  onPreview: (r: Range) => void }) {
  const { edit } = props;
  const start = parseTime(edit.start), end = parseTime(edit.end);
  return (
    <div className="border-primary bg-primary/[0.03] space-y-2 rounded-xl border p-4">
      <div className="flex items-start gap-2">
        <div className="flex-1">
          <TimeRow start={edit.start} end={edit.end} target={props.target}
            onStart={(v) => props.onEdit({ ...edit, start: v })} onEnd={(v) => props.onEdit({ ...edit, end: v })}
            onPreview={start != null && end != null && end > start
              ? () => props.onPreview({ start, end, speed: edit.speed }) : undefined}
            dur={start != null && end != null ? end - start : null} speed={edit.speed} />
        </div>
        <Button variant="ghost" size="icon" aria-label="Remove clip" onClick={props.onRemove}><X className="size-4" /></Button>
      </div>
      <Input value={edit.title} placeholder="Working title (optional)" onChange={(e) => props.onEdit({ ...edit, title: e.target.value })} />
      <div className="flex flex-wrap gap-2">
        <ModelPicker compact value={edit.model ?? null} inheritLabel="Model: same as below"
          onChange={(m) => props.onEdit({ ...edit, model: m })} />
        <SpeedPicker compact value={edit.speed ?? null} inheritLabel="Speed: same as below"
          onChange={(v) => props.onEdit({ ...edit, speed: v })} />
      </div>
    </div>
  );
}

function TimeRow(props: { start?: string; end?: string; fixed?: [number, number]; target: number; dur: number | null;
  onStart: (v: string) => void; onEnd: (v: string) => void; onPreview?: () => void; speed?: number | null }) {
  const [lo, hi] = RANGE[props.target] ?? [0, 999];
  const ok = props.dur != null && props.dur >= lo && props.dur <= hi;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm tabular-nums">
      {props.fixed ? <span>{fmtTime(props.fixed[0])} → {fmtTime(props.fixed[1])}</span> : (
        <>
          <TimeInput value={props.start ?? ""} onChange={props.onStart} placeholder="start 3:25" />
          <span className="text-muted-foreground">→</span>
          <TimeInput value={props.end ?? ""} onChange={props.onEnd} placeholder="end 4:20" />
        </>
      )}
      {props.dur != null && props.dur > 0 && (
        <span title={ok ? "" : `Target is ${lo}–${hi} s`}
          className={cn("rounded-md px-2 py-0.5 text-xs font-medium", ok ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800")}>
          {props.dur.toFixed(1)} s</span>
      )}
      {props.dur != null && props.dur > 0 && !!props.speed && props.speed !== 1 && (
        <span className="text-muted-foreground text-xs" title="Length of the short at this speed">
          → {(props.dur / props.speed).toFixed(1)} s at {props.speed}x</span>
      )}
      {props.onPreview && <Button variant="outline" size="xs" onClick={props.onPreview}><Play className="size-3" /> Preview</Button>}
    </div>
  );
}

function TimeInput(props: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  const bad = props.value.trim() !== "" && parseTime(props.value) == null;
  return <Input className={cn("h-8 w-24 tabular-nums", bad && "border-destructive bg-red-50")} value={props.value}
    placeholder={props.placeholder} onChange={(e) => props.onChange(e.target.value)} />;
}

function PreviewPlayer({ url, range }: { url: string; range: Range | null }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const v = ref.current;
    if (!v || !range) return;
    v.preservesPitch = true;                 // faster, same voice: like the worker's atempo (ADR-0031)
    v.playbackRate = range.speed || 1;
    v.currentTime = range.start;
    v.play().catch(() => undefined);
    const stop = () => { if (v.currentTime >= range.end) v.pause(); };
    v.addEventListener("timeupdate", stop);
    return () => v.removeEventListener("timeupdate", stop);
  }, [range]);
  return (
    <div className="space-y-2">
      <video ref={ref} className="aspect-video w-full rounded-lg bg-black" src={url} controls preload="metadata" />
      {range && <p className="text-muted-foreground text-xs">Playing {fmtTime(range.start)} → {fmtTime(range.end)}
        {range.speed && range.speed !== 1 ? ` at ${range.speed}x, as the short will be` : ""}</p>}
    </div>
  );
}

function FindAgain({ src, onDone }: { src: Source; onDone: (s: Source) => void }) {
  const [open, setOpen] = useState(false);
  const [finder, setFinder] = useState<string>(src.finder);
  const [target, setTarget] = useState(src.target_seconds);
  const [count, setCount] = useState(src.requested);
  if (!open) return <Button variant="outline" onClick={() => setOpen(true)}><RefreshCw className="size-4" /> Find again with other options</Button>;
  async function go() {
    try {
      onDone(await sourcesApi.refind(src.id, finder, target, count));
      setOpen(false);
      toast.success("Finding again on the saved transcript");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }
  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="text-base">Find again</CardTitle>
        <CardDescription>Uses the saved transcript (no new transcription). Clips already sent for editing are kept; other suggestions are replaced.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Choice value={finder} onChange={setFinder} items={[["ai", "AI finds clips"], ["manual", "I'll pick"]]} />
        <Choice value={String(target)} onChange={(v) => setTarget(Number(v))} items={[["30", "30 s"], ["45", "45 s"], ["60", "60 s"]]} />
        {finder === "ai" && <Choice value={String(count)} onChange={(v) => setCount(Number(v))} items={COUNTS.map((c) => [String(c.value), c.label])} />}
        <div className="flex gap-2 pt-1">
          <Button onClick={go}>Find again</Button>
          <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function Transcript(props: { items: { s: number; e: number; text: string }[]; canPick: boolean;
  onPick: (start: number, end: number) => void; onPreview: (r: { start: number; end: number }) => void }) {
  const [query, setQuery] = useState("");
  const [from, setFrom] = useState<number | null>(null);
  const q = query.trim().toLowerCase();
  const shown = props.items.map((u, i) => ({ ...u, i })).filter((u) => !q || u.text.toLowerCase().includes(q));
  return (
    <Card className="shadow-sm">
      <details>
        <summary className="flex cursor-pointer items-center gap-2 px-6 py-1 font-medium">
          <ScrollText className="size-4" /> Transcript ({props.items.length} sentences) — pick a clip by clicking sentences
        </summary>
        <CardContent className="space-y-3 pt-4">
          <p className="text-muted-foreground text-sm">
            {from == null ? "Click ▶ on the sentence where a clip should start, then ■ on the sentence where it ends."
              : `Start set at ${fmtTime(props.items[from].s)}. Now click ■ on the last sentence.`}
          </p>
          <div className="relative">
            <Search className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2" />
            <Input className="pl-9" placeholder="Search the transcript…" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <div className="max-h-[60vh] divide-y overflow-y-auto rounded-lg border">
            {shown.map((u) => (
              <div key={u.i} className={cn("grid grid-cols-[64px_1fr_auto] items-start gap-3 px-3 py-2 text-sm", from === u.i && "bg-primary/5")}>
                <button type="button" className="text-primary text-xs tabular-nums hover:underline"
                  onClick={() => props.onPreview({ start: u.s, end: u.e })}>{fmtTime(u.s)}</button>
                <span>{u.text}</span>
                {props.canPick && (
                  <span className="flex gap-1">
                    <Button variant="outline" size="icon-xs" title="Start here" aria-label="Start here" onClick={() => setFrom(u.i)}>
                      <Play className="size-3" /></Button>
                    <Button variant="outline" size="icon-xs" title="End here" aria-label="End here" disabled={from == null || u.i < from}
                      onClick={() => { props.onPick(props.items[from!].s, u.e); setFrom(null); }}><Square className="size-3" /></Button>
                  </span>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </details>
    </Card>
  );
}
