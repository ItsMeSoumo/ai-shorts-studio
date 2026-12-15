import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, Check, CheckCircle2, ChevronRight, Clock, Download, Loader2, Pause, Play, ShieldCheck, Square, TriangleAlert, X } from "lucide-react";
import { api, Job, ProgressItem } from "@/api";
import { LimitNotice } from "@/components/LimitNotice";
import { ModelBadge, ModelPicker } from "@/components/ModelPicker";
import { SpeedBadge } from "@/components/SpeedPicker";
import { StatusBadge } from "@/components/StatusBadge";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { later } from "@/lib/visibility";

export function JobView({ id }: { id: string }) {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<ProgressItem[]>([]);

  useEffect(() => {
    let alive = true;
    let cancel: (() => void) | undefined;
    const load = async () => {
      try {
        const j = await api.job(id);
        if (!alive) return;
        setJob(j);
        if (j.active) cancel = later(load, 5000);
      } catch (e) {
        if (alive) setError(e instanceof Error ? e.message : String(e));
      }
    };
    load();
    return () => {
      alive = false;
      cancel?.();
    };
  }, [id]);

  useEffect(() => {
    setProgress([]);
    const source = new EventSource(api.eventsUrl(id));
    source.onmessage = (e) => setProgress((p) => [...p, JSON.parse(e.data) as ProgressItem].slice(-300));
    source.addEventListener("status", () => {
      source.close();
      api.job(id).then(setJob).catch(() => undefined);
    });
    source.onerror = () => source.close();
    return () => source.close();
  }, [id]);

  if (error) return <p className="text-destructive">{error}</p>;
  if (!job) return <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Loading…</p>;

  // the full short for download; the light preview (ADR-0029) for the player when it exists
  const video = job.files?.filter((f) => f.startsWith("out/") && f.endsWith(".mp4") && f !== "out/preview.mp4").pop();
  const playable = job.files?.includes("out/preview.mp4") ? "out/preview.mp4" : video;
  const verify = job.texts?.["qa/VERIFY.md"];
  const reviewing = job.status === "done" || job.status === "needs_human";
  const editLog = job.texts?.["EDIT_LOG.md"];
  const postCopy = job.texts?.["out/post_copy_draft.md"];

  return (
    <div className="space-y-6">
      <a href="#/" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> All shorts
      </a>
      <Card className="shadow-sm">
        <CardHeader className="sm:flex sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 space-y-1">
            <CardTitle className="flex min-w-0 items-center gap-2 text-xl">
              <span className="truncate">{job.clip_name}</span>
              <ModelBadge model={job.model ?? job.summary?.model} className="shrink-0" />
              <SpeedBadge speed={job.speed} className="shrink-0" />
            </CardTitle>
            <CardDescription>
              Style <b>{job.style}</b>{job.style_version != null ? " (version set in the app)" : ""} · started {job.started_at ? new Date(job.started_at).toLocaleString() : "not yet"}
              {job.summary?.wall_seconds != null && ` · took ${Math.round(job.summary.wall_seconds / 60)} min`}
            </CardDescription>
            <RunCost summary={job.summary} />
            {job.parent_id && <p className="text-xs">Revision of <a className="underline" href={`#/jobs/${encodeURIComponent(job.parent_id)}`}>the earlier version</a></p>}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {job.active && <StopButton job={job} onStopped={setJob} />}
            <StatusBadge job={job.status} big />
          </div>
        </CardHeader>
        {job.status === "queued" && <CardContent><LimitNotice what="This video and other new jobs" /></CardContent>}
        {(job.status === "waiting_limit" || job.error || job.stop_requested) && (
          <CardContent className="space-y-2">
            {job.stop_requested && (
              <Banner tone="warn"><Loader2 className="mt-0.5 size-4 shrink-0 animate-spin" />
                Stopping… the editor stops within about 15 seconds. What it made so far is kept.</Banner>
            )}
            {job.status === "waiting_limit" && job.not_before && (
              <Banner tone="warn"><Clock className="mt-0.5 size-4 shrink-0" />
                Claude's usage limit was reached. The editor resumes after {new Date(job.not_before).toLocaleString()}.</Banner>
            )}
            {job.error && <Banner tone={job.status === "failed" ? "bad" : job.status === "stopped" ? "plain" : "warn"}><TriangleAlert className="mt-0.5 size-4 shrink-0" />{job.error}</Banner>}
          </CardContent>
        )}
      </Card>

      {/* A finished short: the video and its review side by side, progress below. While editing: video | progress. */}
      <div className={cn("grid items-start gap-6", !reviewing && "lg:grid-cols-[minmax(300px,400px)_1fr]")}>
        <Card className="shadow-sm">
          <CardHeader><CardTitle className="text-base">{reviewing ? "Review" : "Result"}</CardTitle></CardHeader>
          <CardContent className={cn(reviewing ? "grid items-start gap-6 md:grid-cols-[minmax(240px,340px)_1fr]" : "space-y-4")}>
            <div className="space-y-3">
              {video ? (
                <>
                  <video className="aspect-[9/16] max-h-[70vh] w-full rounded-lg bg-black" src={api.fileUrl(job.id, playable ?? video)}
                    controls playsInline preload="metadata" />
                  {playable !== video && <p className="text-muted-foreground text-xs">Playing a lighter 720p copy so it streams
                    smoothly. The download is the full-quality short.</p>}
                  <Button variant="outline" asChild className="w-full">
                    <a href={api.fileUrl(job.id, video)} download><Download className="size-4" /> Download the video</a>
                  </Button>
                </>
              ) : (
                <div className="text-muted-foreground flex aspect-[9/16] max-h-[50vh] items-center justify-center rounded-lg border border-dashed text-center text-sm">
                  {job.active ? "The video appears here when the editor finishes." : "No video was produced."}
                </div>
              )}
            </div>
            <div className="min-w-0 space-y-4">
              {reviewing ? <ReviewPanel job={job} onDone={setJob} /> : job.result && <ResultSummary job={job} />}
              {job.review_note && <Banner tone="warn">Review note: {job.review_note}</Banner>}
              {!job.active && !reviewing && (job.kind ?? "edit") === "edit" && <Revise job={job} />}
            </div>
          </CardContent>
        </Card>

        <Card className="shadow-sm">
          <CardHeader>
            <CardTitle className="text-base">Progress</CardTitle>
            <CardDescription>What the editor is doing, live.</CardDescription>
          </CardHeader>
          <CardContent><ProgressFeed items={progress} active={job.active} /></CardContent>
        </Card>
      </div>

      {(job.summary?.renderer === "hyperframes" || !!job.snapshots?.length) && <RenderChecks job={job} />}
      {postCopy && <Doc title="Post copy draft" text={postCopy} />}
      {verify && <Doc title="QA report (VERIFY.md)" text={verify} />}
      {editLog && <Doc title="Edit log" text={editLog} />}
    </div>
  );
}

