import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2, Music } from "lucide-react";
import { MUSIC_MOODS, MusicTrack, StyleSound as Sound, stylesApi } from "@/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** ADR-0028: the style's music moods and SFX switch. Saved live; QA holds every short to it. */
export function StyleSound({ styleId, sound, onSaved }: { styleId: string; sound: Sound; onSaved: () => void }) {
  const [music, setMusic] = useState<string[]>(sound.music);
  const [sfx, setSfx] = useState(sound.sfx);
  const [tracks, setTracks] = useState<MusicTrack[] | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setMusic(sound.music); setSfx(sound.sfx); }, [sound.music.join(","), sound.sfx]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { stylesApi.music().then(setTracks).catch(() => setTracks([])); }, []);

  const changed = music.slice().sort().join(",") !== sound.music.slice().sort().join(",") || sfx !== sound.sfx;
  const count = (mood: string) => tracks?.filter((t) => t.mood === mood).length ?? 0;
  const usable = tracks?.filter((t) => music.includes(t.mood)).length ?? 0;
  const toggle = (m: string) => setMusic((all) => all.includes(m) ? all.filter((x) => x !== m) : [...all, m]);

  async function save() {
    setBusy(true);
    try {
      await stylesApi.setSound(styleId, { music, sfx });
      toast.success("Sound saved. New videos use it from now on.");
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
        <CardTitle className="flex items-center gap-2 text-base"><Music className="size-4" /> Sound</CardTitle>
        <CardDescription>Music: a soft bed under the voice, only from licensed tracks in the library. Pick the moods that
          fit this style; none = no music. Sound effects: our own soft pops and whooshes when a graphic lands.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <div className="flex flex-wrap gap-2">
          {MUSIC_MOODS.map((m) => (
            <button key={m} onClick={() => toggle(m)} disabled={busy}
              className={cn("rounded-full border px-3 py-1", music.includes(m) ? "bg-primary text-primary-foreground border-primary" : "hover:bg-muted")}>
              {m} <span className="opacity-70">({count(m)})</span>
            </button>
          ))}
        </div>
        <p className={cn("text-xs", music.length && !usable ? "text-amber-700" : "text-muted-foreground")}>
          {!music.length ? "No music." : usable ? `${usable} licensed track(s) fit these moods.`
            : "No licensed track in these moods yet, so videos stay without music until one is added."}
          {" "}The number after each mood is how many tracks the library has.</p>
        <label className="flex items-center gap-2">
          <input type="checkbox" className="size-4" checked={sfx} disabled={busy} onChange={(e) => setSfx(e.target.checked)} />
          Sound effects on
        </label>
        {changed && (
          <div className="flex gap-2">
            <Button disabled={busy} onClick={save}>{busy && <Loader2 className="size-4 animate-spin" />} Save</Button>
            <Button variant="ghost" disabled={busy} onClick={() => { setMusic(sound.music); setSfx(sound.sfx); }}>Undo</Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
