"""Frame `open` (ADR-0015): a hand-written HyperFrames project is shipped with its media and refused when unsafe."""
import json
from pathlib import Path

import pytest

from app.gfx import tokens
from app.gfx.compose import compose
from app.gfx.plan import Plan, PlanError

REPO = Path(__file__).resolve().parent.parent

INDEX = """<!doctype html><html><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script>
<style>@font-face{font-family:"Inter";src:url("assets/fonts/Inter.ttf")} #main{background:#F2F1EA}</style></head>
<body><div id="main" data-composition-id="main" data-start="0" data-duration="DUR" data-width="1080"
 data-height="1920" data-fps="30">
<video id="v1" class="clip" src="assets/presenter.webm" data-start="0" data-duration="DUR" muted playsinline></video>
<video id="b1" class="clip" src="assets/broll.mp4" data-start="1" data-duration="1" muted playsinline></video>
<audio id="a1" class="clip" src="assets/voice.wav" data-start="0" data-duration="DUR"></audio>
<div id="s1" data-composition-id="s1" data-composition-src="compositions/s1.html" data-start="0"
 data-duration="DUR" data-width="1080" data-height="1920"></div>
</div>
<script>(function(){ var tl=gsap.timeline({paused:true}); window.__timelines=window.__timelines||{};
window.__timelines["main"]=tl; })();</script></body></html>"""

SCENE = """<template><style>#root{position:absolute;inset:0} .t{font-size:72px}</style>
<div id="root" data-composition-id="s1" data-width="1080" data-height="1920"><div class="t">What do you need</div>
<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><use href="#x"/></svg></div>
<script>(function(){ var tl=gsap.timeline({paused:true});
tl.fromTo(".t",{opacity:0},{opacity:1,duration:0.13},0); window.__timelines['s1']=tl; })();</script></template>"""


def make_job(tmp: Path, index: str = INDEX, scene: str = SCENE, duration: float = 4.0) -> Path:
    (tmp / "work" / "open" / "compositions").mkdir(parents=True)
    for name in ("presenter.webm", "voice.wav", "broll.mp4"):
        (tmp / "work" / name).write_bytes(b"\x00" * 8)
    (tmp / "work" / "words.json").write_text('{"words": []}', encoding="utf-8")
    (tmp / "work" / "open" / "index.html").write_text(index.replace("DUR", str(duration)), encoding="utf-8")
    (tmp / "work" / "open" / "compositions" / "s1.html").write_text(scene, encoding="utf-8")
    (tmp / "gsap.min.js").write_text("/* gsap */", encoding="utf-8")
    return tmp


def plan(**over) -> Plan:
    base = {"style": "explainer", "frame": "open", "duration": 4.0, "words": "work/words.json",
            "media": {"presenter": "work/presenter.webm", "voice": "work/voice.wav"},
            "open": {"dir": "work/open", "assets": {"assets/broll.mp4": "work/broll.mp4"}}}
    return Plan.model_validate({**base, **over})


def run(job: Path, p: Plan | None = None) -> dict:
    return compose(p or plan(), job, job / "gfx", studio_root=REPO, gsap_js=job / "gsap.min.js")


def test_a_valid_hand_written_project_is_shipped_with_its_media(tmp_path):
    job = make_job(tmp_path)
    manifest = run(job)
    gfx = job / "gfx"
    for f in ("index.html", "compositions/s1.html", "assets/presenter.webm", "assets/voice.wav", "assets/broll.mp4",
              tokens.FONT_PROJECT_PATH, tokens.SERIF_PROJECT_PATH, "assets/gsap.min.js", "compose.json"):
        assert (gfx / f).is_file(), f
    assert manifest["frame"] == "open" and manifest["scenes"] == ["compositions/s1.html"]
    assert manifest["effects"] == ["open"]
    assert json.loads((gfx / "compose.json").read_text(encoding="utf-8"))["duration"] == 4.0


