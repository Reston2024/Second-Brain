"""Security re-review on 16f103e. Written before the fixes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dream import chunks, gates  # noqa: E402


# SR-1 (must-fix): tilde fences, Dataview inline fields and tags stay plain text
@pytest.mark.parametrize("evil", ["~~~dataviewjs", "x ~~~ y", "(connection_status:: accepted) x",
                                  "status:: accepted", "see #tag here"])
def test_inert_neutralises_more_syntax(evil):
    out = gates.inert(evil)
    assert "~~~" not in out and "::" not in out
    assert not out.startswith("~")
    assert not __import__("re").search(r"(?<!\\)#tag", out)  # escaped \#tag is plain text in Obsidian


def test_tilde_fence_cannot_swallow_evidence():
    note = gates.render_note({"title": "t", "kind": "correction", "target": "20-Projects/N.md",
                              "claim": "~~~dataviewjs", "evidence": [{"chunk_id": "a1b2c3d4e5f60718",
                                                                      "quote": "q" * 45}],
                              "counter_evidence": "~~~", "apply_action": "flag-only"}, "2026-12-07")
    assert "~~~" not in note


# SR-6: the index fallback may only supply transcript text
def test_index_rows_limited_to_transcripts():
    rows = [("a", "Conversations/2026-01-01 X.md", "ok"), ("b", "20-Projects/Note.md", "derived"),
            ("c", "Conversations/sub/x.md", "nested"), ("d", None, "none")]
    assert chunks.transcript_rows(rows) == {"a": "ok"}


# SR-5: spend/state/STOP are anchored outside the vault across runs
T = "## Human — 2026-12-02T09:00\n\nThe dream pass must keep raw transcripts untouched and only propose changes.\n"


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def one_run(tmp_path, run_id="2026-12-29"):
    v = tmp_path / "v"
    if not v.exists():
        (v / "Conversations").mkdir(parents=True)
        (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
        (v / "70-Connections").mkdir()
        (v / "_meta/dream-runs").mkdir(parents=True)
    base = tmp_path / "b"
    assert run("--run-id", run_id, "--select", vault=v, base=base).returncode == 0
    folder = v / "_meta/dream-runs" / run_id
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text("[]")
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))
    assert run("--run-id", run_id, "--usd", "2", vault=v, base=base).returncode == 0
    return v, base


def test_spend_reset_between_runs_holds(tmp_path):
    v, base = one_run(tmp_path)
    (v / "_meta/dream-runs/spend.json").write_text(json.dumps({"usd": 0, "runs": {}}))
    r = run("--run-id", "2027-01-05", "--select", vault=v, base=base)
    assert r.returncode == 1 and "changed outside a run" in r.stdout


def test_deleting_stop_does_not_clear_it(tmp_path):
    v, base = one_run(tmp_path)
    (v / "_meta/dream-runs/STOP").write_text("breach\n")
    (base / "STOP").write_text("breach\n")  # what a breach writes outside the vault
    (v / "_meta/dream-runs/STOP").unlink()
    r = run("--run-id", "2027-01-05", "--select", vault=v, base=base)
    assert r.returncode == 1 and "STOP" in r.stdout


def test_normal_second_run_is_allowed(tmp_path):
    v, base = one_run(tmp_path)
    assert run("--run-id", "2027-01-05", "--select", vault=v, base=base).returncode == 0
