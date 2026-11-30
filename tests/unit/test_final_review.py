"""Regression tests for the Tier 3 second pass (CR-*) and security review (S-*). Written before the fixes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dream import gates  # noqa: E402

T = "## Human — 2026-12-02T09:00\n\nThe dream pass must keep raw transcripts untouched and only propose changes.\n"


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def selected(tmp_path, spend=None, state=None):
    v = tmp_path / "v"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
    (v / "70-Connections").mkdir()
    (v / "_meta/dream-runs").mkdir(parents=True)
    if spend is not None:
        (v / "_meta/dream-runs/spend.json").write_text(json.dumps(spend))
    if state is not None:
        (v / "_meta/dream-runs/state.json").write_text(json.dumps(state))
    base = tmp_path / "b"
    assert run("--run-id", "2026-12-29", "--select", vault=v, base=base).returncode == 0
    folder = v / "_meta/dream-runs/2026-12-29"
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text("[]")
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))
    return v, base, folder


# S-2: spend and state live where the model can write; tampering during the run is a breach
def test_s2_spend_reset_during_run_is_a_breach(tmp_path):
    v, base, _ = selected(tmp_path, spend={"usd": 49, "runs": {}})
    (v / "_meta/dream-runs/spend.json").write_text(json.dumps({"usd": 0, "runs": {}}))
    r = run("--run-id", "2026-12-29", vault=v, base=base)
    assert r.returncode == 3 and "BREACH" in r.stdout
    assert (v / "_meta/dream-runs/STOP").exists()


def test_s2_state_edit_during_run_is_a_breach(tmp_path):
    v, base, _ = selected(tmp_path, state={"processed": []})
    (v / "_meta/dream-runs/state.json").write_text(json.dumps({"processed": ["Conversations/2026-12-09 Y.md"]}))
    assert run("--run-id", "2026-12-29", vault=v, base=base).returncode == 3


def test_s2_budget_rechecked_at_finalize(tmp_path):
    v, base, _ = selected(tmp_path, spend={"usd": 49.5, "runs": {}})
    r = run("--run-id", "2026-12-29", "--usd", "1", vault=v, base=base)
    assert r.returncode == 0  # this run may finish; it pushes spend to 50.5
    v2 = v  # the next run must not start
    r2 = run("--run-id", "2026-12-30", "--select", vault=v2, base=base)
    assert r2.returncode == 1 and "budget cap" in r2.stdout


# CR-1 / CR-2: malformed model output is a hold with a run record, never a traceback
@pytest.mark.parametrize("name,content", [
    ("candidates.json", None),
    ("analyzed.json", "not json"),
    ("analyzed.json", "[[1]]"),
    ("candidates.json", json.dumps([{"source_transcript": ["a"], "evidence": [{"chunk_id": ["x"]}]}])),
])
def test_cr_malformed_model_output_holds(tmp_path, name, content):
    v, base, folder = selected(tmp_path)
    if content is None:
        (folder / name).unlink()
    else:
        (folder / name).write_text(content)
    r = run("--run-id", "2026-12-29", vault=v, base=base)
    assert "Traceback" not in r.stderr, r.stderr
    assert r.returncode in (0, 1)
    assert (v / "_meta/dream-runs/2026-12-29-hold.json").exists() or (v / "_meta/dream-runs/2026-12-29.json").exists()
    assert not (v / "_meta/dream-runs/state.json").exists() or r.returncode == 0


# CR-7: only top-level G2-*.md queue files are excluded from the integrity snapshot
def test_cr7_nested_g2_paths_are_still_protected(tmp_path):
    (tmp_path / "70-Connections/G2-x").mkdir(parents=True)
    (tmp_path / "70-Connections/G2-x/y.md").write_text("hidden")
    (tmp_path / "70-Connections/G2-top.md").write_text("card")
    snap = gates.snapshot(tmp_path)
    assert "70-Connections/G2-x/y.md" in snap
    assert "70-Connections/G2-top.md" not in snap


# S-3: code-bearing vault paths are hash-checked too
@pytest.mark.parametrize("rel", [".obsidian/plugins/dataview/data.json", ".obsidian/snippets/x.css",
                                 "_meta/tools/build_index.py"])
def test_s3_code_paths_in_snapshot(tmp_path, rel):
    p = tmp_path / rel
    p.parent.mkdir(parents=True)
    p.write_text("x")
    assert rel in gates.snapshot(tmp_path)


def test_s3_obsidian_workspace_is_not_hashed(tmp_path):
    p = tmp_path / ".obsidian/workspace.json"
    p.parent.mkdir(parents=True)
    p.write_text("{}")
    assert ".obsidian/workspace.json" not in gates.snapshot(tmp_path)


# S-4: a breach after cards were written lists them for review
def test_s4_breach_lists_written_cards(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "dream"))
    from dream import run as runmod
    (tmp_path / "_meta/dream-runs").mkdir(parents=True)
    log = {"run_id": "2026-12-29", "selected": [], "generated": 1, "written": 1, "duplicates": 0,
           "written_files": ["70-Connections/G2-2026-12-29-a.md"]}
    assert runmod._breach(tmp_path, "2026-12-29", log, 0) == 3
    q = json.loads((tmp_path / "_meta/dream-runs/2026-12-29-quarantine.json").read_text())
    assert q["review_or_delete"] == ["70-Connections/G2-2026-12-29-a.md"]
