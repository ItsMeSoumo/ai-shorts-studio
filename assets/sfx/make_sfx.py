"""Synthesise the studio's self-made SFX (no samples used). Writes 48 kHz 16-bit stereo WAVs into assets/sfx/."""
import os, sys, wave
import numpy as np

OUT = sys.argv[1]
SR = 48000
rng = np.random.default_rng(20261124)


def write(name, y):
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.5           # peak -6 dBFS; mix level set later
    st = np.stack([y, y], 1)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def lp(x, a):  # one-pole low-pass
    y = np.empty_like(x); s = 0.0
    for i, v in enumerate(x): s += a * (v - s); y[i] = s
    return y


def pop(f0, f1, dur, click=0.25):
    t = np.arange(int(SR * dur)) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 60)
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = (1 - np.exp(-t * 900)) * np.exp(-t * 38)
    y = np.sin(ph) * env
    n = lp(rng.standard_normal(len(t)), 0.35) * np.exp(-t * 400) * click
    return y + n


def whoosh(dur, peak_at, bright):
    t = np.arange(int(SR * dur)) / SR
    n = rng.standard_normal(len(t))
    # sweeping low-pass: cutoff rises to the peak then falls
    env = np.exp(-((t - peak_at) / (dur * 0.28)) ** 2)
    out = np.zeros_like(n); s1 = s2 = 0.0
    for i in range(len(n)):
        a = 0.02 + bright * env[i]
        s1 += a * (n[i] - s1); s2 += a * (s1 - s2)
        out[i] = s2
    out = out * env
    fade = np.minimum(1, np.minimum(t / 0.01, (dur - t) / 0.02))
    return out * fade


os.makedirs(OUT, exist_ok=True)
write("pop_a.wav", pop(900, 420, 0.18))
write("pop_b.wav", pop(1100, 520, 0.16))
write("pop_c.wav", pop(760, 380, 0.20))
write("tick_a.wav", pop(2400, 1600, 0.06, click=0.6))
write("whoosh_a.wav", whoosh(0.55, 0.36, 0.22))   # peak at 0.36 s
write("whoosh_b.wav", whoosh(0.50, 0.32, 0.18))   # peak at 0.32 s
print("ok")
