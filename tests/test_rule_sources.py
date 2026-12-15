"""ADR-0024: one place per rule. The limits' numbers live in training/styles/_FIXED.md (and the QA checklist, which
measures them); the files the editor reads point there instead of repeating them, so two copies cannot drift."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EDITOR_READS = ["CLAUDE.md", "training/RUNBOOK_OPEN.md", "training/02_brand_sheet.md", "training/03_craft_rules.md",
                "training/styles/explainer.md", "training/styles/open.md"]
LIMIT_NUMBERS = re.compile(r"≥ ?(54|48|72|34) ?px|y 288|288[–-]1248|120[–-]888|[−-]14 LUFS|1\.2x")


def rule_lines(rel: str) -> list[str]:
    """The file's lines up to its change log (history may quote old numbers)."""
    text = (ROOT / rel).read_text(encoding="utf-8")
    return text.split("\n## Change log")[0].splitlines()


@pytest.mark.parametrize("rel", EDITOR_READS)
def test_editor_files_point_to_the_fixed_rules_instead_of_repeating_limits(rel):
    hits = [line.strip() for line in rule_lines(rel) if LIMIT_NUMBERS.search(line)]
    assert not hits, f"{rel} repeats a limit; write it only in training/styles/_FIXED.md: {hits}"


def test_the_fixed_rules_hold_every_limit():
    text = (ROOT / "training" / "styles" / "_FIXED.md").read_text(encoding="utf-8")
    for must in ("x 120–888", "y 288–1248", "≥ 54 px", "≥ 72 px", "≥ 48 px", "≥ 34 px", "1.2x", "−14 LUFS"):
        assert must in text, must


def test_the_runbook_names_only_three_design_files_to_read_always():
    """ADR-0027: the editor reads action-script, native and review at their steps; the rest is a library."""
    text = (ROOT / "training" / "RUNBOOK_OPEN.md").read_text(encoding="utf-8")
    always = re.findall(r"^\| `([a-z-]+\.md)` \| step \d+ \(always\)", text, re.M)
    assert always == ["action-script.md", "native.md", "review.md"]
    assert "Read `design/director.md`, then" not in text            # the old read-everything list is gone
    for name in re.findall(r"`([a-z-]+\.md)`", text.split("## 2.")[0]):
        if name.startswith(("format", "motion.md", "captions", "vertical")):
            continue
        assert (ROOT / "training" / "design" / name).is_file() or name == "SKILL.md", name


def test_editor_reads_references_only_on_demand():
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "References only on demand" in text and "read only the section you need" in text
    assert "explainer-digest" not in text and "read each)" not in text
    assert not (ROOT / "training" / "styles" / "explainer-digest.md").exists()
