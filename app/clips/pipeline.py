"""Worker steps for one long video: analyze (probe -> transcript -> moments -> shortlist) and cut picked clips.

Network and Claude calls are injected (`transcribe`, `ask`) so tests run without either.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import sessionmaker

from app import jobs, sources
from app.clips import audio, finder, select
from app.clips.transcribe import GROQ_MODEL, groq_transcribe, merge_chunks, words_from_response
from app.clips.transcript import load_words, mmss, sentence_units
from app.config import Settings, _read_secret
from app.db import Source, SourceStatus, utcnow
from app.drive import DriveCancelled, DriveError, DriveFile, GoogleDrive, make_drive

Transcribe = Callable[[Path, str], dict[str, Any]]
Ask = Callable[[Settings, str], Awaitable[dict[str, Any]]]


class PipelineError(Exception):
    pass


def _set(sessions: sessionmaker, source_id: str, **values: Any) -> bool:
    """Update the source row. False when it was deleted meanwhile (the caller stops)."""
    with sessions() as s:
        src = s.get(Source, source_id)
        if src is None:
            return False
        for k, v in values.items():
            setattr(src, k, v)
        src.updated_at = utcnow()
        s.commit()
        return True


def _alive(sessions: sessionmaker, source_id: str) -> bool:
    with sessions() as s:
        return sources.exists(s, source_id)


def download(settings: Settings, sessions: sessionmaker, source_id: str, video: Path, drive_info: dict[str, Any],
             drive: GoogleDrive | None) -> None:
    """Fetch the Drive file into input/ with live progress; stops if the video is deleted meanwhile."""
    if video.is_file():
        return
    if drive is None:
        drive = make_drive(settings)
    if drive is None:
        raise PipelineError("Drive import is not set up (GOOGLE_SERVICE_ACCOUNT_FILE)")
    f = DriveFile(**drive_info)
    last = [0.0, 0.0]  # time, percent of the last DB update

    def progress(done: int) -> None:
        pct = 100.0 * done / f.size if f.size else 0.0
        if time.time() - last[0] >= 1.0 or pct - last[1] >= 5:
            last[:] = [time.time(), pct]
            _set(sessions, source_id, progress=round(pct, 1),
                 stage=f"Downloading from Drive: {done / 1e9:.2f} of {f.size / 1e9:.2f} GB")

    _set(sessions, source_id, stage="Downloading from Drive", progress=0.0)
    drive.download(f, video, progress, keep_going=lambda: _alive(sessions, source_id))
    _set(sessions, source_id, progress=None)


def build_transcript(settings: Settings, folder: Path, video: Path, duration: float, stage: Callable[[str], None],
                     transcribe: Transcribe | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Word transcript of the whole video, saved as transcript.json (reused by Find again)."""
    cache = folder / sources.TRANSCRIPT
    if cache.is_file():
        return load_words(cache), {"cached": True}
    key = _read_secret(settings.groq_api_key_file)
    if transcribe is None:
        if not key:
            raise PipelineError("GROQ_API_KEY_FILE is not set, so the video cannot be transcribed")
        transcribe = groq_transcribe
    work = folder / "work"
    stage("Extracting the audio")
    flac = audio.extract_flac(video, work / "audio.flac")
    size = flac.stat().st_size
    bps = size / max(duration, 1.0)
    silences: list[tuple[float, float]] = []
    if size <= audio.MAX_CHUNK_BYTES:
        chunks = [audio.Chunk(0.0, duration, 0.0, duration + 1.0)]
    else:
        stage("Finding pauses to split the audio")
        silences = audio.detect_silences(flac)
        chunks = audio.plan_chunks(0.0, duration, bps, silences)
    files = _cut_chunks(flac, work, chunks, bps, silences)
    parts = []
    for n, (chunk, path) in enumerate(files, 1):
        stage(f"Transcribing part {n} of {len(files)}")
        parts.append((chunk, words_from_response(transcribe(path, key or ""))))
    words = merge_chunks(parts)
    if not words:
        raise PipelineError("the transcript is empty: no speech found")
    info = {"model": GROQ_MODEL, "audio_bytes": size,
            "chunks": [{"start": c.start, "end": c.end, "bytes": p.stat().st_size} for c, p in files]}
    cache.write_text(json.dumps({"source": video.name, "model": GROQ_MODEL, "duration": duration, **info,
                                 "words": words}, ensure_ascii=False), encoding="utf-8")
    for _, p in files:
        if p != flac:
            p.unlink(missing_ok=True)
    flac.unlink(missing_ok=True)
    return words, info


