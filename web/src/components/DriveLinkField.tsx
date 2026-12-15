import { useEffect, useState } from "react";
import { CheckCircle2, FolderOpen, Link2, Loader2, TriangleAlert, X } from "lucide-react";
import { DriveFile, driveApi, DriveStatus, fmtSize, fmtTime } from "@/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** Paste a Google Drive link; the server checks it (shared? a video? size?) before anything starts. */
export function DriveLinkField(props: {
  status: DriveStatus | null;
  file: DriveFile | null;
  onFile: (f: DriveFile | null, link: string) => void;
  hint?: string;
}) {
  const [link, setLink] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [inbox, setInbox] = useState<DriveFile[]>([]);

  useEffect(() => {
    if (props.status?.inbox) driveApi.inbox().then(setInbox).catch(() => undefined);
  }, [props.status?.inbox]);

  // Check the link shortly after she stops typing or pastes.
  useEffect(() => {
    const text = link.trim();
    props.onFile(null, text);
    setError(null);
    if (!text) return;
    const t = window.setTimeout(async () => {
      setChecking(true);
      try {
        props.onFile(await driveApi.check(text), text);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setChecking(false);
      }
    }, 400);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [link]);

  const soft = props.file?.height != null && props.file.height < 1080;

  return (
    <div className="space-y-2">
      <Label htmlFor="drive-link" className="text-sm font-medium">Google Drive link</Label>
      <div className="relative">
        <Link2 className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2" />
        <Input id="drive-link" value={link} onChange={(e) => setLink(e.target.value)} className="h-11 pr-10 pl-9"
          placeholder="https://drive.google.com/file/d/…/view" autoComplete="off" />
        {link && (
          <button type="button" aria-label="Clear link" onClick={() => setLink("")}
            className="text-muted-foreground hover:text-foreground absolute top-1/2 right-3 -translate-y-1/2">
            <X className="size-4" />
          </button>
        )}
      </div>
      {props.hint && !link && <p className="text-muted-foreground text-xs">{props.hint}</p>}

      {checking && (
        <p className="text-muted-foreground flex items-center gap-2 text-sm">
          <Loader2 className="size-4 animate-spin" /> Checking the link with Google Drive…
        </p>
      )}
      {error && (
        <div className="border-destructive/30 bg-destructive/5 text-destructive flex gap-2 rounded-lg border p-3 text-sm">
          <TriangleAlert className="mt-0.5 size-4 shrink-0" /> <span>{error}</span>
        </div>
      )}
      {props.file && (
        <div className="border-success/30 bg-success/5 flex items-start gap-3 rounded-lg border p-3">
          <CheckCircle2 className="text-success mt-0.5 size-5 shrink-0" />
          <div className="min-w-0 text-sm">
            <p className="truncate font-medium">{props.file.name}</p>
            <p className="text-muted-foreground">
              {fmtSize(props.file.size)}
              {props.file.duration_s != null && <> · {fmtTime(props.file.duration_s)}</>}
              {props.file.height != null && <> · {props.file.width}×{props.file.height}</>}
            </p>
            {soft && <p className="text-warning-foreground mt-1 text-xs text-amber-700">
              {props.file.height}p source: vertical crops will look soft. 1080p or 4K is better.</p>}
          </div>
        </div>
      )}

      {inbox.length > 0 && !props.file && (
        <div className="pt-2">
          <p className="text-muted-foreground mb-2 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide">
            <FolderOpen className="size-3.5" /> Or pick from Shorts Inbox
          </p>
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {inbox.map((f) => (
              <Button key={f.id} type="button" variant="ghost" className="h-auto w-full justify-between py-2 text-left"
                onClick={() => setLink(driveApi.link(f.id))}>
                <span className="truncate">{f.name}</span>
                <span className="text-muted-foreground ml-3 shrink-0 text-xs">
                  {fmtSize(f.size)}{f.duration_s != null && ` · ${fmtTime(f.duration_s)}`}</span>
              </Button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
