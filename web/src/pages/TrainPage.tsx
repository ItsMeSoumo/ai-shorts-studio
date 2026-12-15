import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, Check, FlaskConical, GraduationCap, Loader2, Palette, Pencil, TriangleAlert } from "lucide-react";
import { DraftSection, Reference, referencesApi, Study, trainApi } from "@/api";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { later } from "@/lib/visibility";

const err = (e: unknown) => toast.error(e instanceof Error ? e.message : String(e));

/** Train: teach the editor a new look from a reference, review the rules and save it as a style (ADR-0018 §4). */
export function TrainPage({ studyId, query }: { studyId?: string; query?: string }) {
  if (studyId) return <StudyView id={studyId} />;
  return <TrainHome preselect={new URLSearchParams(query ?? "").get("ref") ?? ""} />;
}

function Steps() {
  const steps = ["Pick a reference", "Study (about 5-10 min)", "Review the rules and save"];
  return (
    <ol className="flex flex-wrap gap-2 text-xs">
      {steps.map((s, i) => (
        <li key={s} className="bg-muted flex items-center gap-1.5 rounded-full px-3 py-1">
          <span className="bg-primary text-primary-foreground flex size-4 items-center justify-center rounded-full text-[10px]">{i + 1}</span>{s}
        </li>
      ))}
    </ol>
  );
}

