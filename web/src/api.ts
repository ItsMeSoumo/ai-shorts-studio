export type JobStatus =
  | "queued" | "running" | "waiting_limit" | "done" | "needs_human" | "failed" | "approved" | "rejected" | "stopped";

export interface Style {
  id: string;
  name: string;
  best_for: string;
  avoid_for: string;
  reference?: StyleReference | null;
  /** A combined style's other references (ADR-0018 §7). */
  also_references?: StyleReference[];
  /** The live version (0 = the git file) and when it was last saved in the app (null = never). */
  version?: number;
  last_edited?: string | null;
  from_git?: boolean;
  /** ADR-0023: every reference in order, with what to take from it and what to leave out. */
  references?: StyleRefEntry[];
}

export interface StyleRefEntry extends Partial<StyleReference> {
  id: string;
  take: string;
  avoid: string;
}

/** One saved text of a style (ADR-0026: every save is live at once). */
export interface StyleVersion {
  id: number;
  style_id: string;
  version: number;
  name: string;
  origin: "house" | "train" | "edit";
  note: string;
  reference_id: string | null;
  study_job_id: string | null;
  created_at: string | null;
  text?: string;
}

/** Where a style's look comes from (phase B: one shared reference library outside git). */
export interface StyleReference {
  id: string;
  title?: string | null;
  url?: string | null;
  creator?: string | null;
  added?: string | null;
  use?: string | null;
  notes?: string | null;
  breakdown?: string | null;
  images: string[];
  video?: string | null;
  frames: number;
  available: boolean;
}

export interface StyleDetail extends Style {
  effects: string[];
  last_reviewed: string;
  notes: string;
  /** ADR-0028: music moods ([] = no music) and SFX on or off. */
  sound?: StyleSound;
}

export interface StyleSound { music: string[]; sfx: boolean }
export const MUSIC_MOODS = ["calm", "warm", "hopeful", "curious", "upbeat", "tense", "serious"] as const;
export interface MusicTrack { id: string; title: string; artist: string; mood: string; provider: string; source_url: string; duration_s: number }