def _cut_chunks(flac: Path, work: Path, chunks: list[audio.Chunk], bps: float,
                silences: list[tuple[float, float]], depth: int = 0) -> list[tuple[audio.Chunk, Path]]:
    if len(chunks) == 1 and depth == 0:
        return [(chunks[0], flac)]
    out = []
    for chunk in chunks:
        path = work / f"chunk_{chunk.start:08.2f}.flac"
        audio.cut_audio(flac, path, chunk.start, chunk.end)
        if path.stat().st_size > audio.MAX_CHUNK_BYTES and depth < 3:
            # Denser speech than average: split this piece again at an earlier pause.
            path.unlink()
            smaller = audio.TARGET_CHUNK_BYTES // (2 ** (depth + 1))
            sub = audio.plan_chunks(chunk.start, chunk.end, bps, silences, smaller)
            sub = [audio.Chunk(c.start, c.end, max(c.keep_start, chunk.keep_start), min(c.keep_end, chunk.keep_end))
                   for c in sub]
            out += _cut_chunks(flac, work, sub, bps, silences, depth + 1)
        else:
            out.append((chunk, path))
    return out


async def analyze(settings: Settings, sessions: sessionmaker, source_id: str, *, transcribe: Transcribe | None = None,
                  ask: Ask | None = None, drive: GoogleDrive | None = None) -> None:
    started = time.time()

    def stage(text: str) -> None:
        if not _set(sessions, source_id, stage=text):
            raise DriveCancelled()  # deleted while we worked: stop here

    folder = sources.source_dir(settings, source_id)
    with sessions() as s:
        src = s.get(Source, source_id)
        if src is None:  # deleted before the worker got to it
            shutil.rmtree(folder, ignore_errors=True)
            return
        video = sources.input_video(settings, src)
        finder_mode, target, requested = src.finder, src.target_seconds, src.requested
        kept = [c for c in sources.get_clips(src) if c.get("state") != "suggested"]
        info = json.loads(src.info_json) if src.info_json else {}
    try:
        if not video.is_file():
            if not info.get("drive"):
                raise PipelineError("the video file is missing and there is no Drive link to fetch it again")
            await asyncio.to_thread(download, settings, sessions, source_id, video, info["drive"], drive)
        stage("Reading the video")
        meta = await asyncio.to_thread(audio.probe, video)
        if not meta["has_audio"]:
            raise PipelineError("the video has no audio track")
        _set(sessions, source_id, duration_s=meta["duration"], width=meta["width"], height=meta["height"])
        if finder_mode == sources.SINGLE:
            await asyncio.to_thread(send_single, settings, sessions, source_id, video, meta, info)
            return
        try:
            words, t_info = await asyncio.to_thread(build_transcript, settings, folder, video, meta["duration"],
                                                    stage, transcribe)
            info["transcript"] = {**info.get("transcript", {}), **t_info}
        except Exception as exc:
            if finder_mode == "ai":
                raise
            words, info["transcript_error"] = [], str(exc)  # manual picking still works without a transcript

        runs = int(info.get("runs", 0)) + 1
        info["runs"] = runs
        if finder_mode == "manual":
            clips, message = kept, ("Add your clips: type a start and end, or click sentences in the transcript."
                                    + ("" if words else " (No transcript, so cuts use your exact times.)"))
        else:
            stage("AI is reading the transcript and picking moments")
            units = sentence_units(words)
            reply = await (ask or finder.ask_claude)(settings, finder.build_prompt(units, target, meta["duration"]))
            moments = finder.moments_from(reply.get("structured"), reply["text"])
            candidates, dropped = select.build_candidates(moments, units, words, target)
            found, message = select.choose(candidates, requested, target)
            for c in found:
                c["id"] = f"r{runs}-{c['id']}"
                c["state"] = "suggested"
            clips = sorted(kept + found, key=lambda c: c["start"])
            info["finder"] = {"proposed": len(moments), "dropped": dropped, "cost_usd": reply.get("cost_usd")}
        info["analyze_seconds"] = round(time.time() - started, 1)
        _set(sessions, source_id, status=SourceStatus.READY, stage=None, message=message, error=None,
             clips_json=json.dumps(clips, ensure_ascii=False), info_json=json.dumps(info, ensure_ascii=False))
    except DriveCancelled:
        pass
    except Exception as exc:
        known = isinstance(exc, (DriveError, PipelineError, jobs.JobError))
        _set(sessions, source_id, status=SourceStatus.FAILED, stage=None, progress=None,
             error=(str(exc) if known else f"{type(exc).__name__}: {exc}")[:1000],
             info_json=json.dumps(info, ensure_ascii=False))
    finally:
        if not _alive(sessions, source_id):
            shutil.rmtree(folder, ignore_errors=True)  # deleted while we worked: remove what we wrote


def send_single(settings: Settings, sessions: sessionmaker, source_id: str, video: Path, meta: dict[str, Any],
                info: dict[str, Any]) -> None:
    """"One clip" from Drive: check the length, then queue one edit job with the downloaded file."""
    if meta["duration"] > settings.max_single_clip_seconds:
        raise PipelineError(f"this video is {meta['duration'] / 60:.1f} min long; "
                            "use 'Long video → many shorts' for long videos")
    opts = info.get("single") or {}
    with sessions() as s:
        src = s.get(Source, source_id)
        job = jobs.create(s, settings, video, opts.get("style", "auto"), opts.get("mode", "test"),
                          opts.get("notes", ""), model=opts.get("model"), speed=opts.get("speed"),
                          workspace=src.workspace if src else None)
    video.unlink(missing_ok=True)  # the job folder has its own copy
    clip = {"id": "single", "origin": "drive", "start": 0.0, "end": meta["duration"], "duration": meta["duration"],
            "title": "", "text": "", "state": "queued", "job_id": job.id}
    _set(sessions, source_id, status=SourceStatus.READY, stage=None, progress=None, error=None,
         message="Sent to the editor as one short.", clips_json=json.dumps([clip]))