function TrainHome({ preselect }: { preselect: string }) {
  const [refs, setRefs] = useState<Reference[] | null>(null);
  const [data, setData] = useState<Awaited<ReturnType<typeof trainApi.overview>> | null>(null);
  const [refId, setRefId] = useState(preselect);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"one" | "combine">("one");
  useEffect(() => {
    referencesApi.list().then((r) => setRefs(r.filter((x) => x.status === "ready"))).catch(() => setRefs([]));
    let alive = true;
    let cancel: (() => void) | undefined;
    const load = () => trainApi.overview().then((d) => {
      if (!alive) return;
      setData(d);
      if (d.studies.some((s) => s.active)) cancel = later(load, 5000);
    }).catch(() => undefined);
    load();
    return () => {
      alive = false;
      cancel?.();
    };
  }, []);
  const chosen = refs?.find((r) => r.id === refId);
  useEffect(() => {
    if (chosen && !notes) setNotes(chosen.notes);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chosen?.id]);

  async function start() {
    setBusy(true);
    try {
      const job = await trainApi.start(refId, notes);
      toast.success("Study started. It takes about 5-10 minutes.");
      window.location.hash = `#/train/study/${encodeURIComponent(job.id)}`;
    } catch (e) {
      err(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight"><GraduationCap className="size-6" /> Train a style</h1>
        <p className="text-muted-foreground text-sm">The analyst measures a reference you like and writes rules for our editor. You keep, drop or
          change each rule and save it as a style you can pick for new videos.</p>
        <Steps />
      </div>

      <div className="bg-muted inline-flex rounded-lg p-1 text-sm">
        {([["one", "One reference → one style"], ["combine", "Combine references → one style"]] as const).map(([m, label]) => (
          <button key={m} onClick={() => setMode(m)}
            className={cn("rounded-md px-3 py-1.5", mode === m ? "bg-background font-medium shadow-sm" : "text-muted-foreground")}>{label}</button>
        ))}
      </div>

      {mode === "combine" ? <CombineForm refs={refs} /> : (
      <Card className="shadow-sm">
        <CardHeader><CardTitle className="text-base">1. Start a study</CardTitle>
          <CardDescription>{refs && refs.length === 0 ? <>No reference is ready yet. <a className="text-primary underline" href="#/references">Add one first</a>.</> : "Pick a reference and say what you like about it."}</CardDescription></CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5"><Label>Reference</Label>
              <select className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm" value={refId} onChange={(e) => { setRefId(e.target.value); setNotes(""); }}>
                <option value="">Choose…</option>
                {refs?.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
              </select></div>
          </div>
          <div className="space-y-1.5"><Label>What do you like or want from it?</Label>
            <Textarea rows={3} maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. constant visuals, speaker small, split screen most of the time, soft music" /></div>
          <Button disabled={busy || !refId} onClick={start}><FlaskConical className="size-4" /> Start the study</Button>
          <p className="text-muted-foreground text-xs">Uses Claude (one study at a time). If notes and the reference disagree, the analyst lists the conflict for you to decide.</p>
        </CardContent>
      </Card>
      )}

      <Card className="shadow-sm">
        <CardHeader><CardTitle className="text-base">Studies</CardTitle></CardHeader>
        <CardContent className="divide-y text-sm">
          {!data ? <Loader2 className="size-4 animate-spin" /> : data.studies.length === 0 ? <p className="text-muted-foreground">No studies yet.</p>
            : data.studies.map((s) => (
              <a key={s.id} href={`#/train/study/${encodeURIComponent(s.id)}`} className="hover:bg-muted/50 flex items-center gap-3 py-2">
                <span className="min-w-0 flex-1 truncate font-medium">{s.reference_title}</span>
                <span className="text-muted-foreground text-xs">{s.created_at && new Date(s.created_at).toLocaleString()}</span>
                <StatusBadge job={s.status} />
              </a>
            ))}
        </CardContent>
      </Card>
    </div>
  );
}

const MAX_COMBINE = 6;

/** ADR-0018 §7: pick 2-6 references and say what to take from each; the analyst makes one style from them. */
function CombineForm({ refs }: { refs: Reference[] | null }) {
  const [picked, setPicked] = useState<{ id: string; notes: string }[]>([]);
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const byId = useMemo(() => new Map((refs ?? []).map((r) => [r.id, r])), [refs]);
  function toggle(r: Reference) {
    setPicked((p) => p.some((x) => x.id === r.id) ? p.filter((x) => x.id !== r.id)
      : p.length >= MAX_COMBINE ? p : [...p, { id: r.id, notes: r.notes }]);
  }
  async function start() {
    setBusy(true);
    try {
      const job = await trainApi.combine(picked.map((p) => ({ reference_id: p.id, notes: p.notes })), title, notes);
      toast.success("Combination study started. It takes about 5 minutes per reference.");
      window.location.hash = `#/train/study/${encodeURIComponent(job.id)}`;
    } catch (e) {
      err(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="shadow-sm">
      <CardHeader><CardTitle className="text-base">1. Combine references into one style</CardTitle>
        <CardDescription>Pick 2 to {MAX_COMBINE} references. For each, write what to take from it (the captions of one, the B-roll of another).
          Leave a note empty to take its main style. The analyst writes one set of rules and says which reference each comes from.</CardDescription></CardHeader>
      <CardContent className="space-y-5">
        {!refs ? <Loader2 className="size-4 animate-spin" /> : refs.length < 2 ? <p className="text-muted-foreground text-sm">Add at least two references first.</p> : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {refs.map((r) => {
              const n = picked.findIndex((x) => x.id === r.id);
              return (
                <button key={r.id} onClick={() => toggle(r)} title={r.notes}
                  className={cn("overflow-hidden rounded-lg border text-left transition", n >= 0 ? "border-primary ring-primary ring-2" : "hover:border-foreground/30")}>
                  <div className="bg-muted relative aspect-video">
                    {r.cover && <img src={referencesApi.fileUrl(r.id, r.cover)} alt="" loading="lazy" className="size-full object-cover" />}
                    {n >= 0 && <span className="bg-primary text-primary-foreground absolute top-1.5 left-1.5 flex size-5 items-center justify-center rounded-full text-xs">{n + 1}</span>}
                  </div>
                  <p className="truncate px-2 py-1.5 text-xs font-medium">{r.title}</p>
                </button>
              );
            })}
          </div>
        )}
        {picked.length > 0 && (
          <div className="space-y-3">
            {picked.map((p, i) => (
              <div key={p.id} className="space-y-1.5">
                <Label>{i + 1}. What to take from “{byId.get(p.id)?.title ?? p.id}”</Label>
                <Textarea rows={2} maxLength={2000} value={p.notes} placeholder="Empty = its main style"
                  onChange={(e) => setPicked((all) => all.map((x) => x.id === p.id ? { ...x, notes: e.target.value } : x))} />
              </div>
            ))}
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5"><Label>Name of the combined study (optional)</Label>
            <Input value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Split B-roll + clean serif" /></div>
        </div>
        <div className="space-y-1.5"><Label>Anything for the whole style? (optional)</Label>
          <Textarea rows={2} maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. calm and clean overall, speaker small" /></div>
        <Button disabled={busy || picked.length < 2} onClick={start}><FlaskConical className="size-4" /> Start the combination study</Button>
        <p className="text-muted-foreground text-xs">Uses Claude, about 5 minutes per reference. Where two references disagree, the analyst asks you to decide.</p>
      </CardContent>
    </Card>
  );
}

function StudyView({ id }: { id: string }) {
  const [study, setStudy] = useState<Study | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rev, setRev] = useState(0);
  useEffect(() => {
    let alive = true;
    let cancel: (() => void) | undefined;
    const load = () => trainApi.study(id).then((s) => {
      if (!alive) return;
      setStudy(s);
      if (s.active) cancel = later(load, 5000);
    }).catch((e) => alive && setError(e instanceof Error ? e.message : String(e)));
    load();
    return () => {
      alive = false;
      cancel?.();
    };
  }, [id, rev]);
  if (error) return <p className="text-destructive">{error}</p>;
  if (!study) return <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Loading…</p>;
  const conflicts = study.result?.conflicts ?? [];
  const saved = study.saved ?? [];

  return (
    <div className="space-y-6">
      <a href="#/train" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"><ArrowLeft className="size-4" /> Train</a>
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight">Study: {study.reference_title}</h1>
          <p className="text-muted-foreground mt-1 text-sm">{study.notes && <>What you asked for: “{study.notes}”</>}</p>
          {study.references && (
            <ul className="mt-2 space-y-1 text-sm">
              {study.references.map((r, i) => (
                <li key={r.id}><a className="text-primary hover:underline" href={`#/references/${encodeURIComponent(r.id)}`}>{i + 1}. {r.title ?? r.id}</a>
                  <span className="text-muted-foreground"> · take: {r.notes || "its main style"}</span></li>
              ))}
            </ul>
          )}
        </div>
        <StatusBadge job={study.status} big />
      </div>
      {study.active && <Card className="shadow-sm"><CardContent className="text-muted-foreground flex items-center gap-2 pt-6 text-sm">
        <Loader2 className="size-4 animate-spin" /> The analyst is measuring the reference. This page updates by itself (about 5-10 min). You can <a className="text-primary underline" href={`#/jobs/${encodeURIComponent(study.id)}`}>watch it live</a>.</CardContent></Card>}
      {study.error && <p className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{study.error}</p>}
      {study.result?.summary && <p className="text-sm">{study.result.summary}</p>}

      {conflicts.length > 0 && (
        <Card className="border-amber-200 bg-amber-50/50 shadow-sm">
          <CardHeader><CardTitle className="flex items-center gap-2 text-base"><TriangleAlert className="size-4 text-amber-600" /> Decisions for you ({conflicts.length})</CardTitle>
            <CardDescription>Where your notes and the reference disagree. The rules follow your notes; change them below if you decide otherwise.</CardDescription></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {conflicts.map((c, i) => (
              <div key={i} className="rounded-md border bg-white p-3">
                <p className="font-medium">{String(c.topic ?? `Conflict ${i + 1}`)}</p>
                {c.measured != null && <p><span className="text-muted-foreground">Reference:</span> {String(c.measured)}</p>}
                {c.note != null && <p><span className="text-muted-foreground">Your note:</span> {String(c.note)}</p>}
                {c.draft_rule != null && <p><span className="text-muted-foreground">Draft rule:</span> {String(c.draft_rule)}</p>}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {saved.map((v) => (
        <Card key={v.id} className="border-emerald-300 shadow-sm">
          <CardContent className="flex flex-wrap items-center gap-3 pt-6 text-sm">
            <Palette className="size-4" /> Saved as the style <span className="font-medium">{v.name}</span>. You can pick it for new videos now.
            <Button variant="outline" size="sm" className="ml-auto" asChild>
              <a href={`#/styles/${encodeURIComponent(v.style_id)}`}>Open the style</a></Button>
          </CardContent>
        </Card>
      ))}
      {study.draft && (saved.length === 0 ? <RuleReview study={study} onSaved={() => setRev((r) => r + 1)} /> : (
        <Card className="shadow-sm"><details>
          <summary className="cursor-pointer px-6 py-1 font-medium">Review the rules again (save as another style)</summary>
          <CardContent className="pt-3"><RuleReview study={study} onSaved={() => setRev((r) => r + 1)} /></CardContent>
        </details></Card>
      ))}
      {study.breakdown && (
        <Card className="shadow-sm"><details>
          <summary className="cursor-pointer px-6 py-1 font-medium">What the analyst measured (breakdown)</summary>
          <CardContent className="pt-3"><pre className="max-h-[60vh] overflow-auto font-sans text-sm whitespace-pre-wrap">{study.breakdown}</pre></CardContent>
        </details></Card>
      )}
    </div>
  );
}

type Rule = { text: string; keep: boolean; edited: boolean };

function RuleReview({ study, onSaved }: { study: Study; onSaved: () => void }) {
  const initial = useMemo(() => (study.draft?.sections ?? []).map((s) => ({ title: s.title, rules: s.rules.map((t) => ({ text: t, keep: true, edited: false })) })), [study.draft]);
  const [sections, setSections] = useState<{ title: string; rules: Rule[] }[]>(initial);
  const [editing, setEditing] = useState<string | null>(null);
  const suggested = String(study.draft?.header?.name ?? "").replace(/\s*\(.*draft.*\)\s*$/i, "");
  const [name, setName] = useState(suggested || study.reference_title);
  const [styleId, setStyleId] = useState(slug(suggested || study.reference_title));
  const [bestFor, setBestFor] = useState(String(study.draft?.header?.best_for ?? ""));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const counts = sections.flatMap((s) => s.rules).reduce((a, r) => ({ kept: a.kept + (r.keep ? 1 : 0), all: a.all + 1 }), { kept: 0, all: 0 });

  const update = (si: number, ri: number, patch: Partial<Rule>) =>
    setSections((ss) => ss.map((s, i) => i !== si ? s : { ...s, rules: s.rules.map((r, j) => j !== ri ? r : { ...r, ...patch }) }));

  async function save() {
    setBusy(true);
    try {
      const body: DraftSection[] = sections.map((s) => ({ title: s.title, rules: s.rules.filter((r) => r.keep).map((r) => r.text) }));
      await trainApi.saveStyle(study.id, { style_id: styleId, name, sections: body, best_for: bestFor, note });
      toast.success("Saved. You can pick this style for new videos now.");
      onSaved();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      err(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="shadow-sm">
      <CardHeader>
        <CardTitle className="text-base">3. Review the rules ({counts.kept} of {counts.all} kept)</CardTitle>
        <CardDescription>Untick a rule to drop it, or click the pencil to change its words. The editor follows the kept rules exactly as written.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {sections.map((s, si) => (
          <div key={si} className="space-y-2">
            {s.title && <h3 className="flex items-center gap-2 font-semibold">{s.title}
              <button className="text-muted-foreground text-xs font-normal underline" onClick={() => setSections((ss) => ss.map((x, i) => i !== si ? x : { ...x, rules: x.rules.map((r) => ({ ...r, keep: !x.rules.every((y) => y.keep) })) }))}>
                {s.rules.every((r) => r.keep) ? "drop all" : "keep all"}</button></h3>}
            {s.rules.map((r, ri) => {
              const key = `${si}-${ri}`;
              return (
                <div key={key} className={cn("flex gap-3 rounded-md border p-3", !r.keep && "bg-muted/40 opacity-60")}>
                  <input type="checkbox" className="mt-1 size-4 shrink-0" checked={r.keep} onChange={(e) => update(si, ri, { keep: e.target.checked })} aria-label="Keep this rule" />
                  <div className="min-w-0 flex-1">
                    {editing === key ? (
                      <Textarea rows={Math.min(14, r.text.split("\n").length + 1)} value={r.text} className="font-mono text-xs"
                        onChange={(e) => update(si, ri, { text: e.target.value, edited: true })} />
                    ) : <pre className={cn("font-sans text-sm whitespace-pre-wrap", !r.keep && "line-through")}>{r.text}</pre>}
                    {r.edited && <Badge variant="outline" className="mt-1">edited</Badge>}
                  </div>
                  <Button size="icon" variant="ghost" className="shrink-0" onClick={() => setEditing(editing === key ? null : key)} aria-label="Edit">
                    {editing === key ? <Check className="size-4" /> : <Pencil className="size-4" />}</Button>
                </div>
              );
            })}
          </div>
        ))}
        <div className="grid gap-4 border-t pt-4 sm:grid-cols-2">
          <div className="space-y-1.5"><Label>Style name</Label><Input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} /></div>
          <div className="space-y-1.5"><Label>Short id (letters, digits, dashes)</Label><Input value={styleId} onChange={(e) => setStyleId(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-").slice(0, 48))} /></div>
          <div className="space-y-1.5 sm:col-span-2"><Label>Best for</Label><Input value={bestFor} onChange={(e) => setBestFor(e.target.value)} /></div>
          <div className="space-y-1.5 sm:col-span-2"><Label>Note for the record (optional)</Label><Input value={note} onChange={(e) => setNote(e.target.value)} /></div>
        </div>
        <Button disabled={busy || counts.kept === 0 || !styleId} onClick={save}>Save as a style</Button>
      </CardContent>
    </Card>
  );
}

function slug(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
}
