"""Offline tests for the ratio keyer. The ffmpeg round trip runs only when ffmpeg is installed."""
import json
import shutil
import subprocess

import keyer as ky
import numpy as np
import pytest
from PIL import Image, ImageChops, ImageFilter

BACKDROP = (30, 102, 78)     # dark teal-green, as measured on the first clip (craft rules)
SHADOW = (30, 70, 62)        # blue-green shadow side: k ~0.10, g - r 40
SKIN = (196, 146, 118)
GLASSES = (52, 96, 98)       # teal frames: k <= 0, must stay opaque
FULL = ky.KeySettings(crop=None)


def solid(colour, w=64, h=48):
    return np.full((h, w, 3), colour, dtype=np.uint8)


def centre_alpha(colour, s=FULL):
    return int(ky.key_frame(solid(colour), s)[24, 32, 3])


def test_backdrop_and_shadow_are_clear():
    assert centre_alpha(BACKDROP) == 0
    assert centre_alpha(SHADOW) == 0


def test_skin_and_teal_glasses_stay_opaque():
    assert centre_alpha(SKIN) == 255
    assert centre_alpha(GLASSES) == 255


def test_despill_never_leaves_green_above_red_and_blue():
    rng = np.random.default_rng(1)
    img = rng.integers(0, 256, (48, 64, 3), dtype=np.uint8)
    out = ky.key_frame(img, FULL)
    assert (out[..., 1] <= np.maximum(out[..., 0], out[..., 2])).all()
    assert (out[..., 0] == img[..., 0]).all() and (out[..., 2] == img[..., 2]).all()


def test_erode_drops_small_specks():
    img = solid(BACKDROP)
    img[20:22, 30:32] = SKIN                      # 2x2 speck of "subject" in the backdrop
    assert ky.key_frame(img, FULL)[..., 3].max() < 40
    img[10:40, 10:40] = SKIN                      # a real subject survives
    assert ky.key_frame(img, FULL)[25, 25, 3] == 255


def test_crop_and_output_shape():
    s = ky.KeySettings(crop=(8, 4, 40, 36))
    out = ky.key_frame(solid(SKIN), s)
    assert out.shape == (32, 32, 4) and out.dtype == np.uint8
    with pytest.raises(ValueError, match="outside"):
        ky.key_frame(solid(SKIN, w=20, h=20), s)


@pytest.mark.parametrize("bad", [dict(lo=0.1, hi=0.05), dict(gr_opaque=40, gr_clear=30),
                                 dict(erode_lo=200, erode_hi=100), dict(crop=(10, 0, 5, 5))])
def test_bad_settings_are_rejected(bad):
    with pytest.raises(ValueError):
        ky.KeySettings(**bad)


def test_settings_file_overrides_defaults(tmp_path):
    p = tmp_path / "key.json"
    p.write_text(json.dumps({"lo": 0.03, "hi": 0.09, "crop": [0, 0, 100, 100], "gr_opaque": None}), "utf-8")
    s = ky.KeySettings.load(p)
    assert (s.lo, s.hi, s.crop, s.gr_opaque, s.feather) == (0.03, 0.09, (0, 0, 100, 100), None, 1.2)
    p.write_text(json.dumps({"loo": 1}), "utf-8")
    with pytest.raises(ValueError, match="unknown"):
        ky.KeySettings.load(p)


def reference_key(im: Image.Image) -> Image.Image:
    """The Pillow-only keyer an agent wrote on the first Lightsail job (crop off), kept here as the quality bar."""
    # Its ImageMath expression, written per pixel so the test does not depend on ImageMath's version quirks.
    lo, hi = 0.035, 0.085
    r, g, b = im.split()
    m = ImageChops.lighter(r, b)
    ratio = [int(min(max(255.0 - (gv - mv - lo * (gv + 8.0)) * 255.0 / ((hi - lo) * (gv + 8.0)), 0.0), 255.0))
             for gv, mv in zip(g.getdata(), m.getdata(), strict=True)]
    a = Image.new("L", im.size)
    a.putdata(ratio)
    gr = ImageChops.subtract(g, r)
    a_gr = gr.point(lambda v: 255 if v <= 24 else (0 if v >= 38 else int(255 - (v - 24) * 255 / 14)))
    a = ImageChops.lighter(a, a_gr)
    lut = [0 if v < 170 else (255 if v > 235 else int((v - 170) * 255 / 65)) for v in range(256)]
    a = a.filter(ImageFilter.BoxBlur(2)).point(lut).filter(ImageFilter.GaussianBlur(1.2))
    return Image.merge("RGBA", (r, ImageChops.darker(g, m), b, a))


def test_matches_the_reference_keyer():
    # A synthetic "presenter": skin and glasses on the backdrop, a shadow band, and noisy edges.
    rng = np.random.default_rng(7)
    img = solid(BACKDROP, 160, 120).astype(np.int16)
    img[:, :40] = SHADOW
    img[30:110, 50:120] = SKIN
    img[50:58, 60:110] = GLASSES
    img += rng.integers(-12, 13, img.shape, dtype=np.int16)
    img = np.clip(img, 0, 255).astype(np.uint8)

    ours = ky.key_frame(img, FULL).astype(np.int16)
    ref = np.asarray(reference_key(Image.fromarray(img, "RGB"))).astype(np.int16)
    assert (ours[..., :3] == ref[..., :3]).all()
    diff = np.abs(ours[..., 3] - ref[..., 3])
    assert diff.max() <= 3, f"alpha differs by up to {diff.max()}"


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")
def test_video_round_trip(tmp_path):
    src = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x1E664E:s=64x48:r=30:d=0.5",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    s = ky.KeySettings(crop=(0, 0, 32, 32))
    n = ky.run_video(src, tmp_path / "key.webm", s, workers=2, log=lambda *_: None)
    assert n == 15
    assert ky.probe(tmp_path / "key.webm")[:2] == (32, 32)
    stills = ky.run_test(src, tmp_path / "stills", ["0.2"], s)
    alpha = np.asarray(Image.open(tmp_path / "stills" / "alpha_0.2.png"))
    assert stills[0].exists() and alpha.max() == 0
