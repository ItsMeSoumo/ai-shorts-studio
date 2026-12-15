"""Voice master for a short: clean, level and check the voice in one tested step (ADR-0012).

One tool instead of a voice chain written per job. Why it is built this way (2026-11-28, job 20261128-111916):
  - the source voice was quiet (-36 LUFS) but clean (pauses at about -60 dBFS);
  - the agent's own chain used two low-threshold compressors with make-up gain plus +10 dB before loudnorm, which pulled
    the pauses up by ~29 dB (to about -31 dBFS): the room became audible behind every word;
  - measured on that voice: denoise alone gains only ~4 dB. What keeps the room down is (1) compressing only the loud
    peaks, never the quiet parts, and (2) a gentle downward expander in the pauses. Result: -14.2 LUFS with pauses
    at about -56 dBFS, 25 dB quieter than the agent's chain, same loudness.

Every threshold follows the measured input (noise floor and loudness), never a fixed level.
Since 2026-12-02 the voice is first cleaned with RNNoise (`denoise`), mixed 85 % with the original: on a -36.5 LUFS
source the pauses went from -46.5 dBFS (fail) to -54.1 dBFS at the same loudness. Fully wet (100 %) reached -59.5 but
Soumodeep heard it as slightly robotic; 85 % kept the voice natural. The rest of the chain follows the cleaned floor.

  python -I tools/audio_master.py run VOICE.wav OUT.wav [--report REPORT.json] [--channels 2]
  python -I tools/audio_master.py measure AUDIO                                     (prints JSON)
Exit code 0: all checks pass. 3: OUT.wav is written but a check failed (see the report). 2: bad input.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 16000
WINDOW = 0.05              # pause level is measured on 50 ms windows
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.0
WAV_PEAK_MAX = -3.0        # dBTP on the WAV; the AAC encode adds ~0.5 dB and the MP4 must stay <= -1.5 (QA #2)
PAUSE_MAX = -50.0          # dBFS of the quiet 10 % of windows in the final voice
PRE_LUFS = -24.0           # the input is first brought here, so the fixed chain below sees a known level
GATE_ABOVE_FLOOR = 12.0    # the expander opens this far above the measured noise floor
COMP_ABOVE_PRE = 2.0       # the compressor starts just above the speech level: it only touches the peaks
# RNNoise speech model (assets/models/rnnoise/LICENCES.md), applied first by `denoise`.
RNNOISE_MODEL = Path(__file__).resolve().parents[1] / "assets" / "models" / "rnnoise" / "sh.rnnn"
RNNOISE_MIX = 0.85         # share of the denoised signal; 1.0 sounded slightly robotic to Soumodeep (2026-12-02)


def load_mono(path: Path, sr: int = SR) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def window_db(x: np.ndarray, sr: int = SR, window: float = WINDOW) -> np.ndarray:
    hop = int(sr * window)
    n = len(x) // hop
    if n < 20:
        raise ValueError("audio is too short to measure (under 1 s)")
    db = 20 * np.log10(np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))
    return db[db > -100]   # digital silence (padding) is not the room


def pause_level(db: np.ndarray) -> float:
    """Level of the quiet 10 % of windows: the room in the pauses."""
    return float(np.percentile(db, 10))


def ebur128(path: Path) -> dict:
    """Integrated loudness and true peak, from ffmpeg's ebur128 summary."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    summary = err[err.rfind("Summary:"):]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    if not lufs or not peak:
        raise RuntimeError(f"could not read ebur128 output for {path}")
    return {"lufs": float(lufs.group(1)), "true_peak": float(peak.group(1).replace("-inf", "-200"))}


def measure(path: Path) -> dict:
    db = window_db(load_mono(path))
    return {**ebur128(path), "pause_db": round(pause_level(db), 1), "speech_db": round(float(np.percentile(db, 75)), 1)}


def pre_chain(input_lufs: float, floor_db: float) -> str:
    """Clean, level to PRE_LUFS, expand the pauses, compress only the peaks. Thresholds follow the measured input."""
    gain = PRE_LUFS - input_lufs
    nf = min(-20.0, max(-80.0, floor_db))
    gate_db = floor_db + gain + GATE_ABOVE_FLOOR
    return ",".join([
        "highpass=f=80",
        f"afftdn=nr=12:nf={nf:.1f}:tn=1",
        f"volume={gain:.2f}dB",
        f"agate=threshold={10 ** (gate_db / 20):.6f}:ratio=3:range=0.18:attack=5:release=250:knee=4",
        f"acompressor=threshold={PRE_LUFS + COMP_ABOVE_PRE:.1f}dB:ratio=6:attack=1:release=60:makeup=1",
    ])


def loudnorm_args(measured: dict) -> str:
    return (f"loudnorm=I={TARGET_LUFS}:TP=-3:LRA=11:measured_I={measured['input_i']}:"
            f"measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}:"
            f"measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:linear=true")