const post = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const put = (url: string, body: unknown) =>
  fetch(url, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const stylesApi = {
  list: () => fetch(`/api/styles?${wsQuery()}`).then((r) => json<Style[]>(r)),
  get: (id: string) => fetch(`/api/styles/${encodeURIComponent(id)}`).then((r) => json<StyleDetail>(r)),
  fileUrl: (id: string, name: string) => `/api/styles/${encodeURIComponent(id)}/reference/${encodeURIComponent(name)}`,
  text: (id: string) => fetch(`/api/styles/${encodeURIComponent(id)}/text`).then((r) => json<{ style_id: string; version: number; text: string }>(r)),
  /** The whole style text (header + summary); live for the next video. */
  edit: (id: string, text: string, note: string) =>
    put(`/api/styles/${encodeURIComponent(id)}/text`, { text, note }).then((r) => json<StyleVersion>(r)),
  create: (body: { style_id: string; name: string; best_for: string }) =>
    post("/api/styles", { ...body, workspace: workspaceApi.current() }).then((r) => json<StyleVersion>(r)),
  remove: (id: string) => fetch(`/api/styles/${encodeURIComponent(id)}`, { method: "DELETE" }).then(async (r) => {
    if (!r.ok) await json(r);
  }),
  /** ADR-0023: the whole reference list in order; leaving one out removes it. Live at once. */
  setReferences: (id: string, references: { id: string; take: string; avoid: string }[], note: string) =>
    put(`/api/styles/${encodeURIComponent(id)}/references`, { references, note }).then((r) => json<StyleVersion>(r)),
  /** The summary (the style's rules) without the header. Live at once. */
  setSound: (id: string, sound: StyleSound) =>
    put(`/api/styles/${encodeURIComponent(id)}/sound`, sound).then((r) => json<StyleVersion>(r)),
  music: () => fetch("/api/music").then((r) => json<MusicTrack[]>(r)),
  setSummary: (id: string, summary: string, note: string) =>
    put(`/api/styles/${encodeURIComponent(id)}/summary`, { summary, note }).then((r) => json<StyleVersion>(r)),
  fixedRules: () => fetch("/api/style-rules/fixed").then((r) => json<{ text: string }>(r)),
  /** ADR-0023 §6: rewrite the summary from the references' saved studies; live when done. Uses Claude. */
  rebuild: (id: string) => post(`/api/styles/${encodeURIComponent(id)}/rebuild`, {}).then((r) => json<RebuildStatus>(r)),
  rebuildStatus: (id: string) => fetch(`/api/styles/${encodeURIComponent(id)}/rebuild`).then((r) => json<RebuildStatus>(r)),
};

/** Whether the worker holds new jobs back for Claude's usage window (app/worker/limits.py). */
export interface LimitStatus {
  paused: boolean;
  until: number | null;          // epoch seconds of the window's reset
  window: string | null;         // e.g. "seven_day", "five_hour"
  utilization: number | null;    // 0-1
  threshold: number;             // LIMIT_PAUSE_UTILIZATION
}
export const limitsApi = { get: () => fetch("/api/limits").then((r) => json<LimitStatus>(r)) };

/** Editor models a short may be made with. Picked per short (job), never fixed by the style. */
export interface EditorModels {
  default: string;
  models: string[];
}
export const modelsApi = { get: () => fetch("/api/models").then((r) => json<EditorModels>(r)) };

/** "claude-opus-5-5" -> "Opus 5.5" */
export function modelLabel(id: string | null | undefined): string {
  if (!id) return "Default";
  const m = /^claude-([a-z]+)-(\d+)-(\d+)/.exec(id);
  return m ? `${m[1][0].toUpperCase()}${m[1].slice(1)} ${m[2]}.${m[3]}` : id;
}

export interface RebuildStatus {
  job: Job | null;
  /** The new summary was saved (live). */
  saved?: boolean;
  references?: string[];
  not_studied?: string[];
  /** Listed references no rule of the new summary comes from. */
  unused?: string[];
}

export interface AgentResult {
  status?: string;
  qa_score?: number;
  qa_failed_checks?: string[];
  listen_words_pending?: unknown[];
  problems?: string[];
  summary?: string;
  duration_s?: number;
}

/** Where the editor's time went (run_summary.timing, app/worker/timing.py). */
export interface RunTiming {
  wall_seconds: number;
  tool_seconds: number;
  model_seconds: number;
  steps: number;
  images_read?: number;
  context_tokens?: { first: number; peak: number; last: number } | null;
}

/** Reviewer view of the HyperFrames check gate (run_summary.hyperframes_gate, ADR-0002). */
export interface HfGate {
  version?: string;
  checks?: number;
  failed_checks?: number;
  locked?: boolean;
  last_check_ok?: boolean | null;
  errors?: number | null;
  warnings?: number | null;
  warning_codes?: Record<string, number>;
  snapshots?: number;
  snapshot_dir?: string | null;
  rendered_via_gate?: boolean;
  render_seconds?: number | null;
  unreadable?: boolean;
}

export interface Job {
  id: string;
  style: string;
  mode: string;
  clip_name: string;
  notes: string;
  status: JobStatus;
  active: boolean;
  attempts: number;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  not_before: string | null;
  qa_score: number | null;
  error: string | null;
  review_note: string | null;
  kind?: "edit" | "study" | "fix" | "rebuild";
  style_version?: number | null;
  parent_id?: string | null;
  model?: string | null;          // editor model picked for this short; null = the server default
  speed?: number | null;          // presenter speed (ADR-0031); null = normal
  stop_requested?: boolean;
  result: AgentResult | null;
  summary: { model?: string | null; wall_seconds?: number; num_turns?: number; api_equivalent_cost_usd?: number | null; renderer?: string | null;
    hyperframes_gate?: HfGate | null; timing?: RunTiming | null } | null;
  files?: string[];
  snapshots?: string[];
  texts?: Record<string, string>;
}

export interface ProgressItem {
  ts: string;
  kind: "say" | "tool" | "limit" | "guard" | "error" | "start" | "end";
  text: string;
}

async function json<T>(res: Response): Promise<T> {
  if (res.status === 401 && res.headers.get("X-Login-Required")) {
    window.location.href = "/login";   // session expired on the serverless studio (ADR-0033)
    throw new Error("login required");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export type SourceStatus = "queued" | "analyzing" | "ready" | "cut_requested" | "cutting" | "failed";

/** One moment in a long video: an AI suggestion or her own pick (ADR-0006). */
export interface Clip {
  id: string;
  origin: "ai" | "manual" | "drive";
  start: number;
  end: number;
  duration: number;
  score?: number;
  strong?: boolean;
  shortlisted?: boolean;
  title: string;
  hook?: string;
  why?: string;
  claims?: string[];
  text: string;
  state: "suggested" | "to_cut" | "queued" | "failed";
  job_id?: string;
  job_status?: JobStatus | null;
  model?: string | null;          // the editor model picked for this clip
  error?: string | null;
  warning?: string | null;
}

export interface Source {
  id: string;
  file_name: string;
  status: SourceStatus;
  active: boolean;
  finder: "ai" | "manual" | "single";
  target_seconds: number;
  requested: number;
  stage: string | null;
  progress: number | null;
  message: string | null;
  error: string | null;
  duration_s: number | null;
  width: number | null;
  height: number | null;
  created_at: string | null;
  clip_count: number;
  jobs: number;
  size: number | null;
  drive_id: string | null;
  job_id: string | null;
  downloaded: boolean;
  clips?: Clip[];
  transcript?: { s: number; e: number; text: string }[];
}

export interface Pick {
  id?: string;
  start: number;
  end: number;
  title?: string;
  model?: string | null;   // this short's editor model; null = the default picked for the batch
  speed?: number | null;   // this short's presenter speed (ADR-0031); null = the batch speed
}

export interface DriveFile {
  id: string;
  name: string;
  mime: string;
  size: number;
  can_download: boolean;
  duration_s: number | null;
  width: number | null;
  height: number | null;
}

export interface DriveStatus {
  configured: boolean;
  email?: string | null;
  inbox?: boolean;
  max_video_mb?: number;
  error?: string;
}

export interface NewSource {
  link: string;
  finder: "ai" | "manual" | "single";
  target_seconds?: number;
  requested?: number;
  style?: string;
  notes?: string;
  model?: string | null;
  speed?: number | null;   // single only: presenter speed (ADR-0031)
}

export const driveApi = {
  status: () => fetch("/api/drive/status").then((r) => json<DriveStatus>(r)),
  check: (link: string) => post("/api/drive/check", { link }).then((r) => json<DriveFile>(r)),
  inbox: () => fetch("/api/drive/inbox").then((r) => json<DriveFile[]>(r)),
  link: (id: string) => `https://drive.google.com/file/d/${id}/view`,
};

/** ADR-0030: workspaces (one per brand) are the top layer. The chosen one is kept in this browser. */
export interface Workspace { id: string; name: string; website: string }
const WS_KEY = "studio.workspace";
export const workspaceApi = {
  list: () => fetch("/api/workspaces").then((r) => json<Workspace[]>(r)),
  current: () => localStorage.getItem(WS_KEY) || "personal",
  choose: (id: string) => { localStorage.setItem(WS_KEY, id); window.location.hash = "#/"; window.location.reload(); },
};
const wsQuery = () => `workspace=${encodeURIComponent(workspaceApi.current())}`;

export const sourcesApi = {
  list: () => fetch(`/api/sources?${wsQuery()}`).then((r) => json<Source[]>(r)),
  get: (id: string) => fetch(`/api/sources/${encodeURIComponent(id)}`).then((r) => json<Source>(r)),
  create: (body: NewSource) => post("/api/sources", { ...body, workspace: workspaceApi.current() }).then((r) => json<Source>(r)),
  remove: (id: string) =>
    fetch(`/api/sources/${encodeURIComponent(id)}`, { method: "DELETE" }).then(async (r) => {
      if (!r.ok) await json(r);
    }),
  make: (id: string, clips: Pick[], style: string, notes: string, model: string | null = null,
    speed: number | null = null) =>
    post(`/api/sources/${encodeURIComponent(id)}/make`, { clips, style, notes, model, speed }).then((r) => json<Source>(r)),
  refind: (id: string, finder: string, target_seconds: number, requested: number) =>
    post(`/api/sources/${encodeURIComponent(id)}/refind`, { finder, target_seconds, requested }).then((r) => json<Source>(r)),
  videoUrl: (id: string) => `/api/sources/${encodeURIComponent(id)}/video`,
};

export const SOURCE_LABEL: Record<SourceStatus, string> = {
  queued: "Waiting",
  analyzing: "Finding moments",
  ready: "Pick your clips",
  cut_requested: "Cutting",
  cutting: "Cutting",
  failed: "Failed",
};

export function fmtSize(bytes: number | null | undefined): string {
  if (!bytes) return "";
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(2)} GB` : `${Math.max(1, Math.round(bytes / 1e6))} MB`;
}

/** 75.4 -> "1:15.4" */
export function fmtTime(t: number): string {
  const m = Math.floor(t / 60);
  const s = t - m * 60;
  return `${m}:${s.toFixed(1).padStart(4, "0")}`;
}

/** "1:15.4", "75.4" or "1:02:03" -> seconds; null when unreadable. */
export function parseTime(text: string): number | null {
  const parts = text.trim().split(":").map(Number);
  if (!parts.length || parts.some((p) => !Number.isFinite(p) || p < 0)) return null;
  return parts.reduce((acc, p) => acc * 60 + p, 0);
}

export const api = {
  styles: () => fetch(`/api/styles?${wsQuery()}`).then((r) => json<Style[]>(r)),
  jobs: () => fetch(`/api/jobs?${wsQuery()}`).then((r) => json<Job[]>(r)),
  job: (id: string) => fetch(`/api/jobs/${encodeURIComponent(id)}`).then((r) => json<Job>(r)),
  review: (id: string, decision: "approve" | "reject", note: string) =>
    fetch(`/api/jobs/${encodeURIComponent(id)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note }),
    }).then((r) => json<Job>(r)),
  stop: (id: string) => post(`/api/jobs/${encodeURIComponent(id)}/stop`, {}).then((r) => json<Job>(r)),
  removeJob: (id: string) =>
    fetch(`/api/jobs/${encodeURIComponent(id)}`, { method: "DELETE" }).then(async (r) => {
      if (!r.ok) await json(r);
    }),
  revise: (id: string, note: string, model: string | null = null) =>
    post(`/api/jobs/${encodeURIComponent(id)}/revise`, { note, model }).then((r) => json<Job>(r)),
  fileUrl: (id: string, path: string) => `/api/jobs/${encodeURIComponent(id)}/files/${path}`,
  eventsUrl: (id: string) => `/api/jobs/${encodeURIComponent(id)}/events`,
};

