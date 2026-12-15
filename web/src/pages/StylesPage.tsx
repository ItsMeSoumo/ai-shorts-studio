import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, ImageOff, Loader2, Palette, Plus, Trash2, Video } from "lucide-react";
import { Style, StyleDetail, stylesApi } from "@/api";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FixedRules, StyleReferences, StyleSummary } from "@/components/StyleReferences";
import { StyleSound } from "@/components/StyleSound";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** Every style and where its look comes from (ADR-0008). */
export function StylesPage({ id }: { id?: string }) {
  return id ? <StyleDetailView id={id} /> : <StyleGrid />;
}

function StyleGrid() {
  const [styles, setStyles] = useState<Style[] | null>(null);
  useEffect(() => {
    stylesApi.list().then(setStyles).catch(() => setStyles([]));
  }, []);
  if (!styles) return <Loading />;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight"><Palette className="size-6" /> Styles</h1>
        <p className="text-muted-foreground mt-1 text-sm">Each style is learned from reference videos. Open one to see its references and rules, or to change it.
          Train a style from references on the Train page, or write a new one here.</p>
      </div>
      <NewStyle />
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {styles.map((s) => {
          const ref = s.reference;
          const cover = ref?.images[0];
          return (
            <a key={s.id} href={`#/styles/${encodeURIComponent(s.id)}`} className="group">
              <Card className="h-full overflow-hidden pt-0 shadow-sm transition group-hover:shadow-md">
                <div className="bg-muted relative aspect-[16/9] overflow-hidden">
                  {cover ? (
                    <img src={stylesApi.fileUrl(s.id, cover)} alt="" loading="lazy"
                      className="size-full object-cover transition group-hover:scale-[1.02]" />
                  ) : (
                    <div className="text-muted-foreground flex size-full flex-col items-center justify-center gap-2 text-xs">
                      {ref ? <><ImageOff className="size-6" /> Reference media not in the library</> : <><Palette className="size-6" /> No reference, by design</>}
                    </div>
                  )}
                  {ref?.video && <Badge className="absolute top-3 right-3 gap-1"><Video className="size-3" /> Video</Badge>}
                </div>
                <CardHeader>
                  <CardTitle className="text-base">{s.name}</CardTitle>
                  <CardDescription className="line-clamp-2">{s.best_for}</CardDescription>
                </CardHeader>
                <CardContent className="text-muted-foreground text-xs">
                  {ref ? <>Learned from <span className="text-foreground">{ref.title ?? "a reference"}</span>
                    {!!s.also_references?.length && ` and ${s.also_references.length} more`}</>
                    : "The editor designs this look itself."}
                </CardContent>
              </Card>
            </a>
          );
        })}
      </div>
    </div>
  );
}

function NewStyle() {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [bestFor, setBestFor] = useState("");
  const [busy, setBusy] = useState(false);
  const styleId = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  if (!open) return <Button variant="outline" onClick={() => setOpen(true)}><Plus className="size-4" /> Write a new style</Button>;
  async function create() {
    setBusy(true);
    try {
      const v = await stylesApi.create({ style_id: styleId, name, best_for: bestFor });
      toast.success("Style created. Write its rules in the summary.");
      window.location.hash = `#/styles/${encodeURIComponent(v.style_id)}`;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="shadow-sm">
      <CardHeader><CardTitle className="text-base">Write a new style</CardTitle>
        <CardDescription>You get an outline to fill in. It can be picked for new videos at once.</CardDescription></CardHeader>
      <CardContent className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5"><Label>Name</Label><Input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} placeholder="e.g. Split B-roll" /></div>
          <div className="space-y-1.5"><Label>Best for</Label><Input value={bestFor} maxLength={300} onChange={(e) => setBestFor(e.target.value)} placeholder="e.g. fast explainers with numbers" /></div>
        </div>
        <p className="text-muted-foreground text-xs">Style id: <code>{styleId || "–"}</code></p>
        <div className="flex gap-2">
          <Button disabled={busy || styleId.length < 2} onClick={create}>Create style</Button>
          <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function StyleDetailView({ id }: { id: string }) {
  const [s, setS] = useState<StyleDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rev, setRev] = useState(0);
  useEffect(() => {
    stylesApi.get(id).then(setS).catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [id, rev]);
  if (error) return <p className="text-destructive">{error}</p>;
  if (!s) return <Loading />;
  const ref = s.reference;
  const reload = () => setRev((r) => r + 1);

  return (
    <div className="space-y-6">
      <a href="#/styles" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="size-4" /> All styles
      </a>
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{s.name}</h1>
        <p className="mt-1 text-sm"><span className="font-medium">Best for:</span> <span className="text-muted-foreground">{s.best_for}</span></p>
        {s.avoid_for && <p className="text-sm"><span className="font-medium">Avoid for:</span> <span className="text-muted-foreground">{s.avoid_for}</span></p>}
        <p className="text-muted-foreground mt-1 text-xs">
          Last edited: {s.last_edited ? new Date(s.last_edited).toLocaleString() : "never (the original rules)"}</p>
      </div>

      {s.id !== "open" && <StyleReferences key={`refs-${rev}`} styleId={s.id} onSaved={reload}
        refs={s.references ?? [ref, ...(s.also_references ?? [])].filter(Boolean).map((r) => ({ ...r!, take: "", avoid: "" }))} />}
      <StyleSound styleId={s.id} sound={s.sound ?? { music: [], sfx: false }} onSaved={reload} />
      <StyleSummary styleId={s.id} text={s.notes} editable={s.id !== "open"} onSaved={reload} />
      <FixedRules />
      {s.id !== "open" && s.id !== "explainer" && <DeleteStyle styleId={s.id} name={s.name} />}
    </div>
  );
}

function DeleteStyle({ styleId, name }: { styleId: string; name: string }) {
  const [busy, setBusy] = useState(false);
  async function remove() {
    if (!window.confirm(`Delete the style "${name}" for good? It disappears from the style list and cannot be chosen for new videos. Videos already made keep their own copy of the rules.`)) return;
    setBusy(true);
    try {
      await stylesApi.remove(styleId);
      toast.success(`"${name}" deleted.`);
      window.location.hash = "#/styles";
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="flex justify-end">
      <Button variant="outline" className="text-destructive" disabled={busy} onClick={remove}><Trash2 className="size-4" /> Delete this style</Button>
    </div>
  );
}

function Loading() {
  return <p className="text-muted-foreground flex items-center gap-2"><Loader2 className="size-4 animate-spin" /> Loading…</p>;
}
