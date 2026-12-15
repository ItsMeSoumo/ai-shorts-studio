# B-roll and music library

**Music (ADR-0025):** tracks are picked and downloaded **by a person**: from YouTube Studio's Audio Library, filter
"Attribution not required" (YouTube says these are not claimed by Content ID; terms: use in videos we create,
monetisable, never share the file on its own), or from Pixabay (its site allows no mass downloads). Then record each
with `python -I tools/music.py add TRACK.mp3 --source-url <track page> --title ... --artist ... --mood calm
--provider youtube|pixabay`. For the Audio Library, which has no public track page, the source URL is
`https://www.youtube.com/audiolibrary#track=<track id>`. That copies the file to `library/music/` (not in git) and
lists it with its licence in `library/music.json` (in git). The editor may use only listed tracks (`tools/music.py
list`, `mix`). On the server, copy `library/music/` and `music.json` to `/srv/studio/library/` and to the jobs bucket's
`library/` prefix so Fargate tasks get them.

Shared by every job. The editor (human or agent) decides **where** B-roll goes and **what** to search for.
`tools/broll_fetch.py` only finds and fetches it. Media files are not in git; `library.json` is.

## How to use (from the repo root)
The job runner already exports `PIXABAY_API_KEY` (from `PIXABAY_API_KEY_FILE` in `.env`). Never print it.
```
python tools/broll_fetch.py search "sydney skyline aerial" --n 6   # writes library/sheets/<query>.jpg, look at it
python tools/broll_fetch.py get pixabay 205119                    # downloads the one you chose
python tools/broll_fetch.py list                                  # what is already in the library
```
Options for `search`: `--orientation portrait|landscape|any`, `--min-duration 4`, `--provider pexels`
(needs `PEXELS_API_KEY`; Pexels has paused new keys, so Pixabay is the default).

## Rules
1. **Use only clips listed in `library.json`.** Each one has its source page, author and licence.
   Record the `provider` and `id` of every clip you use in your `EDIT_LOG.md`.
2. **Search once, then reuse.** Results are cached for 24 h. Do not loop over many queries
   (Pixabay: no mass downloads; limit 100 requests per 60 s).
3. **Check `risk_flags` and look at the frame before use:**
   - `people`: no recognisable faces (Pixabay licence: care with recognisable people).
   - `brand`: no visible logos or trademarks.
   - `property`: never imply a specific home is a Shorts Studio listing or a real deal
     (Australian Consumer Law, misleading conduct). Generic streets, skylines and interiors only.
   Flags come from tags, so they miss things and also raise false alarms (e.g. "opera house").
   The frame decides.
4. **Sharpness:** `upscale_9x16` above 1.2 will look soft as a full-frame 1080x1920 shot.
   Use such clips only small (inside a card) or not at all.
5. **Mute the clip audio** and conform the frame rate to the short (clips can be 50 or 60 fps).
6. Never edit files in `broll/`. Trim and grade copies in your own job folder.

## Licences
- Pixabay Content License: https://pixabay.com/service/license-summary/ (no attribution required;
  no standalone redistribution; care with recognisable people, logos and misleading use).
- Pexels License: https://www.pexels.com/license/