@pytest.mark.parametrize("over, msg", [
    ({"frame": "letterbox"}, "Input should be 'open'"),                      # the block frames are gone (ADR-0015)
    ({"beats": [{"block": "detail-chips", "at": 1}]}, "Extra inputs are not permitted"),
    ({"duration": 4.01}, "whole number of frames"),
])
def test_plan_rules(over, msg):
    with pytest.raises(ValueError, match=msg):
        plan(**over)


@pytest.mark.parametrize("bad, msg", [
    ('<img src="https://example.com/a.png">', "remote reference"),
    ('<img src="//cdn.example.com/a.png">', "remote reference"),
    ("<style>@import 'x.css';</style>", "remote reference"),
    ('<script src="assets/other.js"></script>', "external script"),
    ('<iframe src="compositions/s1.html"></iframe>', "<iframe> is not allowed"),
    ("<script>fetch('x')</script>", r"fetch\(\.\.\.\) is not allowed"),
    ("<script>var f = new Function('a')</script>", r"Function\(\.\.\.\) is not allowed"),
    ('<img src="assets/missing.png">', "references assets/missing.png"),
    ('<img src="../secret.png">', "leaves the project"),
])
def test_unsafe_or_broken_pages_are_refused(tmp_path, bad, msg):
    job = make_job(tmp_path, scene=SCENE.replace("</template>", bad + "</template>"))
    with pytest.raises(PlanError, match=msg):
        run(job)


@pytest.mark.parametrize("change, msg", [
    (lambda s: s.replace('data-width="1080"\n data-height', 'data-width="720"\n data-height', 1), "data-width=1080"),
    (lambda s: s.replace('window.__timelines["main"]=tl;', ""), r'__timelines\["main"\]'),
    (lambda s: s.replace('data-composition-id="main"', 'data-composition-id="root"'), 'data-composition-id="main"'),
])
def test_index_rules(tmp_path, change, msg):
    job = make_job(tmp_path, index=change(INDEX))
    with pytest.raises(PlanError, match=msg):
        run(job)


def test_duration_must_match_the_plan(tmp_path):
    job = make_job(tmp_path, duration=5.0)
    with pytest.raises(PlanError, match="data-duration is 5.0, the plan says 4.0"):
        run(job)


def test_scene_must_match_its_host(tmp_path):
    job = make_job(tmp_path, scene=SCENE.replace('data-composition-id="s1"', 'data-composition-id="s2"'))
    with pytest.raises(PlanError, match='data-composition-id="s1"'):
        run(job)
    job2 = make_job(tmp_path / "b", scene=SCENE.replace("window.__timelines['s1']=tl;", ""))
    with pytest.raises(PlanError, match=r'__timelines\["s1"\]'):
        run(job2)


def test_media_goes_through_open_assets(tmp_path):
    job = make_job(tmp_path)
    (job / "work" / "open" / "clip.mp4").write_bytes(b"x")
    with pytest.raises(PlanError, match="file type .mp4 is not allowed"):
        run(job)
    (job / "work" / "open" / "clip.mp4").unlink()
    (job / "work" / "open" / "assets").mkdir()
    (job / "work" / "open" / "assets" / "gsap.min.js").write_text("x", encoding="utf-8")
    with pytest.raises(PlanError, match="reserved name"):
        run(job)


@pytest.mark.parametrize("assets, msg", [
    ({"media/broll.mp4": "work/broll.mp4"}, "must be under assets/"),
    ({"assets/broll.mp4": "work/nope.mp4"}, "not found"),
    ({"assets/broll.mp4": "../outside.mp4"}, "must be inside"),
    ({"assets/voice.wav": "work/broll.mp4"}, "reserved name"),
])
def test_open_assets_rules(tmp_path, assets, msg):
    job = make_job(tmp_path)
    with pytest.raises(PlanError, match=msg):
        run(job, plan(open={"dir": "work/open", "assets": assets}))
