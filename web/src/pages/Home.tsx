import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ChevronRight, Film, Inbox, PlaySquare, Trash2 } from "lucide-react";
import { api, fmtSize, fmtTime, Job, sourcesApi } from "@/api";
import { ModelBadge } from "@/components/ModelPicker";
import { StatusBadge } from "@/components/StatusBadge";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DeleteVideoButton } from "@/pages/SourceView";
import { NewVideo } from "@/pages/NewVideo";
import { every } from "@/lib/visibility";

export function Home() {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(360px,460px)_minmax(0,1fr)]">
      <NewVideo onCreated={(s) => (window.location.hash = `#/sources/${encodeURIComponent(s.id)}`)} />
      <div className="min-w-0 space-y-6">
        <VideoList />
        <ShortList />
      </div>
    </div>
  );
}

function usePoll<T>(load: () => Promise<T>, ms = 5000): [T | null, () => void] {
  const [data, setData] = useState<T | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    const run = () => load().then((d) => alive && setData(d)).catch(() => undefined);
    run();
    const stop = every(run, ms);
    return () => {
      alive = false;
      stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick]);
  return [data, () => setTick((n) => n + 1)];
}

function VideoList() {
  const [items, reload] = usePoll(sourcesApi.list);
  const long = items?.filter((s) => s.finder !== "single") ?? [];
  if (items && long.length === 0) return null;
  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><Film className="size-4" /> Long videos</CardTitle>
        <CardDescription>Open one to pick clips. Delete removes the downloaded video and its files.</CardDescription>
      </CardHeader>
      <CardContent className="divide-y p-0">
        {long.map((s) => (
          <div key={s.id} className="hover:bg-muted/50 flex items-center gap-3 px-6 py-3">
            <a href={`#/sources/${encodeURIComponent(s.id)}`} className="flex min-w-0 flex-1 items-center gap-3">
              <StatusBadge source={s.status} className="w-32 justify-center" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{s.file_name}</p>
                <p className="text-muted-foreground text-xs">
                  {[s.duration_s != null ? fmtTime(s.duration_s) : "", fmtSize(s.size), `${s.clip_count} clips`,
                    `${s.jobs} shorts`].filter(Boolean).join(" · ")}
                </p>
              </div>
              <ChevronRight className="text-muted-foreground size-4" />
            </a>
            <DeleteVideoButton source={s} onDeleted={() => { toast.success("Video deleted"); reload(); }}
              trigger={<Button variant="ghost" size="icon" aria-label="Delete video"><Trash2 className="size-4" /></Button>} />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

const ACTIVE_JOB = new Set(["queued", "running", "waiting_limit"]);

function DeleteShortButton({ job, onDeleted }: { job: Job; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const active = ACTIVE_JOB.has(job.status);
  async function go() {
    setBusy(true);
    try {
      await api.removeJob(job.id);
      onDeleted();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="ghost" size="icon" aria-label="Delete short" disabled={active}
          title={active ? "Stop it first, then delete" : "Delete short"}>
          <Trash2 className="size-4" />
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete “{job.clip_name}”?</AlertDialogTitle>
          <AlertDialogDescription>
            This removes the short and all its files from this app. It cannot be undone. The long video and other
            shorts stay.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={go} disabled={busy} className="bg-destructive hover:bg-destructive/90 text-white">
            Delete short
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

function ShortList() {
  const [jobs, reload] = usePoll<Job[]>(api.jobs);
  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><PlaySquare className="size-4" /> Shorts</CardTitle>
        <CardDescription>Each short is edited by the AI, then waits for your review.</CardDescription>
      </CardHeader>
      <CardContent className="divide-y p-0">
        {jobs === null && <p className="text-muted-foreground px-6 py-4 text-sm">Loading…</p>}
        {jobs?.length === 0 && (
          <div className="text-muted-foreground flex flex-col items-center gap-2 px-6 py-10 text-sm">
            <Inbox className="size-8 opacity-50" /> No shorts yet. Paste a Drive link to start.
          </div>
        )}
        {jobs?.map((j) => (
          <div key={j.id} className="hover:bg-muted/50 flex items-center gap-3 px-6 py-3">
          <a href={`#/jobs/${encodeURIComponent(j.id)}`} className="flex min-w-0 flex-1 items-center gap-3">
            <StatusBadge job={j.status} className="w-36 justify-center" />
            <div className="min-w-0 flex-1">
              <p className="flex min-w-0 items-center gap-2 text-sm font-medium">
                <span className="truncate">{j.clip_name}</span>
                <ModelBadge model={j.model ?? j.summary?.model} className="shrink-0" />
              </p>
              <p className="text-muted-foreground text-xs">
                {j.style} · {j.created_at ? new Date(j.created_at).toLocaleString() : ""}
              </p>
            </div>
            {j.qa_score != null && <span className="text-sm font-semibold text-emerald-700">QA {j.qa_score}</span>}
            <ChevronRight className="text-muted-foreground size-4" />
          </a>
          <DeleteShortButton job={j} onDeleted={() => { toast.success("Short deleted"); reload(); }} />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
