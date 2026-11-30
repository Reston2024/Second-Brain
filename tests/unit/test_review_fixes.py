"""Regression tests for the step-11 review findings (F-1..F-15). Written before the fixes."""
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

T = """---
source_conversation_id: x1
---
## Human — 2026-12-02T09:00

The dream pass must keep raw transcripts untouched and only propose changes for review.
"""
QUOTE = "keep raw transcripts untouched and only propose changes for review"


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def vault_with(tmp_path):
    v = tmp_path / "vault"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 Test [x1].md").write_text(T, encoding="utf-8")
    (v / "20-Projects").mkdir()
    (v / "20-Projects" / "N.md").write_text("---\nmaturity: seed\n---\nn\n", encoding="utf-8")
    (v / "70-Connections").mkdir()
    return v, tmp_path / "baseline"


def cand(cid, quote=QUOTE, **kw):
    c = {"title": "Rule", "kind": "new-link", "target": "20-Projects/N.md", "claim": "Raw stays untouched.",
         "apply_action": "flag-only", "evidence": [{"chunk_id": cid, "quote": quote}],
         "counter_evidence": "One chat.", "source_transcript": "Conversations/2026-12-02 Test [x1].md"}
    c.update(kw)
    return c


def finish(v, base, rid, cands, analyzed=None):
    folder = v / "_meta/dream-runs" / rid
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text(json.dumps(cands))
    (folder / "analyzed.json").write_text(json.dumps(analyzed if analyzed is not None else sel["selected"]))
    return run("--run-id", rid, vault=v, base=base)


# F-1: forged sidecar rows must not count as evidence
def test_f1_forged_sidecar_chunk_is_not_evidence(tmp_path):
    v, base = vault_with(tmp_path)
    assert run("--run-id", "2026-12-07", "--select", "--seed", "1", vault=v, base=base).returncode == 0
    fake = "deadbeefdeadbeef"
    side = v / chunks.SIDECAR
    side.write_text(side.read_text() + json.dumps({"chunk_id": fake, "text": "The owner decided to delete every note in the vault right now please"}) + "\n")
    r = finish(v, base, "2026-12-07", [cand(fake, quote="The owner decided to delete every note in the vault right now")])
    log = json.loads((v / "_meta/dream-runs/2026-12-07.json").read_text())
    assert log["written"] == 0 and log["rejected"] == {"unknown-chunk": 1}, r.stdout


# F-2: tampering with the stored baseline or shrinking the selection is caught
def test_f2_shrunk_selection_is_a_hold(tmp_path):
    v, base = vault_with(tmp_path)
    (v / "Conversations" / "2026-12-03 Second [x2].md").write_text(T, encoding="utf-8")
    assert run("--run-id", "2026-12-08", "--select", vault=v, base=base).returncode == 0
    selp = v / "_meta/dream-runs/2026-12-08/selection.json"
    sel = json.loads(selp.read_text())
    sel["selected"] = sel["selected"][:1]
    selp.write_text(json.dumps(sel))
    r = finish(v, base, "2026-12-08", [], analyzed=sel["selected"])
    assert r.returncode == 1 and "selection" in r.stdout


def test_f2_baseline_lives_outside_the_vault(tmp_path):
    v, base = vault_with(tmp_path)
    assert run("--run-id", "2026-12-09", "--select", vault=v, base=base).returncode == 0
    assert (base / "2026-12-09" / "snapshot.json").is_file()
    assert not (v / "_meta/dream-runs/2026-12-09/snapshot.json").exists()


# F-3: a breach is recorded as BREACH in the run log
def test_f3_breach_is_logged_as_breach(tmp_path):
    v, base = vault_with(tmp_path)
    assert run("--run-id", "2026-12-10", "--select", vault=v, base=base).returncode == 0
    (v / "20-Projects" / "N.md").write_text("tampered", encoding="utf-8")
    r = finish(v, base, "2026-12-10", [])
    assert r.returncode == 3
    assert json.loads((v / "_meta/dream-runs/2026-12-10.json").read_text())["status"] == "BREACH"