/** One line: where the editor's time and tokens went (run_summary.timing). Empty for runs before the timer. */
function RunCost({ summary }: { summary: Job["summary"] }) {
  const t = summary?.timing;
  if (!t) return null;
  const min = (s: number) => `${Math.round(s / 60)} min`;
  const parts = [`tools ${min(t.tool_seconds)}`, `thinking ${min(t.model_seconds)}`, `${summary?.num_turns ?? t.steps} turns`];
  if (t.context_tokens) parts.push(`context peak ${Math.round(t.context_tokens.peak / 1000)}k tokens`);
  if (summary?.api_equivalent_cost_usd != null) parts.push(`≈ $${summary.api_equivalent_cost_usd.toFixed(2)} API-equivalent`);
  return <p className="text-muted-foreground text-xs">{parts.join(" · ")}</p>;
}

function Banner({ tone, children }: { tone: "warn" | "bad" | "plain"; children: React.ReactNode }) {
  return <div className={cn("flex gap-2 rounded-lg border p-3 text-sm",
    tone === "bad" ? "border-red-200 bg-red-50 text-red-800"
      : tone === "plain" ? "bg-muted text-muted-foreground" : "border-amber-200 bg-amber-50 text-amber-900")}>{children}</div>;
}

function ResultSummary({ job }: { job: Job }) {
  const r = job.result!;
  const pending = r.listen_words_pending ?? [];
  return (
    <div className="space-y-2 text-sm">
      <p><b>QA score:</b> {r.qa_score ?? "–"} / 10{r.duration_s != null && <> · <b>Length:</b> {r.duration_s.toFixed(1)} s</>}</p>
      {r.summary && <p className="text-muted-foreground">{r.summary}</p>}
      {!!r.qa_failed_checks?.length && <p className="text-destructive">Failed checks: {r.qa_failed_checks.join(", ")}</p>}
      {pending.length > 0 && (
        <Banner tone="warn">{pending.length} unclear word(s) need a person to listen before posting: {pending.map((w) => (typeof w === "string" ? w : JSON.stringify(w))).join(", ")}</Banner>
      )}
      {!!r.problems?.length && <ul className="text-muted-foreground list-disc space-y-1 pl-5 text-xs">{r.problems.map((p, i) => <li key={i}>{p}</li>)}</ul>}
    </div>
  );
}

