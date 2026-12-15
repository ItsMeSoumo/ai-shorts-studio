import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, BookOpen, FileText, GraduationCap, ImageOff, Images, Loader2, Pencil, Plus, RotateCcw, Trash2, TriangleAlert } from "lucide-react";
import { DriveFile, driveApi, DriveStatus, fmtTime, Reference, referencesApi } from "@/api";
import { DriveLinkField } from "@/components/DriveLinkField";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { later } from "@/lib/visibility";

const STATUS: Record<Reference["status"], string> = {
  queued: "Waiting to download", downloading: "Downloading", ready: "Ready", failed: "Failed",
};

/** References marketing collects to train styles from (ADR-0018 §3). */
export function ReferencesPage({ id }: { id?: string }) {
  return id ? <ReferenceDetail id={id} /> : <ReferenceList />;
}

function usePoll<T extends { status: string }>(load: () => Promise<T[] | T>, deps: unknown[]) {
  const [data, setData] = useState<T[] | T | null>(null);
  useEffect(() => {
    let alive = true;
    let cancel: (() => void) | undefined;
    const run = async () => {
      try {
        const d = await load();
        if (!alive) return;
        setData(d);
        const items = Array.isArray(d) ? d : [d];
        if (items.some((x) => x.status === "queued" || x.status === "downloading")) cancel = later(run, 3000);
      } catch {
        if (alive) setData(Array.isArray(data) ? [] : null);
      }
    };
    run();
    return () => {
      alive = false;
      cancel?.();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return [data, setData] as const;
}

function ReferenceList() {
  const [refresh, setRefresh] = useState(0);
  const [refs] = usePoll<Reference>(() => referencesApi.list(), [refresh]);
  const list = (refs as Reference[] | null);
  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight"><BookOpen className="size-6" /> References</h1>
        <p className="text-muted-foreground mt-1 text-sm">Videos whose look you like. Add one from YouTube or Google Drive, then train a style from it.
          References stay private and are studied for ideas only. Their footage, wording and audio are never reused.</p>
      </div>
      <AddReference onAdded={() => setRefresh((r) => r + 1)} />
      {!list ? <Loading /> : list.length === 0 ? (
        <p className="text-muted-foreground text-sm">No references yet.</p>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {list.map((r) => (
            <a key={r.id} href={`#/references/${encodeURIComponent(r.id)}`} className="group">
              <Card className="h-full overflow-hidden pt-0 shadow-sm transition group-hover:shadow-md">
                <div className="bg-muted relative aspect-[16/9] overflow-hidden">
                  {r.cover ? <img src={referencesApi.fileUrl(r.id, r.cover)} alt="" loading="lazy" className="size-full object-cover" />
                    : <div className="text-muted-foreground flex size-full items-center justify-center gap-2 text-xs">
                      {r.status === "failed" ? <TriangleAlert className="size-5" /> : r.status === "ready" ? <ImageOff className="size-5" /> : <Loader2 className="size-5 animate-spin" />}
                      {STATUS[r.status]}</div>}
                  <Badge variant={r.status === "failed" ? "destructive" : "secondary"} className="absolute top-3 right-3">{STATUS[r.status]}</Badge>
                </div>
                <CardHeader>
                  <CardTitle className="text-base">{r.title}</CardTitle>
                  <CardDescription className="line-clamp-2">{r.notes || "No notes"}</CardDescription>
                </CardHeader>
                <CardContent className="text-muted-foreground text-xs">
                  {r.duration_s != null ? fmtTime(r.duration_s) : ""}
                  {r.used_by.length > 0 && ` · used by: ${r.used_by.join(", ")}`}
                </CardContent>
              </Card>
            </a>
          ))}
        </div>
      )}
      <ReferenceTrash refreshKey={refresh} onRestored={() => setRefresh((r) => r + 1)} />
    </div>
  );
}

const TRASH_DAYS = 30;

/** Deleted references wait here for 30 days (ADR-0023), then the server removes them for good. */
function ReferenceTrash({ refreshKey, onRestored }: { refreshKey: number; onRestored: () => void }) {
  const [items, setItems] = useState<Reference[] | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    referencesApi.trash().then(setItems).catch(() => setItems([]));
  }, [refreshKey]);
  if (!items?.length) return null;
  async function restore(r: Reference) {
    setBusy(true);
    try {
      await referencesApi.restore(r.id);
      toast.success(`"${r.title}" is back in the library`);
      setItems((xs) => (xs ?? []).filter((x) => x.id !== r.id));
      onRestored();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const daysLeft = (at?: string | null) =>
    at ? Math.max(0, TRASH_DAYS - Math.floor((Date.now() - new Date(at).getTime()) / 86_400_000)) : TRASH_DAYS;
  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><Trash2 className="size-4" /> Trash ({items.length})</CardTitle>
        <CardDescription>Deleted references stay here for {TRASH_DAYS} days, then they are removed for good.</CardDescription>
      </CardHeader>
      <CardContent className="divide-y text-sm">
        {items.map((r) => (
          <div key={r.id} className="flex flex-wrap items-center gap-2 py-2">
            <span className="font-medium">{r.title}</span>
            <span className="text-muted-foreground text-xs">removed for good in {daysLeft(r.deleted_at)} day{daysLeft(r.deleted_at) === 1 ? "" : "s"}</span>
            <Button size="sm" variant="outline" className="ml-auto" disabled={busy} onClick={() => restore(r)}>
              <RotateCcw className="size-3.5" /> Restore</Button>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function AddReference({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<DriveStatus | null>(null);
  const [file, setFile] = useState<DriveFile | null>(null);
  const [link, setLink] = useState("");
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [url, setUrl] = useState("");
  const [source, setSource] = useState<"youtube" | "drive">("youtube");
  const [ytLink, setYtLink] = useState("");
  const [busy, setBusy] = useState(false);
  const ytOk = /^https?:\/\/(www\.|m\.)?(youtube\.com\/(shorts\/|watch\?|live\/)|youtu\.be\/)\S+$/i.test(ytLink.trim());
  useEffect(() => {
    if (open) driveApi.status().then(setStatus).catch(() => setStatus({ configured: false }));
  }, [open]);
  if (!open) return <Button onClick={() => setOpen(true)}><Plus className="size-4" /> Add a reference</Button>;
  async function add() {
    setBusy(true);
    try {
      await referencesApi.create(source === "youtube" ? { link: ytLink.trim(), title, notes, url: "" } : { link, title, notes, url });
      toast.success("Reference added. It downloads in the background.");
      setYtLink("");
      setOpen(false);
      setTitle("");
      setNotes("");
      setUrl("");
      onAdded();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="shadow-sm">
      <CardHeader><CardTitle className="text-base">Add a reference</CardTitle>
        <CardDescription>Paste a YouTube link, or a Google Drive link to a video file shared with the studio (Viewer).</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="bg-muted inline-flex rounded-lg p-1 text-sm">
          {([["youtube", "YouTube link"], ["drive", "Google Drive"]] as const).map(([k, label]) => (
            <button key={k} type="button" onClick={() => setSource(k)}
              className={source === k ? "bg-background rounded-md px-3 py-1.5 font-medium shadow-sm" : "text-muted-foreground rounded-md px-3 py-1.5"}>{label}</button>
          ))}
        </div>
        {source === "youtube" ? (
          <div className="space-y-1.5"><Label>YouTube link</Label>
            <Input value={ytLink} onChange={(e) => setYtLink(e.target.value)} placeholder="https://youtube.com/shorts/..." />
            {ytLink && !ytOk && <p className="text-xs text-amber-700">Paste the link of one YouTube video or Short.</p>}
            <p className="text-muted-foreground text-xs">The video is downloaded as a private study copy. It is never published or reused in our videos.</p>
          </div>
        ) : <DriveLinkField status={status} file={file} onFile={(f, l) => { setFile(f); setLink(l); }} />}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5"><Label>Name</Label>
            <Input value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} placeholder={source === "youtube" ? "Empty = the YouTube title" : "e.g. Fast B-roll explainer"} /></div>
        </div>
        <div className="space-y-1.5"><Label>What do you like about it?</Label>
          <Textarea rows={3} value={notes} maxLength={2000} onChange={(e) => setNotes(e.target.value)}
            placeholder="e.g. a new visual every 2-3 s, speaker small in a corner, bold yellow keywords, soft music" /></div>
        {source === "drive" && <div className="space-y-1.5"><Label>Where it is from (optional)</Label>
          <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="e.g. the original link" /></div>}
        <div className="flex gap-2">
          <Button disabled={busy || (source === "youtube" ? !ytOk : !file)} onClick={add}>{busy ? <Loader2 className="size-4 animate-spin" /> : null} Add reference</Button>
          <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function ReferenceDetail({ id }: { id: string }) {
  const [ref, setRef] = usePoll<Reference>(() => referencesApi.get(id), [id]);
  const r = ref as Reference | null;
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  if (!r) return <Loading />;
  function startEdit() {
    setTitle(r!.title);
    setNotes(r!.notes);
    setEditing(true);
  }
  async function save() {
    setBusy(true);
    try {
      setRef(await referencesApi.edit(r!.id, { title, notes }));
      setEditing(false);
      toast.success("Saved. The next study uses these notes.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const breakdown = r.texts?.["BREAKDOWN.md"];
  const motion = r.texts?.["MOTION.md"];
  async function remove() {
    if (!window.confirm(`Move "${r!.title}" to the trash? You can restore it from the References page for 30 days.`)) return;
    setBusy(true);
    try {
      await referencesApi.remove(r!.id);
      toast.success("Moved to the trash. Restore it from the References page within 30 days.");
      window.location.hash = "#/references";
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-6">
      <a href="#/references" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> All references
      </a>
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight">{r.title}</h1>
          <p className="text-muted-foreground mt-1 text-sm">{STATUS[r.status]}</p>
        </div>
        {r.status === "ready" && <Button asChild><a href={`#/train?ref=${encodeURIComponent(r.id)}`}><GraduationCap className="size-4" /> Train a style from this</a></Button>}
        <Button variant="outline" disabled={busy || r.used_by.length > 0} onClick={remove}
          title={r.used_by.length ? "Remove it from the styles that use it first" : undefined}><Trash2 className="size-4" /> Delete</Button>
      </div>
      {r.error && <p className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{r.error}</p>}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(300px,420px)_1fr]">
        <Card className="shadow-sm">
          <CardContent className="space-y-3 pt-6 text-sm">
            {r.video ? <video className="max-h-[60vh] w-full rounded-lg bg-black" src={referencesApi.fileUrl(r.id, r.video)} controls preload="metadata" />
              : <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> The video appears here when the download finishes.</p>}
            {editing ? (
              <div className="space-y-3">
                <div className="space-y-1.5"><Label>Name</Label>
                  <Input value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} /></div>
                <div className="space-y-1.5"><Label>What we like (the analyst follows this)</Label>
                  <Textarea rows={6} value={notes} maxLength={2000} onChange={(e) => setNotes(e.target.value)} /></div>
                <div className="flex gap-2">
                  <Button size="sm" disabled={busy} onClick={save}>Save</Button>
                  <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>Cancel</Button>
                </div>
              </div>
            ) : (
              <div className="space-y-1">
                <p><b>What we like:</b></p>
                <p className="text-muted-foreground whitespace-pre-wrap">{r.notes || "–"}</p>
                <Button size="sm" variant="outline" onClick={startEdit}><Pencil className="size-4" /> Edit name and notes</Button>
              </div>
            )}
            {r.url && <p className="truncate"><b>From:</b> <a className="text-primary hover:underline" href={r.url} target="_blank" rel="noreferrer">{r.url}</a></p>}
            {r.used_by.length > 0 && <p><b>Used by:</b> {r.used_by.map((s) => <a key={s} className="text-primary mr-2 hover:underline" href={`#/styles/${encodeURIComponent(s)}`}>{s}</a>)}
              <span className="text-muted-foreground block text-xs">To delete it, first remove it from these styles (References card on the style page).</span></p>}
          </CardContent>
        </Card>
        <div className="space-y-6">
          {!!r.images?.length && (
            <Card className="shadow-sm">
              <CardHeader><CardTitle className="flex items-center gap-2 text-base"><Images className="size-4" /> Contact sheets</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-2 gap-3">
                {r.images.map((img) => <a key={img} href={referencesApi.fileUrl(r.id, img)} target="_blank" rel="noreferrer">
                  <img src={referencesApi.fileUrl(r.id, img)} alt={img} loading="lazy" className="w-full rounded-lg border" /></a>)}
              </CardContent>
            </Card>
          )}
          {motion && (
            <Card className="shadow-sm">
              <CardHeader><CardTitle className="flex items-center gap-2 text-base"><FileText className="size-4" /> Scene-by-scene study</CardTitle>
                <CardDescription>Scenes, measured motion and how to rebuild it, read frame by frame. The editor reads this when a style uses this reference.</CardDescription></CardHeader>
              <CardContent><pre className="max-h-[70vh] overflow-auto font-sans text-sm leading-relaxed whitespace-pre-wrap">{motion}</pre></CardContent>
            </Card>
          )}
          {(breakdown || !motion) && (
            <Card className="shadow-sm">
              <CardHeader><CardTitle className="flex items-center gap-2 text-base"><FileText className="size-4" /> Breakdown</CardTitle>
                <CardDescription>Measured by the analyst when you train a style from this reference.</CardDescription></CardHeader>
              <CardContent>{breakdown ? <pre className="max-h-[70vh] overflow-auto font-sans text-sm leading-relaxed whitespace-pre-wrap">{breakdown}</pre>
                : <p className="text-muted-foreground text-sm">Not studied yet.</p>}</CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

function Loading() {
  return <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Loading…</p>;
}
