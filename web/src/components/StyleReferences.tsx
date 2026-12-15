import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ArrowDown, ArrowUp, BookOpen, FileText, ImageOff, Loader2, Lock, Plus, Sparkles, Undo2, X } from "lucide-react";
import { api, RebuildStatus, Reference, referencesApi, StyleRefEntry, stylesApi } from "@/api";
import { LimitNotice } from "@/components/LimitNotice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { every } from "@/lib/visibility";

const MAX_NOTE = 500;
const MAX_REFS = 30;

type Row = { id: string; take: string; avoid: string; removed: boolean };

const toRows = (refs: StyleRefEntry[]): Row[] => refs.map((r) => ({ id: r.id, take: r.take, avoid: r.avoid, removed: false }));
const payload = (rows: Row[]) => rows.filter((r) => !r.removed).map(({ id, take, avoid }) => ({ id, take: take.trim(), avoid: avoid.trim() }));

/** Which references a style uses and what to take from each (ADR-0023). Saving is live at once (ADR-0026). */
export function StyleReferences({ styleId, refs, onSaved }: { styleId: string; refs: StyleRefEntry[]; onSaved: () => void }) {
  const [rows, setRows] = useState<Row[]>(() => toRows(refs));
  const [library, setLibrary] = useState<Reference[] | null>(null);
  const [adding, setAdding] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const key = refs.map((r) => `${r.id}|${r.take}|${r.avoid}`).join(",");
  useEffect(() => {
    setRows(toRows(refs));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => {
    referencesApi.list().then(setLibrary).catch(() => setLibrary([]));
  }, []);

  const info = (id: string) => refs.find((r) => r.id === id);
  const lib = (id: string) => library?.find((r) => r.id === id);
  const changed = JSON.stringify(payload(rows)) !== JSON.stringify(payload(toRows(refs)));
  const kept = rows.filter((r) => !r.removed).length;
  const addable = (library ?? []).filter((r) => r.status === "ready" && !rows.some((x) => x.id === r.id));

  const set = (i: number, patch: Partial<Row>) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  function move(i: number, by: number) {
    setRows((rs) => {
      const j = i + by;
      if (j < 0 || j >= rs.length) return rs;
      const out = [...rs];
      [out[i], out[j]] = [out[j], out[i]];
      return out;
    });
  }
  function add() {
    if (!adding) return;
    setRows((rs) => [...rs, { id: adding, take: "", avoid: "", removed: false }]);
    setAdding("");
  }
  async function save(andRebuild = false) {
    setBusy(true);
    try {
      await stylesApi.setReferences(styleId, payload(rows), note);
      toast.success("References saved.");
      setNote("");
      if (andRebuild) await startRebuild(styleId);       // the panel below shows progress
      onSaved();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><BookOpen className="size-4" /> References ({kept})</CardTitle>
        <CardDescription>The videos this style learns from, and what to take from each. Used for ideas only; their footage,
          wording and audio are never reused.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!rows.length && <p className="text-muted-foreground text-sm">No references. The editor designs the look from the clip and the summary below.</p>}
        {rows.map((r, i) => {
          const meta = info(r.id);
          const l = lib(r.id);
          const title = meta?.title ?? l?.title ?? r.id;
          const cover = l?.cover ? referencesApi.fileUrl(r.id, l.cover) : meta?.images?.[0] ? stylesApi.fileUrl(styleId, meta.images[0]) : null;
          const isNew = !meta;
          return (
            <div key={r.id} className={`grid gap-3 rounded-lg border p-3 sm:grid-cols-[140px_1fr] ${r.removed ? "opacity-50" : ""}`}>
              <a href={`#/references/${encodeURIComponent(r.id)}`} className="bg-muted block aspect-video overflow-hidden rounded-md">
                {cover ? <img src={cover} alt="" loading="lazy" className="size-full object-cover" />
                  : <div className="text-muted-foreground flex size-full items-center justify-center"><ImageOff className="size-5" /></div>}
              </a>
              <div className="min-w-0 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <a href={`#/references/${encodeURIComponent(r.id)}`} className="truncate text-sm font-medium hover:underline">{i + 1}. {title}</a>
                  {isNew && !r.removed && <Badge variant="outline">New</Badge>}
                  {r.removed && <Badge variant="outline">Will be removed</Badge>}
                  {meta && meta.available === false && <Badge variant="outline">Media not on this server</Badge>}
                  <div className="ml-auto flex gap-1">
                    <Button size="icon" variant="ghost" aria-label="Move up" disabled={busy || i === 0} onClick={() => move(i, -1)}><ArrowUp className="size-4" /></Button>
                    <Button size="icon" variant="ghost" aria-label="Move down" disabled={busy || i === rows.length - 1} onClick={() => move(i, 1)}><ArrowDown className="size-4" /></Button>
                    {r.removed
                      ? <Button size="sm" variant="outline" disabled={busy} onClick={() => set(i, { removed: false })}><Undo2 className="size-3.5" /> Keep</Button>
                      : <Button size="sm" variant="outline" className="text-destructive" disabled={busy}
                        onClick={() => isNew ? setRows((rs) => rs.filter((_, j) => j !== i)) : set(i, { removed: true })}><X className="size-3.5" /> Remove</Button>}
                  </div>
                </div>
                {!r.removed && (
                  <div className="grid gap-2 md:grid-cols-2">
                    <div className="space-y-1">
                      <Label className="text-xs">Take from it</Label>
                      <Textarea rows={2} value={r.take} maxLength={MAX_NOTE} placeholder={'e.g. caption colours and size, or "the whole video"'}
                        onChange={(e) => set(i, { take: e.target.value })} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Leave out</Label>
                      <Textarea rows={2} value={r.avoid} maxLength={MAX_NOTE} placeholder="e.g. the fast zooms"
                        onChange={(e) => set(i, { avoid: e.target.value })} />
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-[240px] flex-1 space-y-1">
            <Label className="text-xs">Add a reference from the library</Label>
            <select value={adding} onChange={(e) => setAdding(e.target.value)} disabled={busy || kept >= MAX_REFS || library === null}
              className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm">
              <option value="">{library === null ? "Loading…" : addable.length ? "Choose a reference…" : "No other ready references in the library"}</option>
              {addable.map((r) => <option key={r.id} value={r.id}>{r.title || r.id}</option>)}
            </select>
          </div>
          <Button variant="outline" disabled={!adding || busy} onClick={add}><Plus className="size-4" /> Add</Button>
          <a href="#/references" className="text-muted-foreground text-xs hover:underline">Add a new video to the library</a>
        </div>

        {changed && (
          <div className="grid gap-2 border-t pt-4 sm:grid-cols-[1fr_auto_auto_auto]">
            <Input value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} placeholder="Why (optional), e.g. drop the fast-zoom reference" />
            <Button disabled={busy} onClick={() => save(true)} title="Saves, then Claude rewrites the summary to match (a few minutes)">
              {busy && <Loader2 className="size-4 animate-spin" />}<Sparkles className="size-4" /> Save and rebuild summary</Button>
            <Button variant="outline" disabled={busy} onClick={() => save()}>Save</Button>
            <Button variant="ghost" disabled={busy} onClick={() => { setRows(toRows(refs)); setNote(""); }}>Undo changes</Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/** The summary: the rules the style learned from its references. Saving is live for the next video (ADR-0026). */
export function StyleSummary({ styleId, text, editable, onSaved }:
  { styleId: string; text: string; editable: boolean; onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState(text);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setValue(text);
  }, [text]);
  async function save() {
    setBusy(true);
    try {
      await stylesApi.setSummary(styleId, value, note);
      toast.success("Saved. New videos use it from now on.");
      setOpen(false);
      setNote("");
      onSaved();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><FileText className="size-4" /> Summary: the rules of this style</CardTitle>
        <CardDescription>What the editor follows for every video in this style. Edit it in plain words; headings start
          with <code>## </code>. Videos already being made keep the rules they started with.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {editable && <RebuildSummary styleId={styleId} onSaved={onSaved} />}
        {!open ? (
          <>
            <pre className="bg-muted/40 max-h-[50vh] overflow-auto rounded-md p-3 font-sans text-sm leading-relaxed whitespace-pre-wrap">{text || "No summary yet."}</pre>
            {editable && <Button variant="outline" onClick={() => setOpen(true)}>Edit the summary</Button>}
          </>
        ) : (
          <>
            <Textarea rows={20} value={value} maxLength={40000} spellCheck onChange={(e) => setValue(e.target.value)}
              className="text-sm leading-relaxed" />
            <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto]">
              <Input value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} placeholder="What changed (optional)" />
              <Button disabled={busy || !value.trim() || value.trim() === text.trim()} onClick={save}>
                {busy && <Loader2 className="size-4 animate-spin" />} Save</Button>
              <Button variant="ghost" disabled={busy} onClick={() => { setOpen(false); setValue(text); setNote(""); }}>Cancel</Button>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}

const REBUILD_EVENT = "style-rebuild-started";
const POLL_MS = 5000;

/** Start a rebuild and tell the Rebuild panel to refresh. Returns false (after a toast) when it was refused. */
async function startRebuild(styleId: string): Promise<boolean> {
  try {
    await stylesApi.rebuild(styleId);
    toast.success("Rebuilding the summary. This takes a few minutes; the new summary is used as soon as it is done.");
    window.dispatchEvent(new CustomEvent(REBUILD_EVENT, { detail: styleId }));
    return true;
  } catch (e) {
    toast.error(e instanceof Error ? e.message : String(e));
    return false;
  }
}

const STATUS_TEXT: Record<string, string> = {
  queued: "Waiting to start", running: "Rewriting the summary…", waiting_limit: "Waiting for the Claude usage limit to reset",
  done: "Done", needs_human: "Done", failed: "Failed", stopped: "Stopped",
};

/** "Rebuild summary" (ADR-0023 §6): Claude rewrites the rules from the references' saved studies and the
 * take / leave-out notes. It does not watch the videos again. The new summary is live when it is done (ADR-0026). */
export function RebuildSummary({ styleId, onSaved }: { styleId: string; onSaved: () => void }) {
  const [st, setSt] = useState<RebuildStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const job = st?.job ?? null;
  const active = !!job?.active;
  const [wasActive, setWasActive] = useState(false);
  useEffect(() => {          // reload the page's summary once a running rebuild has saved its result
    if (active) setWasActive(true);
    else if (wasActive && st?.saved) { setWasActive(false); onSaved(); }
  }, [active, wasActive, st?.saved, onSaved]);

  useEffect(() => {
    let alive = true;
    const load = () => stylesApi.rebuildStatus(styleId).then((s) => alive && setSt(s)).catch(() => alive && setSt({ job: null }));
    load();
    const onStart = (e: Event) => { if ((e as CustomEvent).detail === styleId) load(); };
    window.addEventListener(REBUILD_EVENT, onStart);
    return () => { alive = false; window.removeEventListener(REBUILD_EVENT, onStart); };
  }, [styleId]);
  useEffect(() => {
    if (!active) return;
    return every(() => stylesApi.rebuildStatus(styleId).then(setSt).catch(() => {}), POLL_MS);
  }, [active, styleId]);

  async function go() {
    setBusy(true);
    await startRebuild(styleId);
    setConfirm(false);
    setBusy(false);
  }
  async function stop() {
    if (!job) return;
    try {
      await api.stop(job.id);
      setSt(await stylesApi.rebuildStatus(styleId));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  const failedNote = job && (job.status === "failed" || job.status === "stopped") ? job.error : null;
  return (
    <div className="space-y-2 rounded-lg border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Sparkles className="size-4" />
        <span className="text-sm font-medium">Rebuild the summary from the references</span>
        {job && <Badge variant="outline">{STATUS_TEXT[job.status] ?? job.status}</Badge>}
        <div className="ml-auto flex gap-2">
          {active
            ? <Button size="sm" variant="outline" onClick={stop} disabled={job?.stop_requested}><Loader2 className="size-3.5 animate-spin" /> {job?.stop_requested ? "Stopping…" : "Stop"}</Button>
            : !confirm && <Button size="sm" variant="outline" onClick={() => setConfirm(true)}>Rebuild summary</Button>}
        </div>
      </div>
      <p className="text-muted-foreground text-xs">Claude rewrites the rules below from the references and your "take from it" /
        "leave out" notes. When two references disagree, the one higher in the list wins.</p>
      {confirm && !active && (
        <div className="bg-muted/40 flex flex-wrap items-center gap-2 rounded-md p-2 text-sm">
          <span className="flex-1">This uses Claude, takes a few minutes and replaces the summary below.</span>
          <Button size="sm" disabled={busy} onClick={go}>{busy && <Loader2 className="size-3.5 animate-spin" />} Start</Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => setConfirm(false)}>Cancel</Button>
        </div>
      )}
      {job?.status === "queued" && <LimitNotice what="The rebuild and other new jobs" />}
      {!!st?.not_studied?.length && (
        <p className="text-xs text-amber-700">Not studied yet, so not used: {st.not_studied.join(", ")}.</p>
      )}
      {!active && !!st?.unused?.length && (
        <p className="text-xs text-amber-700">No rule came from: {st.unused.join(", ")}. You can remove them above.</p>
      )}
      {failedNote && <p className="text-destructive text-xs">{failedNote}</p>}
    </div>
  );
}

/** The fixed rules every style gets (ADR-0023): visible, never editable. */
export function FixedRules() {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    stylesApi.fixedRules().then((r) => setText(r.text)).catch(() => setText(""));
  }, []);
  if (!text) return null;
  return (
    <Card className="shadow-sm">
      <details>
        <summary className="flex cursor-pointer items-center gap-2 px-6 py-1 font-medium"><Lock className="size-4" /> Fixed rules (cannot be changed)</summary>
        <CardContent className="space-y-2 pt-3">
          <p className="text-muted-foreground text-xs">The app adds these to every style to keep videos legal and on-brand. They win over anything in the style.</p>
          <pre className="max-h-[50vh] overflow-auto font-sans text-sm leading-relaxed whitespace-pre-wrap">{text}</pre>
        </CardContent>
      </details>
    </Card>
  );
}