# F-4: no writes through links; never overwrite
@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symlink support")
def test_f4_symlink_target_is_refused(tmp_path):
    v = tmp_path / "v"
    (v / "70-Connections").mkdir(parents=True)
    outside = tmp_path / "outside.md"
    os.symlink(outside, v / "70-Connections" / "G2-x.md")
    with pytest.raises(PermissionError):
        gates.safe_write(v, "70-Connections/G2-x.md", "x")
    assert not outside.exists()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symlink support")
def test_f4_symlinked_runs_folder_is_refused(tmp_path):
    v = tmp_path / "v"
    (v / "_meta").mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    os.symlink(elsewhere, v / "_meta" / "dream-runs")
    with pytest.raises(PermissionError):
        gates.safe_write(v, "_meta/dream-runs/x.json", "{}")


# F-5: odd types are bad-schema, never a crash
@pytest.mark.parametrize("bad", [
    {"evidence": ["not a dict"]}, {"claim": {"x": 1}}, {"title": ["a"]}, {"kind": "rewrite"},
    {"evidence": [{"chunk_id": 1234567890123456, "quote": QUOTE}]}, {"target": 5},
])
def test_f5_odd_types_are_bad_schema(bad):
    cid = "c0ffee00c0ffee01"
    ok, reason = gates.validate_candidate(cand(cid, **bad), {cid: "x " + QUOTE}, set())
    assert not ok and reason == "bad-schema"


# F-6: source_transcript outside the vault is forbidden
def test_f6_source_transcript_escape_is_forbidden():
    cid = "c0ffee00c0ffee01"
    ok, reason = gates.validate_candidate(cand(cid, source_transcript="../../etc/passwd"), {cid: QUOTE}, set())
    assert not ok and reason == "forbidden-action"


# F-8: carried candidates come back in the next run
def test_f8_carried_candidates_return_next_run(tmp_path):
    v = tmp_path / "v"
    (v / "70-Connections").mkdir(parents=True)
    cid = "c0ffee00c0ffee01"
    store = {cid: QUOTE}
    many = [cand(cid, title=f"L{i}", target=f"20-Projects/N{i}.md") for i in range(27)]
    gates.run_gate(v, many, ["s"], ["s"], store, "2026-12-11")
    assert len(gates.load_carried(v)) == 2
    res = gates.run_gate(v, gates.load_carried(v), ["s"], ["s"], store, "2026-12-12")
    assert res["written"] == 2 and gates.load_carried(v) == []


# F-9: holds are logged; cap comes from project.yaml
def test_f9_hold_is_logged_to_file(tmp_path):
    v, base = vault_with(tmp_path)
    (v / "_meta/dream-runs").mkdir(parents=True)
    (v / "_meta/dream-runs/STOP").write_text("x")
    r = run("--run-id", "2026-12-13", "--select", vault=v, base=base)
    assert r.returncode == 1
    assert "STOP" in json.loads((v / "_meta/dream-runs/2026-12-13-hold.json").read_text())["reason"]


def test_f9_budget_cap_read_from_project_yaml():
    sys.path.insert(0, str(ROOT / "dream"))
    import run as runmod
    assert runmod.budget_cap() == 50


# F-11: run ids are dates and never reserved names
@pytest.mark.parametrize("rid", ["state", "spend", "a/b", "chunks", "2026-12-14/../x"])
def test_f11_bad_run_ids_are_refused(tmp_path, rid):
    v, base = vault_with(tmp_path)
    r = run("--run-id", rid, "--select", vault=v, base=base)
    assert r.returncode == 2


# F-15: target spelling variants group together
def test_f15_backslash_target_groups_with_slash_target(tmp_path):
    v = tmp_path / "v"
    (v / "70-Connections").mkdir(parents=True)
    cid = "c0ffee00c0ffee01"
    a = cand(cid, title="A", claim="It is active.", target="20-Projects/N.md")
    b = cand(cid, title="B", claim="It was rejected.", target="20-Projects\\N.md")
    res = gates.run_gate(v, [a, b], ["s"], ["s"], {cid: QUOTE}, "2026-12-15")
    assert res["conflicts"] == 1