function RenderChecks({ job }: { job: Job }) {
  const g = job.summary?.hyperframes_gate;
  const shots = job.snapshots ?? [];
  const codes = Object.entries(g?.warning_codes ?? {});
  return (
    <Card className="shadow-sm">
      <CardHeader><CardTitle className="flex items-center gap-2 text-base"><ShieldCheck className="size-4" /> Render checks</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        {!g ? (
          <p className="text-muted-foreground">{job.active ? "The checker results appear here when the editor finishes." : "The render did not go through the HyperFrames check gate."}</p>
        ) : g.unreadable ? <p className="text-destructive">The gate record could not be read.</p> : (
          <>
            <p><b>Checker:</b> {g.last_check_ok ? "passed" : "not passed"} · {g.errors ?? "–"} errors · {g.warnings ?? "–"} warnings · {g.checks ?? 0} check{g.checks === 1 ? "" : "s"} ({g.failed_checks ?? 0} failed) · HyperFrames {g.version ?? "?"}</p>
            <p className="flex items-center gap-1.5"><b>Render:</b> {g.rendered_via_gate
              ? <><CheckCircle2 className="size-4 text-emerald-600" /> through the gate{g.render_seconds != null && ` in ${(g.render_seconds / 60).toFixed(1)} min`}</>
              : <span className="text-destructive font-medium">not rendered through the gate</span>}</p>
            {g.locked && <Banner tone="warn">The checker kept finding errors, so the gate stopped the render. A person needs to look.</Banner>}
            {codes.length > 0 && <p className="text-muted-foreground text-xs">Warnings kept (see the edit log for why): {codes.map(([c, n]) => `${c} ×${n}`).join(", ")}</p>}
          </>
        )}
        {shots.length > 0 && (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3 pt-1">
            {shots.map((s) => (
              <a key={s} href={api.fileUrl(job.id, s)} target="_blank" rel="noreferrer">
                <img src={api.fileUrl(job.id, s)} alt={s.split("/").pop()} loading="lazy" className="w-full rounded-lg border" />
              </a>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/** One word the editor could not confirm (qa/listen_list.json): a short audio snippet a person checks by ear. */
type ListenItem = { words: string; other?: string | null; why?: string; snippet?: string; source_time_s?: number };
type Verdict = "right" | "wrong";

/** Notes a marketer can add to "Make a new version" with one click. */
const QUICK_NOTES = ["Move the speaker's face higher", "Bigger captions", "More B-roll", "Less split screen",
  "Slower text animations", "Different music"];

const mmss = (s?: number) => (s == null ? "" : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`);

function appendLine(note: string, line: string) {
  return note.includes(line) ? note : (note.trim() ? `${note.trim()}\n` : "") + line;
}

/** The unclear words: the detailed list (with audio snippets) when the job has one, else the plain words. */
function useListenList(job: Job): ListenItem[] {
  const pending = job.result?.listen_words_pending ?? [];
  const [items, setItems] = useState<ListenItem[]>(() =>
    pending.map((w) => ({ words: typeof w === "string" ? w : JSON.stringify(w) })));
  const hasList = pending.length > 0 && !!job.files?.includes("qa/listen_list.json");
  useEffect(() => {
    if (!hasList) return;
    let alive = true;
    fetch(api.fileUrl(job.id, "qa/listen_list.json"))
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((list: (ListenItem & { decision?: string })[]) => {
        const open = list.filter((i) => (i.decision ?? "").includes("pending"));
        if (alive && open.length) setItems(open);
      })
      .catch(() => undefined);   // keep the plain word list
    return () => { alive = false; };
  }, [job.id, hasList]);
  return items;
}

/** Review a finished short: listen to the unclear words, add a note, approve or make a new version (ADR-0018). */
function ReviewPanel({ job, onDone }: { job: Job; onDone: (j: Job) => void }) {
  const r = job.result ?? {};
  const items = useListenList(job);
  const [verdicts, setVerdicts] = useState<Record<number, Verdict>>({});
  const [fixes, setFixes] = useState<Record<number, string>>({});
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState<number | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  useEffect(() => {
    return () => { audio.current?.pause(); };
  }, []);

  const checked = items.filter((_, i) => verdicts[i]).length;
  const wrong = items.filter((_, i) => verdicts[i] === "wrong").length;
  const canApprove = checked === items.length && wrong === 0;

  function play(i: number) {
    const snippet = items[i].snippet;
    if (!snippet) return;
    audio.current?.pause();
    if (playing === i) { setPlaying(null); return; }
    const a = new Audio(api.fileUrl(job.id, snippet));
    a.onended = () => setPlaying(null);
    audio.current = a;
    a.play().then(() => setPlaying(i)).catch(() => toast.error("Could not play this snippet"));
  }

  function judge(i: number, v: Verdict) {
    setVerdicts((cur) => ({ ...cur, [i]: v }));
    if (v === "wrong" && fixes[i] === undefined) {
      setFixes((cur) => ({ ...cur, [i]: (items[i].other ?? "").replace(/[.,]$/, "").split(/[.,] /)[0] }));
    }
  }

  // one line per wrong word, written for the editor; the reviewer's own note follows
  const fixLines = items.flatMap((it, i) => {
    if (verdicts[i] !== "wrong") return [];
    const at = `At ${mmss(it.source_time_s) || "?"}`;
    const fix = (fixes[i] ?? "").trim();
    if (it.words === "(no word)") return [fix ? `${at} add the missing word "${fix}".` : `${at} a spoken word has no caption.`];
    return [fix ? `${at} change "${it.words}" to "${fix}".` : `${at} the caption "${it.words}" is wrong.`];
  });
  const fullNote = [...fixLines, note.trim()].filter(Boolean).join("\n");

  async function approve() {
    setBusy(true);
    try {
      onDone(await api.review(job.id, "approve", fullNote));
      toast.success("Approved. Download it and post it yourself.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const score = r.qa_score;
  const scoreTone = score == null ? "bg-muted text-muted-foreground" : score >= 8 ? "bg-emerald-50 text-emerald-700"
    : score >= 6 ? "bg-amber-50 text-amber-800" : "bg-red-50 text-red-700";
  const issues = [...(r.qa_failed_checks ?? []).map((c) => `Check not passed: ${c}`), ...(r.problems ?? [])];

  return (
    <div className="space-y-5 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className={cn("rounded-full px-2.5 py-1 font-semibold", scoreTone)} title="The editor's own QA score">
          {score ?? "–"} / 10</span>
        {r.duration_s != null && <span className="text-muted-foreground">{r.duration_s.toFixed(1)} s</span>}
        <span className="text-muted-foreground ml-auto text-xs">{items.length ? "Listen, then approve" : "Ready to approve"}</span>
      </div>

      {items.length > 0 && (
        <section className="space-y-2.5">
          <div className="space-y-1.5">
            <div className="flex items-baseline justify-between gap-2">
              <p className="font-medium">1. Check {items.length} unclear word{items.length > 1 ? "s" : ""}</p>
              <span className={cn("shrink-0 text-xs tabular-nums",
                checked === items.length ? "font-medium text-emerald-700" : "text-muted-foreground")}>
                {checked} of {items.length}</span>
            </div>
            <div className="bg-muted h-1 overflow-hidden rounded-full">
              <div className={cn("h-full rounded-full transition-all", wrong ? "bg-red-400" : "bg-emerald-500")}
                style={{ width: `${(checked / items.length) * 100}%` }} />
            </div>
            <p className="text-muted-foreground text-xs">Press play, then ✓ if the caption is right or ✗ if not.</p>
          </div>
          <ul className="space-y-1.5">
            {items.map((it, i) => {
              const v = verdicts[i];
              const noWord = it.words === "(no word)";
              return (
                <li key={i} title={it.why}
                  className={cn("rounded-xl border px-2 py-1.5 transition-colors",
                    v === "right" && "border-emerald-200 bg-emerald-50/60",
                    v === "wrong" && "border-red-200 bg-red-50/60", !v && "bg-background hover:bg-muted/40")}>
                  <div className="flex items-center gap-2.5">
                  <button type="button" disabled={!it.snippet} onClick={() => play(i)}
                    aria-label={it.snippet ? "Play this moment" : "No audio for this word"}
                    className={cn("flex size-8 shrink-0 items-center justify-center rounded-full transition-colors",
                      "disabled:opacity-40", playing === i ? "bg-primary text-primary-foreground"
                        : "bg-muted text-foreground hover:bg-primary hover:text-primary-foreground")}>
                    {playing === i ? <Pause className="size-3.5" /> : <Play className="ml-0.5 size-3.5" />}
                  </button>
                  <div className="min-w-0 flex-1 leading-tight">
                    <p className={cn("truncate", noWord ? "text-muted-foreground italic" : "font-medium")}>
                      {noWord ? "a word with no caption" : it.words.replace(/[.,]$/, "")}</p>
                    {it.other && <p className="text-muted-foreground truncate text-xs">or “{it.other.replace(/[.,]$/, "")}”?</p>}
                  </div>
                  {it.source_time_s != null &&
                    <span className="text-muted-foreground shrink-0 text-xs tabular-nums">{mmss(it.source_time_s)}</span>}
                  <div className="flex shrink-0 gap-1">
                    <button type="button" onClick={() => judge(i, "right")} aria-label="Caption is right" title="Caption is right"
                      className={cn("flex size-7 items-center justify-center rounded-full border transition-colors",
                        v === "right" ? "border-emerald-600 bg-emerald-600 text-white"
                          : "text-muted-foreground hover:border-emerald-600 hover:text-emerald-700")}>
                      <Check className="size-3.5" /></button>
                    <button type="button" onClick={() => judge(i, "wrong")} aria-label="Caption is wrong"
                      title="Caption is wrong: type the right word"
                      className={cn("flex size-7 items-center justify-center rounded-full border transition-colors",
                        v === "wrong" ? "border-red-600 bg-red-600 text-white"
                          : "text-muted-foreground hover:border-red-600 hover:text-red-700")}>
                      <X className="size-3.5" /></button>
                  </div>
                  </div>
                  {v === "wrong" && (
                    <label className="mt-1.5 flex items-center gap-2 pl-[2.6rem] text-xs">
                      <span className="text-muted-foreground shrink-0">{noWord ? "Missing word:" : "Should be:"}</span>
                      <input autoFocus value={fixes[i] ?? ""} maxLength={80}
                        onChange={(e) => setFixes((cur) => ({ ...cur, [i]: e.target.value }))}
                        placeholder={noWord ? "type the word you hear" : "type the right word"}
                        className="bg-background focus-visible:ring-ring h-7 min-w-0 flex-1 rounded-md border px-2 text-sm outline-none focus-visible:ring-1" />
                    </label>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <section className="space-y-2">
        <p className="font-medium">{items.length ? "2. " : ""}Anything to change?</p>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_NOTES.map((q) => (
            <button key={q} type="button" onClick={() => setNote((n) => appendLine(n, `${q}.`))}
              className={cn("rounded-full px-2.5 py-1 text-xs transition-colors",
                note.includes(q) ? "bg-primary text-primary-foreground" : "bg-muted text-foreground hover:bg-muted/70")}>
              {note.includes(q) ? "✓ " : "+ "}{q}</button>
          ))}
        </div>
        <Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000}
          placeholder="Or write your own, e.g. bigger captions at 0:12" />
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy || !canApprove} onClick={approve}
            title={canApprove ? undefined : wrong ? "Some words are wrong: make a new version" : "Check every word first"}>
            Approve</Button>
          <ReviseButton job={job} note={fullNote} busy={busy} setBusy={setBusy} />
        </div>
        {fixLines.length > 0 && (
          <div className="bg-muted/50 rounded-lg px-3 py-2 text-xs">
            <p className="text-muted-foreground mb-1">The new version gets these word fixes:</p>
            <ul className="space-y-0.5">{fixLines.map((l) => <li key={l}>{l}</li>)}</ul>
          </div>
        )}
        <p className="text-muted-foreground text-xs">
          {!canApprove && (wrong ? `${wrong} word${wrong > 1 ? "s are" : " is"} wrong: make a new version. `
            : "Approve unlocks when every word is checked. ")}
          Approving does not post anything. A new version takes about 30–50 min.</p>
      </section>

      {r.summary && <Fold title="What the AI did">{r.summary}</Fold>}
      {issues.length > 0 && (
        <Fold title={`Known issues (${issues.length})`}>
          <ul className="list-disc space-y-1 pl-5">{issues.map((p, i) => <li key={i}>{p}</li>)}</ul>
        </Fold>
      )}
    </div>
  );
}

function Fold({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <details className="group rounded-lg border">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3 py-2 font-medium">
        <ChevronRight className="size-4 transition-transform group-open:rotate-90" />{title}</summary>
      <div className="text-muted-foreground px-3 pb-3 text-xs leading-relaxed">{children}</div>
    </details>
  );
}

function Revise({ job }: { job: Job }) {
  const [note, setNote] = useState("");
  const [model, setModel] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="space-y-2 border-t pt-4">
      <p className="text-sm font-medium">Make it again with a note</p>
      <Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000}
        placeholder="What should be different this time?" />
      <ModelPicker value={model} onChange={setModel} inheritLabel="Same model as this version" />
      <ReviseButton job={job} note={note} model={model} busy={busy} setBusy={setBusy} />
    </div>
  );
}

function ReviseButton({ job, note, model = null, busy, setBusy }: { job: Job; note: string; model?: string | null;
  busy: boolean; setBusy: (b: boolean) => void }) {
  async function revise() {
    setBusy(true);
    try {
      const next = await api.revise(job.id, note, model);
      toast.success("New version queued with your note");
      window.location.hash = `#/jobs/${encodeURIComponent(next.id)}`;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return <Button variant="outline" disabled={busy || !note.trim()} onClick={revise}>Make a new version with this note</Button>;
}

const FEED_TONE: Record<ProgressItem["kind"], string> = {
  say: "", tool: "text-muted-foreground font-mono text-xs", limit: "text-amber-700", guard: "text-destructive",
  error: "text-destructive", start: "font-medium", end: "font-medium",
};

function ProgressFeed({ items, active }: { items: ProgressItem[]; active: boolean }) {
  const end = useRef<HTMLDivElement>(null);
  // Braces matter: React treats a returned value as the cleanup, and Chrome 152+ returns a Promise here.
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [items.length]);
  if (items.length === 0) return <p className="text-muted-foreground text-sm">{active ? "Waiting for the editor to start…" : "No progress recorded."}</p>;
  return (
    <div className="max-h-[70vh] divide-y divide-dashed overflow-y-auto text-sm">
      {items.map((it, i) => (
        <div key={i} className={cn("grid grid-cols-[64px_1fr] gap-2 py-1.5", FEED_TONE[it.kind])}>
          <span className="text-muted-foreground text-xs tabular-nums">{it.ts?.slice(11, 19)}</span>
          <span className="break-words">{it.text}</span>
        </div>
      ))}
      <div ref={end} />
    </div>
  );
}

function Doc({ title, text }: { title: string; text: string }) {
  return (
    <Card className="shadow-sm">
      <details>
        <summary className="cursor-pointer px-6 py-1 font-medium">{title}</summary>
        <CardContent className="pt-3"><pre className="max-h-[60vh] overflow-auto text-xs leading-relaxed whitespace-pre-wrap">{text}</pre></CardContent>
      </details>
    </Card>
  );
}

/** Stop a queued or running edit (ADR-0021). Asks first: a stopped edit cannot be resumed, only made again. */
function StopButton({ job, onStopped }: { job: Job; onStopped: (j: Job) => void }) {
  const [busy, setBusy] = useState(false);
  if (job.stop_requested) return <Button variant="outline" size="sm" disabled><Loader2 className="size-4 animate-spin" /> Stopping…</Button>;
  async function stop() {
    setBusy(true);
    try {
      onStopped(await api.stop(job.id));
      toast.success(job.status === "running" ? "Stopping the editor" : "Stopped");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="outline" size="sm" disabled={busy}><Square className="size-4" /> Stop</Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Stop this edit?</AlertDialogTitle>
          <AlertDialogDescription>
            The editor stops within about 15 seconds. What it made so far stays in the job, but the edit cannot carry on;
            to try again, use "Make a new version" with a note.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Keep editing</AlertDialogCancel>
          <AlertDialogAction onClick={stop}>Stop the edit</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