def checks(out: dict) -> list[str]:
    failed = []
    if abs(out["lufs"] - TARGET_LUFS) > LUFS_TOLERANCE:
        failed.append(f"loudness {out['lufs']} LUFS is outside {TARGET_LUFS} +/- {LUFS_TOLERANCE}")
    if out["true_peak"] > WAV_PEAK_MAX:
        failed.append(f"true peak {out['true_peak']} dBTP is above {WAV_PEAK_MAX} (the MP4 would pass -1.5)")
    if out["pause_db"] > PAUSE_MAX:
        failed.append(f"pauses at {out['pause_db']} dBFS are above {PAUSE_MAX}: the room is audible")
    return failed


def denoise(src: Path, out: Path, model: Path | None = RNNOISE_MODEL) -> Path:
    """Speech denoise with RNNoise before mastering (2026-12-02): a quiet source (-36 to -40 LUFS) needs +22-26 dB,
    which lifts the room with it; FFT denoise gains ~4 dB, RNNoise at RNNOISE_MIX ~8 dB on the same voice (~13 dB
    fully wet, which sounded robotic). Without the model file the source is used as it is."""
    if model is None or not model.is_file():
        return src
    # Run in the model's folder and name the model by file name: a full path inside a filter option needs two levels
    # of escaping (drive letters on Windows), a bare name needs none.
    out = out.resolve()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src.resolve()),
                    "-af", f"arnndn=m={model.name}:mix={RNNOISE_MIX}", "-c:a", "pcm_s24le", str(out)],
                   check=True, cwd=model.parent)
    return out


def master(src: Path, out: Path, channels: int = 2, model: Path | None = RNNOISE_MODEL) -> dict:
    """Denoise, then master. RNNoise can also take away sound it does not hear as speech (a tone, a very soft
    voice); if the denoised result fails a check, master again without it and keep whichever fails fewer checks."""
    result = _master_once(src, out, channels, model)
    if result["failed"] and result["denoise"] is not None:
        plain_out = out.with_name(out.stem + ".plain.wav")
        plain = _master_once(src, plain_out, channels, None)
        if len(plain["failed"]) < len(result["failed"]):
            plain_out.replace(out)
            plain["output"] = str(out)
            plain["denoise_dropped"] = f"RNNoise result failed: {'; '.join(result['failed'])}"
            return plain
        plain_out.unlink(missing_ok=True)
    return result


def _master_once(src: Path, out: Path, channels: int, model: Path | None) -> dict:
    before = measure(src)
    clean = denoise(src, out.with_name(out.stem + ".denoised.wav"), model)
    level = measure(clean) if clean != src else before          # the chain follows the cleaned floor
    pre = pre_chain(level["lufs"], level["pause_db"])
    first = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(clean), "-af",
                            pre + f",loudnorm=I={TARGET_LUFS}:TP=-3:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    measured = json.loads(re.findall(r"\{[^{}]*\}", first.stderr)[-1])
    graph = f"{pre},{loudnorm_args(measured)},alimiter=limit=0.66:attack=1:release=50:level=disabled"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clean), "-af", graph, "-ar", "48000",
                    "-ac", str(channels), "-c:a", "pcm_s24le", str(out)], check=True)
    if clean != src:
        clean.unlink(missing_ok=True)
    after = measure(out)
    return {"input": str(src), "output": str(out), "before": before, "after": after, "graph": graph,
            "denoise": {"model": model.name, "after_denoise": level} if clean != src else None,
            "pauses_lowered_db": round(before["pause_db"] + (TARGET_LUFS - before["lufs"]) - after["pause_db"], 1),
            "failed": checks(after)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Clean, level and check a short's voice (ADR-0012).")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="master VOICE into OUT and check it")
    r.add_argument("src", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--report", type=Path)
    r.add_argument("--channels", type=int, default=2, choices=[1, 2])
    m = sub.add_parser("measure", help="print loudness, true peak and pause level")
    m.add_argument("src", type=Path)
    a = p.parse_args(argv)
    if not a.src.is_file():
        print(f"no such file: {a.src}", file=sys.stderr)
        return 2
    if a.cmd == "measure":
        print(json.dumps(measure(a.src), indent=2))
        return 0
    result = master(a.src, a.out, a.channels)
    text = json.dumps(result, indent=2)
    if a.report:
        a.report.write_text(text, encoding="utf-8")
    b, f = result["before"], result["after"]
    print(f"before: {b['lufs']} LUFS, peak {b['true_peak']}, pauses {b['pause_db']} dBFS")
    print(f"after:  {f['lufs']} LUFS, peak {f['true_peak']}, pauses {f['pause_db']} dBFS "
          f"({result['pauses_lowered_db']} dB below a plain gain)")
    for msg in result["failed"]:
        print(f"CHECK FAILED: {msg}")
    print("OK" if not result["failed"] else "NOT OK: fix the input or ask a human; do not hand-tune a new chain")
    return 3 if result["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
