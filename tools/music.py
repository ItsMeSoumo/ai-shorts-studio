"""Licensed music bed for a short (ADR-0025): a library of tracks with their licences, and one tested mix step.

A person picks and downloads tracks by hand from YouTube Studio's Audio Library ("Attribution not required" only;
YouTube says these are not claimed by Content ID) or Pixabay, then records each one here. The editor uses only
tracks listed in `library/music.json`, mixed under the voice.

    python -I tools/music.py add TRACK.mp3 --source-url URL --title T --artist A --mood calm [--provider youtube]
    python -I tools/music.py list [--mood calm]
    python -I tools/music.py mix VOICE.wav TRACK_ID OUT.wav [--under 20] [--report qa/music.json]

`mix` loops or trims the track to the voice, fades it in and out, sets it `--under` dB below the voice's loudness
(the brand sheet's ~20 dB), adds it to the voice and brings the sum back to -14 LUFS. The report records the track,
its licence and the measured gap; QA 18 reads it. Media files are not in git; `music.json` is.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_master  # noqa: E402

LIBRARY = Path(__file__).resolve().parents[1] / "library"
MOODS = ("calm", "warm", "hopeful", "curious", "upbeat", "tense", "serious")
LICENCES = {"pixabay": "Pixabay Content License (https://pixabay.com/service/license-summary/)",
            "youtube": ("YouTube Audio Library, attribution not required (https://www.youtube.com/audiolibrary): "
                        "for videos we create, monetisable on YouTube; never shared as a standalone file"),
            "epidemic": "Epidemic Sound subscription (ADR-0025)",
            "artlist": "Artlist subscription (ADR-0025)"}
UNDER_DB = 20.0          # music this far below the voice's integrated loudness (02_brand_sheet.md)
UNDER_TOLERANCE = 2.0    # QA 18 pass band around the requested gap
FADE_S = 1.0


class MusicError(Exception):
    """A track that cannot be added or mixed."""


def index_path(lib: Path) -> Path:
    return lib / "music.json"


def load(lib: Path = LIBRARY) -> list[dict]:
    p = index_path(lib)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []


def find(track_id: str, lib: Path = LIBRARY) -> dict:
    for t in load(lib):
        if t["id"] == track_id:
            return t
    raise MusicError(f"{track_id!r} is not in {index_path(lib)}: only listed, licensed tracks may be used")


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return round(float(out), 2)


def add(src: Path, source_url: str, title: str, artist: str, mood: str, provider: str = "pixabay",
        lib: Path = LIBRARY) -> dict:
    """Copy a hand-downloaded track into library/music/ and record its source and licence."""
    if mood not in MOODS:
        raise MusicError(f"mood must be one of {MOODS}")
    if provider not in LICENCES:
        raise MusicError(f"provider must be one of {sorted(LICENCES)}")
    if not source_url.startswith("https://"):
        raise MusicError("source_url must be the track's https page, the proof of where it came from")
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    tracks = load(lib)
    if any(t["sha256"] == digest for t in tracks):
        raise MusicError("this file is already in the library")
    track_id = f"{provider}-{digest[:10]}"
    dest = lib / "music" / f"{track_id}{src.suffix.lower()}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    entry = {"id": track_id, "path": dest.relative_to(lib).as_posix(), "title": title.strip(), "artist": artist.strip(),
             "mood": mood, "provider": provider, "source_url": source_url, "licence": LICENCES[provider],
             "duration_s": duration(dest), "sha256": digest, "added": date.today().isoformat()}
    index_path(lib).write_text(json.dumps(tracks + [entry], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


def mix(voice: Path, track_id: str, out: Path, under_db: float = UNDER_DB, lib: Path = LIBRARY) -> dict:
    """Voice + the track `under_db` below it, faded, looped or trimmed to the voice, summed back to -14 LUFS."""
    track = find(track_id, lib)
    media = lib / track["path"]
    if not media.is_file():
        raise MusicError(f"{media} is missing (the library index lists it): download it again or pick another")
    length = duration(voice)
    voice_lufs = audio_master.measure(voice)["lufs"]
    music_lufs = audio_master.measure(media)["lufs"]
    gain = (voice_lufs - under_db) - music_lufs
    fade_out = max(0.0, length - FADE_S)
    graph = (f"[1:a]aloop=loop=-1:size=2e9,atrim=0:{length},afade=t=in:d={FADE_S},afade=t=out:st={fade_out}:d={FADE_S},"
             f"volume={gain:.2f}dB,aformat=sample_rates=48000:channel_layouts=stereo[m];"
             f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo[v];"
             f"[v][m]amix=inputs=2:normalize=0:duration=first,"
             f"loudnorm=I={audio_master.TARGET_LUFS}:TP=-3:LRA=11,alimiter=limit=0.66:level=disabled[o]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(voice), "-i", str(media), "-filter_complex", graph,
                    "-map", "[o]", "-ar", "48000", "-c:a", "pcm_s24le", str(out)], check=True)
    music_only = out.with_name(out.stem + ".music_level.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(media), "-af",
                    f"aloop=loop=-1:size=2e9,atrim=0:{length},volume={gain:.2f}dB", str(music_only)], check=True)
    gap = round(voice_lufs - audio_master.measure(music_only)["lufs"], 1)
    music_only.unlink(missing_ok=True)
    after = audio_master.measure(out)
    return {"track": {k: track[k] for k in ("id", "title", "artist", "provider", "source_url", "licence")},
            "voice": str(voice), "output": str(out), "requested_under_db": under_db, "measured_under_db": gap,
            # the music fills the pauses by design: the room check stays on the voice (QA 13a), not on the mix
            "after": after, "failed": [f for f in audio_master.checks(after) if "pauses" not in f]
            + ([f"music is {gap} dB under the voice, not {under_db} +/- {UNDER_TOLERANCE}"]
               if abs(gap - under_db) > UNDER_TOLERANCE else [])}


def style_sound(style_text: str) -> tuple[list[str] | None, bool | None]:
    """The style header's sound settings (ADR-0028): `music:` a list of moods or `none`, `sfx:` true or false.
    (None, None) when the style does not set them."""
    m = re.match(r"^---\n(.*?)\n---", style_text.replace("\r\n", "\n"), re.S)
    try:
        head = (yaml.safe_load(m.group(1)) or {}) if m else {}
    except yaml.YAMLError:
        head = {}
    raw = head.get("music") if isinstance(head, dict) else None
    moods = None
    if isinstance(raw, str):
        moods = [] if raw.strip().lower() in ("none", "no", "off", "") else [raw.strip().lower()]
    elif isinstance(raw, list):
        moods = [str(x).strip().lower() for x in raw if str(x).strip().lower() in MOODS]
    elif raw is False:
        moods = []
    sfx = head.get("sfx") if isinstance(head, dict) else None
    return moods, (sfx if isinstance(sfx, bool) else None)


def qa_row(job: Path, lib: Path = LIBRARY) -> tuple[bool | None, str]:
    """QA 18: music follows the style's `music:` setting; a bed needs its mix report, a listed licensed track and the
    right level. When the style asks for a mood the library has no track for, no music is right."""
    report = job / "qa" / "music.json"
    style = job / "input" / "style.md"
    moods, _ = style_sound(style.read_text(encoding="utf-8")) if style.is_file() else (None, None)
    if not report.is_file():
        if moods:
            fits = [t["id"] for t in load(lib) if t.get("mood") in moods]
            if fits:
                return False, (f"the style asks for music ({', '.join(moods)}) and the library has {len(fits)} "
                               f"fitting track(s), but there is no qa/music.json: run tools/music.py mix")
            return True, f"no music: the library has no licensed {'/'.join(moods)} track yet"
        return True, "no music bed" + (" (the style has music: none)" if moods == [] else "")
    if moods == []:
        return False, "the style has music: none but the short has a music bed"
    r = json.loads(report.read_text(encoding="utf-8"))
    try:
        find(r["track"]["id"], lib)
    except (MusicError, KeyError) as exc:
        return False, str(exc)
    gap, want = r.get("measured_under_db"), r.get("requested_under_db", UNDER_DB)
    ok = isinstance(gap, (int, float)) and abs(gap - want) <= UNDER_TOLERANCE
    return ok, (f"{r['track']['id']} '{r['track'].get('title')}' ({r['track'].get('licence')}), "
                f"{gap} dB under the voice (target {want} +/- {UNDER_TOLERANCE})")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Licensed music bed (ADR-0025).")
    sub = p.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("add")
    a_.add_argument("src", type=Path)
    for name in ("--source-url", "--title", "--artist", "--mood"):
        a_.add_argument(name, required=True)
    a_.add_argument("--provider", default="pixabay", choices=sorted(LICENCES))
    ls = sub.add_parser("list")
    ls.add_argument("--mood", choices=MOODS)
    m = sub.add_parser("mix")
    m.add_argument("voice", type=Path)
    m.add_argument("track_id")
    m.add_argument("out", type=Path)
    m.add_argument("--under", type=float, default=UNDER_DB)
    m.add_argument("--report", type=Path)
    a = p.parse_args(argv)
    try:
        if a.cmd == "add":
            print(json.dumps(add(a.src, a.source_url, a.title, a.artist, a.mood, a.provider), indent=1))
            return 0
        if a.cmd == "list":
            tracks = [t for t in load() if not a.mood or t["mood"] == a.mood]
            for t in tracks:
                print(f"{t['id']}  {t['mood']:8} {t['duration_s']:6.1f}s  {t['title']} - {t['artist']}")
            print(f"{len(tracks)} track(s)" if tracks else "no tracks: use no music (ADR-0025)")
            return 0
        result = mix(a.voice, a.track_id, a.out, a.under)
    except MusicError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"music {result['measured_under_db']} dB under the voice; mix {result['after']['lufs']} LUFS")
    for f in result["failed"]:
        print(f"CHECK FAILED: {f}")
    return 3 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
