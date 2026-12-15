# Shorts Studio

AI short-form video editor and serverless AWS studio. An AI editor turns a talking-head clip into a
reviewed 1080x1920 vertical short, following a structured training pack and selectable styles. A human always
approves; nothing is ever published automatically.

Status: **M1 (studio port + SDK runner)**. See `docs/PROGRESS.md`.

## Layout
| Path | What |
|---|---|
| `CLAUDE.md` | The editor agent's standing instructions (loaded by the SDK) |
| `.claude/skills/short-editor/` | The editing procedure as a skill |
| `training/` | Training pack: workflow, brand identity, craft rules, QA, mistakes, compliance, `styles/` |
| `tools/` | Tested scripts the agent runs (B-roll fetch, clip cutting) |
| `assets/` | Licensed fonts and SFX (`LICENCES.md` in each folder) |
| `library/` | Licensed B-roll library (`library.json`; media files not in git) |
| `references/` | Style study material (frames, breakdowns; videos not in git) |
| `app/` | Python app: config and the job runner (`app/worker/run_job.py`); API and UI come in M2/M3 |
| `jobs/` | One folder per job (not in git) |
| `docs/` | ADRs and progress log |

## Run one job (M1)
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env      # then fill the *_FILE paths
.venv\Scripts\python -m app.worker.run_job --clip samples\clip_01\clip.mp4 --style explainer
```
Close heavy apps first on an 8 GB laptop; run one job at a time.

Renderer: HyperFrames by default (`DEFAULT_RENDERER`, ADR-0002), pinned to `HYPERFRAMES_VERSION` and rendered only
through the check gate `tools/hf_gate.py` (check → snapshot → render). Each job's gate record is
`jobs/<id>/qa/hf_gate.json`; a HyperFrames job without a gated render ends as `needs_human`.

## Run the app (API + worker + UI)
Build the UI once (and after UI changes), then start two processes from the repo root.
Open http://127.0.0.1:8000 for the UI.
```powershell
cd web; npm ci; npm run build; cd ..          # writes web/dist, served by FastAPI
```
For UI development, `cd web; npm run dev` serves on :5173 and forwards `/api` to :8000.
```powershell
.venv\Scripts\python -m uvicorn --factory app.api.main:create_app --host 127.0.0.1 --port 8000   # API
.venv\Scripts\python -m app.worker.queue                                                           # worker
```
- `GET /api/jobs`, `GET /api/jobs/{id}`, `GET /api/jobs/{id}/events` (live progress, Server-Sent Events),
  `GET /api/jobs/{id}/files/out/short_v1.mp4`, `POST /api/jobs/{id}/review` (`approve` / `reject` + note),
  `GET /api/styles`, `GET /healthz`. Interactive docs: http://127.0.0.1:8000/docs
- The worker runs one job at a time; on a Claude usage limit it waits until the reset and retries (max 3 tries).
- No login yet: keep it on 127.0.0.1. Login and HTTPS come with the AWS deploy (M5).

### Videos come in as Google Drive links (ADR-0007, ADR-0006)
There is no file upload. Paste a Drive link: **Long video → many shorts** (30 s or 60 s, 1/2/3/5/10 or Max,
"AI finds clips" or "I'll pick the times") or **One clip (30–60 s)**. The worker downloads the video, transcribes
it (Groq, `GROQ_API_KEY_FILE`) and Claude proposes moments; you tick, edit, preview or add clips before anything
is edited. Each ticked clip becomes a normal job. The count means "up to": weak moments never pad the list.

Setup once: a Google Cloud service account with the Drive API enabled; its JSON key outside git in
`GOOGLE_SERVICE_ACCOUNT_FILE`; share videos (or a "Shorts Inbox" folder, `DRIVE_INBOX_FOLDER_ID`) with its email
as Viewer.
- `GET /api/drive/status`, `POST /api/drive/check` (`link`), `GET /api/drive/inbox`
- `POST /api/sources` (`link`, `finder` ai|manual|single, `target_seconds` 30|60, `requested` 1|2|3|5|10|0=Max,
  `style`, `notes`), `GET /api/sources`, `GET /api/sources/{id}`, `GET /api/sources/{id}/video`,
  `DELETE /api/sources/{id}`, `POST /api/sources/{id}/make`, `POST /api/sources/{id}/refind`
- Files go to `sources/<id>/` (git-ignored). Limits: `MAX_VIDEO_MB`; cost caps `MAX_JOB_BUDGET_USD`,
  `CLIP_FINDER_BUDGET_USD`.

### Styles and references (ADR-0008)
The **Styles** page shows each style's reference (video, contact sheets, breakdown, source). Reference text is in
`references/<ref>/`; media is in the shared library `REFERENCES_DIR` (fill it with
`python -I tools/reference_library.py --from <old project> --to <library>`).
- `GET /api/styles`, `GET /api/styles/{id}`, `GET /api/styles/{id}/reference/{file}`

## Tests
```powershell
.venv\Scripts\python -m pytest -q
```