export const STATUS_LABEL: Record<JobStatus, string> = {
  queued: "In queue",
  running: "Editing",
  waiting_limit: "Waiting for Claude limit",
  done: "Ready for review",
  needs_human: "Needs your decision",
  failed: "Failed",
  approved: "Approved",
  rejected: "Changes requested",
  stopped: "Stopped",
};

/** A reference marketing added in the app (ADR-0018 §3). Study material only, never reused in an edit. */
export interface Reference {
  id: string;
  title: string;
  notes: string;
  url: string | null;
  status: "queued" | "downloading" | "ready" | "failed";
  error: string | null;
  duration_s: number | null;
  file_name: string | null;
  study_job_id: string | null;
  created_at: string | null;
  cover: string | null;
  video: string | null;
  used_by: string[];
  /** Set when the reference is in the trash (ADR-0023); restorable for 30 days. */
  deleted_at?: string | null;
  images?: string[];
  texts?: Record<string, string>;
}

export const referencesApi = {
  list: () => fetch(`/api/references?${wsQuery()}`).then((r) => json<Reference[]>(r)),
  trash: () => fetch(`/api/references?trash=true&${wsQuery()}`).then((r) => json<Reference[]>(r)),
  restore: (id: string) => post(`/api/references/${encodeURIComponent(id)}/restore`, {}).then((r) => json<Reference>(r)),
  get: (id: string) => fetch(`/api/references/${encodeURIComponent(id)}`).then((r) => json<Reference>(r)),
  create: (body: { link: string; title: string; notes: string; url: string }) =>
    post("/api/references", { ...body, workspace: workspaceApi.current() }).then((r) => json<Reference>(r)),
  edit: (id: string, body: { title?: string; notes?: string }) =>
    fetch(`/api/references/${encodeURIComponent(id)}`, {
      method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }).then((r) => json<Reference>(r)),
  remove: (id: string) =>
    fetch(`/api/references/${encodeURIComponent(id)}`, { method: "DELETE" }).then(async (r) => {
      if (!r.ok) await json(r);
    }),
  fileUrl: (id: string, name: string) => `/api/references/${encodeURIComponent(id)}/files/${encodeURIComponent(name)}`,
};

