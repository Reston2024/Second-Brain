"""Regression tests for review round 3 (N-7, N-8, N-9, N-10). Written before the fixes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dream import chunks, gates  # noqa: E402

T = """---
source_conversation_id: x1
---
## Human — 2026-12-02T09:00

The dream pass must keep raw transcripts untouched and only propose changes for review.
"""
Q = "keep raw transcripts untouched and only propose changes for review"


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def setup(tmp_path):
    v = tmp_path / "vault"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 Test [x1].md").write_text(T, encoding="utf-8")
    (v / "20-Projects").mkdir()
    (v / "20-Projects" / "N.md").write_text("---\nmaturity: seed\n---\nn\n", encoding="utf-8")
    (v / "70-Connections").mkdir()
    return v, tmp_path / "baseline"


def prepare(v, rid, cands):
    folder = v / "_meta/dream-runs" / rid
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text(json.dumps(cands))
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))


def cand(cid, **kw):
    c = {"title": "X", "kind": "new-link", "target": "20-Projects/N.md", "claim": "c", "apply_action": "flag-only",
         "evidence": [{"chunk_id": cid, "quote": Q}], "counter_evidence": "ce"}
    c.update(kw)
    return c


# N-7: finalize must honour STOP even if the tampering was reverted
def test_n7_finalize_refuses_while_stop_present(tmp_path):
    v, base = setup(tmp_path)
    assert run("--run-id", "2026-12-25", "--select", vault=v, base=base).returncode == 0
    note = v / "20-Projects" / "N.md"
    original = note.read_text()
    note.write_text("tampered", encoding="utf-8")
    prepare(v, "2026-12-25", [])
    assert run("--run-id", "2026-12-25", vault=v, base=base).returncode == 3
    note.write_text(original, encoding="utf-8")  # revert, then try again
    cid = chunks.chunk_file(v, "Conversations/2026-12-02 Test [x1].md")[0]["chunk_id"]
    prepare(v, "2026-12-25", [cand(cid)])
    r = run("--run-id", "2026-12-25", vault=v, base=base)
    assert r.returncode == 1 and "STOP" in r.stdout
    assert not list((v / "70-Connections").glob("G2-*.md"))


# N-8: spend.json in the documented shape keeps its total and does not crash
def test_n8_spend_keeps_hand_recorded_total(tmp_path):
    v, base = setup(tmp_path)
    (v / "_meta/dream-runs").mkdir(parents=True)
    (v / "_meta/dream-runs/spend.json").write_text(json.dumps({"usd": 10.0}))
    assert run("--run-id", "2026-12-26", "--select", vault=v, base=base).returncode == 0
    prepare(v, "2026-12-26", [])
    r = run("--run-id", "2026-12-26", "--usd", "2.5", vault=v, base=base)
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads((v / "_meta/dream-runs/spend.json").read_text())["usd"] == 12.5


# N-9: a carried candidate without source_transcript still finds its post-cutoff chunk
def test_n9_carried_candidate_without_source_is_grounded(tmp_path):
    v, base = setup(tmp_path)
    cid = chunks.chunk_file(v, "Conversations/2026-12-02 Test [x1].md")[0]["chunk_id"]
    (v / "_meta/dream-runs").mkdir(parents=True)
    (v / "_meta/dream-runs/state.json").write_text(json.dumps({"processed": ["Conversations/2026-12-02 Test [x1].md"]}))
    (v / "_meta/dream-runs/carried.json").write_text(json.dumps([cand(cid)]))
    (v / "Conversations" / "2026-12-03 Next [x2].md").write_text(T.replace("x1", "x2"), encoding="utf-8")
    assert run("--run-id", "2026-12-27", "--select", vault=v, base=base).returncode == 0
    prepare(v, "2026-12-27", [])
    assert run("--run-id", "2026-12-27", vault=v, base=base).returncode == 0
    assert json.loads((v / "_meta/dream-runs/2026-12-27.json").read_text())["written"] == 1


# N-10: a finished run id cannot be reused
def test_n10_finished_run_id_cannot_be_reused(tmp_path):
    v, base = setup(tmp_path)
    assert run("--run-id", "2026-12-28", "--select", vault=v, base=base).returncode == 0
    prepare(v, "2026-12-28", [])
    assert run("--run-id", "2026-12-28", vault=v, base=base).returncode == 0
    r = run("--run-id", "2026-12-28", "--select", vault=v, base=base)
    assert r.returncode == 1 and "already" in r.stdout


def test_n10_leftover_temp_file_is_a_permission_error(tmp_path):
    v = tmp_path / "v"
    (v / "_meta/dream-runs").mkdir(parents=True)
    (v / "_meta/dream-runs" / f".x.json.{os.getpid()}.tmp").write_text("stale")
    gates.safe_write(v, "_meta/dream-runs/x.json", "{}")  # must not raise FileExistsError
    assert (v / "_meta/dream-runs/x.json").read_text() == "{}"
