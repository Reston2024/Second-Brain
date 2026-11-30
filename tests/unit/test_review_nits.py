"""Regression tests for review nits N-12 and N-13. Written before the fixes."""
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


# N-12: a corrupt spend.json is a hold before state.json changes, not a crash after it
def test_n12_bad_spend_values_hold_before_state_changes(tmp_path):
    v = tmp_path / "v"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
    (v / "70-Connections").mkdir()
    (v / "_meta/dream-runs").mkdir(parents=True)
    (v / "_meta/dream-runs/spend.json").write_text(json.dumps({"usd": 1, "runs": {"old": "lots"}}))
    base = tmp_path / "b"
    assert run("--run-id", "2026-12-29", "--select", vault=v, base=base).returncode == 0
    folder = v / "_meta/dream-runs/2026-12-29"
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text("[]")
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))
    r = run("--run-id", "2026-12-29", vault=v, base=base)
    assert r.returncode == 1 and "spend" in r.stdout and "Traceback" not in r.stderr
    assert not (v / "_meta/dream-runs/state.json").exists()


# N-13: a failed write leaves no temp file behind
def test_n13_failed_replace_leaves_no_temp_file(tmp_path, monkeypatch):
    v = tmp_path / "v"
    (v / "_meta/dream-runs").mkdir(parents=True)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(gates.os, "replace", boom)
    with pytest.raises(OSError):
        gates.safe_write(v, "_meta/dream-runs/x.json", "{}")
    assert not list((v / "_meta/dream-runs").glob(".*.tmp"))