/** Train (ADR-0018 §4). */
export interface DraftSection { title: string; rules: string[] }

export interface Study extends Job {
  reference_id: string | null;
  reference_title: string;
  /** A combination study (ADR-0018 §7): every reference and what to take from it. */
  references: { id: string; title: string | null; notes: string }[] | null;
  breakdown: string | null;
  draft: { header: Record<string, unknown>; sections: DraftSection[] } | null;
  /** Styles saved from this study (each one live at once). */
  saved: StyleVersion[];
  result: (AgentResult & { conflicts?: Record<string, unknown>[]; could_not_measure?: unknown[] }) | null;
}

export const trainApi = {
  overview: () => fetch(`/api/train?${wsQuery()}`).then((r) => json<{ studies: (Job & { reference_title: string })[] }>(r)),
  start: (reference_id: string, notes: string) =>
    post("/api/train/studies", { reference_id, notes }).then((r) => json<Job>(r)),
  combine: (references: { reference_id: string; notes: string }[], title: string, notes: string) =>
    post("/api/train/studies", { references, title, notes }).then((r) => json<Job>(r)),
  study: (id: string) => fetch(`/api/train/studies/${encodeURIComponent(id)}`).then((r) => json<Study>(r)),
  /** Save the reviewed study as a style; it can be picked for new videos at once. */
  saveStyle: (id: string, body: { style_id: string; name: string; sections: DraftSection[]; best_for: string; note: string }) =>
    post(`/api/train/studies/${encodeURIComponent(id)}/save`, body).then((r) => json<StyleVersion>(r)),
};