def clip_notes(src_name: str, clip: dict[str, Any]) -> str:
    lines = [f"Cut from the long video {src_name}, {mmss(clip['start'])}-{mmss(clip['end'])} "
             f"({clip['origin']} pick{', times edited by a person' if clip.get('edited') else ''})."]
    if clip.get("title"):
        lines.append(f"Working title: {clip['title']}")
    if clip.get("hook"):
        lines.append(f"Hook as said: \"{clip['hook']}\"")
    if clip.get("claims"):
        lines.append("Check these claims before posting: " + "; ".join(clip["claims"]))
    if clip.get("notes"):
        lines.append(clip["notes"])
    return "\n".join(lines)


def clip_label(src_name: str, clip: dict[str, Any]) -> str:
    return f"{Path(src_name).stem} {mmss(clip['start'])} {clip.get('title') or ''}".strip()[:255]


def cut_requested(settings: Settings, sessions: sessionmaker, source_id: str, *,
                  drive: GoogleDrive | None = None) -> None:
    """Cut each clip marked to_cut and queue one edit job per clip. A failed clip does not stop the others.
    If the raw video was cleaned up (ADR-0009), it is downloaded from Drive again first."""
    with sessions() as s:
        src = s.get(Source, source_id)
        clips, video, name = sources.get_clips(src), sources.input_video(settings, src), src.file_name
        target = src.target_seconds
        workspace = src.workspace
        info = json.loads(src.info_json) if src.info_json else {}
    words = sources.words_for(settings, source_id)
    todo = [c for c in clips if c.get("state") == "to_cut"]
    if todo and not video.is_file():
        try:
            if not info.get("drive"):
                raise PipelineError("the video file is gone and there is no Drive link to fetch it again")
            download(settings, sessions, source_id, video, info["drive"], drive)
        except DriveCancelled:
            return  # deleted while downloading
        except (DriveError, PipelineError) as exc:
            for clip in todo:
                clip.update(state="failed", error=f"could not fetch the video again: {exc}"[:500])
            _set(sessions, source_id, status=SourceStatus.READY, stage=None, progress=None,
                 clips_json=json.dumps(clips, ensure_ascii=False), error=f"could not fetch the video again: {exc}")
            return
    for n, clip in enumerate(todo, 1):
        _set(sessions, source_id, stage=f"Cutting clip {n} of {len(todo)}")
        d = sources.source_dir(settings, source_id) / "clips" / clip["id"]
        try:
            # Copy cut here (seconds, no CPU load on the small server); the worker makes the exact cut (ADR-0020).
            out = d / "clip.mp4"
            trim = audio.copy_cut(video, out, clip["start"], clip["end"])
            (d / audio.TRIM_FILE).write_text(json.dumps(trim), encoding="utf-8")
            clip_words = [{"w": w["w"], "s": round(w["s"] - clip["start"], 3), "e": round(w["e"] - clip["start"], 3)}
                          for w in select.words_between(words, clip["start"], clip["end"])]
            (d / "words.json").write_text(json.dumps({"words": clip_words}, indent=1), encoding="utf-8")
            meta = {k: clip.get(k) for k in ("id", "origin", "title", "hook", "why", "score", "claims")}
            meta.update(source=name, src_start=clip["start"], src_end=clip["end"], duration=clip["duration"],
                        word_count=len(clip_words), transcript_model=f"groq {GROQ_MODEL} (long-video pass)")
            (d / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
            with sessions() as s:
                job = jobs.create(s, settings, out, clip["style"], clip.get("mode", "test"), clip_notes(name, clip),
                                  target=f"~{target} s (this cut is {clip['duration']:.1f} s)",
                                  clip_name=clip_label(name, clip), model=clip.get("model"), workspace=workspace,
                                  speed=clip.get("speed"))
            out.unlink(missing_ok=True)  # the job folder has its own copy (with trim.json)
            (d / audio.TRIM_FILE).unlink(missing_ok=True)
            clip.update(state="queued", job_id=job.id, error=None)
        except Exception as exc:
            clip.update(state="failed", error=f"{type(exc).__name__}: {exc}"[:500])
        _set(sessions, source_id, clips_json=json.dumps(clips, ensure_ascii=False))
    failed = sum(1 for c in todo if c["state"] == "failed")
    _set(sessions, source_id, status=SourceStatus.READY, stage=None,
         error=f"{failed} clip(s) could not be cut; see each clip" if failed else None)
