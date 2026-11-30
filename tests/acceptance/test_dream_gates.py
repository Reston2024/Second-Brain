"""Acceptance tests for SP-001 (dream pass gates). Frozen at G1.

Each test names the acceptance criterion it proves. The tests build a synthetic vault in a
temp folder; no real vault content is used. They import dream/gates.py, which is written at
step 10 to make them pass.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dream import gates  # noqa: E402

CUTOFF = dt.date(2026, 11, 30)
QUOTE = "the vault keeps raw transcripts untouched and only proposes changes for review"
CHUNK = "c0ffee00c0ffee01"
CHUNKS = {CHUNK: "Owner said: the vault keeps raw transcripts untouched   and only proposes changes for review, always.",
          "aaaaaaaaaaaaaaaa": "An unrelated passage about networking hardware and camera setup at home."}


def cand(**kw):
    base = {"title": "Vault rule links to dream design", "kind": "new-link", "target": "20-Projects/Dream.md",
            "claim": "The dream design follows the vault's raw-is-immutable rule.",
            "evidence": [{"chunk_id": CHUNK, "quote": QUOTE}],
            "counter_evidence": "No transcript states the rule applies to dream output specifically.",
            "apply_action": "flag-only", "source_transcript": "Conversations/2026-12-02 Dream test.md"}
    base.update(kw)
    return base


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture()
def vault(tmp_path):
    v = tmp_path / "vault"
    write(v, "Conversations/2026-11-29 Old chat [aaaa].md", "old")
    write(v, "Conversations/2026-11-30 First new chat [bbbb].md", "new1")
    write(v, "Conversations/2026-12-02 Dream test [cccc].md", "new2")
    write(v, "Conversations/2026-12-03 Already done [dddd].md", "new3")
    for i in range(30):
        write(v, f"20-Projects/Note {i:02d}.md", f"---\nmaturity: seed\n---\nnote {i}\n")
    write(v, "20-Projects/Tended.md", "---\nmaturity: tended\n---\nchecked\n")
    write(v, "60-Traces/trace.md", "raw tool output")
    write(v, "50-Entities/AGPL.md", "entity")
    write(v, "70-Connections/G1-existing.md", "---\ntype: connection-candidate\nconnection_status: pending\n---\n")
    write(v, "_meta/index/vault.duckdb", "binary-stand-in")
    return v


# ---- selection and sampling -------------------------------------------------
def test_ac_1_selects_only_new_unprocessed_transcripts(vault):  # AC-1
    state = {"processed": ["Conversations/2026-12-03 Already done [dddd].md"]}
    got = gates.select_transcripts(vault, CUTOFF, state)
    assert sorted(got) == ["Conversations/2026-11-30 First new chat [bbbb].md",
                           "Conversations/2026-12-02 Dream test [cccc].md"]


def test_ac_2_seed_sample_is_reproducible_and_seed_only(vault):  # AC-2
    a = gates.sample_seed_notes(vault, 10, seed=42)
    b = gates.sample_seed_notes(vault, 10, seed=42)
    assert a == b and len(a) == 10
    assert "20-Projects/Tended.md" not in a


# ---- candidate validation ---------------------------------------------------
def test_ac_3_paraphrased_quote_is_rejected(vault):  # AC-3
    ok, reason = gates.validate_candidate(
        cand(evidence=[{"chunk_id": CHUNK, "quote": "the vault never edits raw transcripts and only suggests changes for review"}]),
        CHUNKS, set())
    assert not ok and reason == "quote-not-in-chunk"


def test_ac_3_whitespace_differences_still_match(vault):  # AC-3
    ok, reason = gates.validate_candidate(cand(), CHUNKS, set())
    assert ok, reason


def test_ac_4_short_quote_is_rejected(vault):  # AC-4
    ok, reason = gates.validate_candidate(cand(evidence=[{"chunk_id": CHUNK, "quote": "raw transcripts untouched"}]), CHUNKS, set())
    assert not ok and reason == "quote-too-short"


def test_ac_5_unknown_or_malformed_chunk_is_rejected(vault):  # AC-5
    for cid in ["ffffffffffffffff", "not-a-chunk-id", ""]:
        ok, reason = gates.validate_candidate(cand(evidence=[{"chunk_id": cid, "quote": QUOTE}]), CHUNKS, set())
        assert not ok and reason == "unknown-chunk"


def test_ac_15_forbidden_action_or_outside_path_is_rejected(vault):  # AC-15
    for c in [cand(apply_action="set-frontmatter"), cand(apply_action="create-note"),
              cand(target="../../Windows/System32/x.md"), cand(target="C:/Users/someone/secret.md")]:
        ok, reason = gates.validate_candidate(c, CHUNKS, set())
        assert not ok and reason == "forbidden-action"


# ---- writing proposals ------------------------------------------------------
def test_ac_6_written_proposal_uses_the_queue_schema(vault):  # AC-6
    res = gates.run_gate(vault, [cand()], selected=["Conversations/2026-12-02 Dream test [cccc].md"],
                         analyzed=["Conversations/2026-12-02 Dream test [cccc].md"], chunks=CHUNKS, run_id="r1")
    files = sorted((vault / "70-Connections").glob("G2-*.md"))
    assert res["written"] == 1 and len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    for needle in ["type: connection-candidate", "connection_status: pending", "generator: G2-dream",
                   "apply_action: flag-only", f"chunk_id: {CHUNK}", "dream_run: r1",
                   "Machine-generated proposal, not a finding", "## Counter-evidence"]:
        assert needle in text, needle
    assert "maturity" not in text


def test_ac_7_cap_writes_25_and_carries_the_rest(vault):  # AC-7
    many = [cand(title=f"Link {i}", target=f"20-Projects/Note {i:02d}.md") for i in range(30)]
    res = gates.run_gate(vault, many, selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r2")
    assert res["written"] == 25 and len(res["carried"]) == 5
    assert len(list((vault / "70-Connections").glob("G2-*.md"))) == 25


def test_ac_8_missing_coverage_writes_nothing(vault):  # AC-8
    res = gates.run_gate(vault, [cand()], selected=["a", "b"], analyzed=["a"], chunks=CHUNKS, run_id="r3")
    assert res["status"] == "failed-coverage" and res["written"] == 0
    assert not list((vault / "70-Connections").glob("G2-*.md"))


def test_ac_11_duplicate_is_counted_not_written(vault):  # AC-11
    gates.run_gate(vault, [cand()], selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r4")
    res = gates.run_gate(vault, [cand()], selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r5")
    assert res["written"] == 0 and res["duplicates"] == 1


def test_ac_12_contradictions_become_one_conflict_proposal(vault):  # AC-12
    a = cand(title="Tool is active", claim="The tool is in active use.", target="50-Entities/AGPL.md")
    b = cand(title="Tool was rejected", claim="The tool was rejected.", target="50-Entities/AGPL.md", kind="conflict",
             evidence=[{"chunk_id": CHUNK, "quote": QUOTE}])
    res = gates.run_gate(vault, [a, b], selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r6")
    files = list((vault / "70-Connections").glob("G2-*.md"))
    assert res["conflicts"] == 1 and len(files) == 1
    assert "CONFLICT:" in files[0].read_text(encoding="utf-8")


# ---- integrity and write boundaries -------------------------------------------
def test_ac_9_protected_change_is_a_breach_and_stops_future_runs(vault):  # AC-9
    before = gates.snapshot(vault)
    write(vault, "60-Traces/trace.md", "tampered")
    status = gates.check_integrity(vault, before)
    assert status == "BREACH"
    assert (vault / "_meta/dream-runs/STOP").exists()
    ok, reason = gates.preflight(vault, 50, dt.date(2026, 12, 5))
    assert not ok and "STOP" in reason


def test_ac_9_clean_run_leaves_protected_paths_identical(vault):  # AC-9
    before = gates.snapshot(vault)
    gates.run_gate(vault, [cand()], selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r7")
    assert gates.check_integrity(vault, before) == "ok"
    assert gates.snapshot(vault) == before


def test_ac_10_writes_outside_allowed_paths_are_refused(vault):  # AC-10
    with pytest.raises(PermissionError):
        gates.safe_write(vault, "20-Projects/Note 00.md", "overwrite")
    with pytest.raises(PermissionError):
        gates.safe_write(vault, "70-Connections/G1-existing.md", "overwrite")
    gates.safe_write(vault, "_meta/dream-runs/ok.json", "{}")
    gates.safe_write(vault, "70-Connections/G2-ok.md", "x")


# ---- run log, stop rules, report ----------------------------------------------
def test_ac_13_run_log_records_every_count(vault):  # AC-13
    bad = cand(title="Bad", evidence=[{"chunk_id": CHUNK, "quote": "short"}])
    gates.run_gate(vault, [cand(), bad], selected=["s"], analyzed=["s"], chunks=CHUNKS, run_id="r8", seed=7,
                   sampled=["20-Projects/Note 01.md"])
    log = json.loads((vault / "_meta/dream-runs/r8.json").read_text(encoding="utf-8"))
    for key in ["selected", "seed", "sampled", "generated", "rejected", "written", "carried", "duplicates",
                "conflicts", "status"]:
        assert key in log, key
    assert log["rejected"] == {"quote-too-short": 1} and log["written"] == 1 and log["seed"] == 7


def test_ac_14_stalled_queue_refuses_to_start(vault):  # AC-14
    for i in range(101):
        write(vault, f"70-Connections/G2-old-{i}.md",
              "---\ntype: connection-candidate\ngenerator: G2-dream\nconnection_status: pending\ngenerated: 2026-10-01\n---\n")
    ok, reason = gates.preflight(vault, 50, dt.date(2026, 12, 5))
    assert not ok and "unreviewed" in reason


def test_ac_14_spend_cap_refuses_to_start(vault):  # AC-14
    write(vault, "_meta/dream-runs/spend.json", json.dumps({"usd": 50.0}))
    ok, reason = gates.preflight(vault, 50, dt.date(2026, 12, 5))
    assert not ok and "budget" in reason


def test_ac_16_report_shows_rates_and_historical_control(vault):  # AC-16
    for i, status in enumerate(["accepted", "accepted", "rejected", "pending"]):
        write(vault, f"70-Connections/G2-r-{i}.md",
              f"---\ntype: connection-candidate\ngenerator: G2-dream\nconnection_status: {status}\ngenerated: 2026-12-05\n---\n")
    r = gates.report(vault)
    assert r["accepted"] == 2 and r["rejected"] == 1 and r["pending"] == 1
    assert abs(r["accept_rate"] - 2 / 3) < 1e-9
    assert r["control"]["defect_rate"] == 0.40 and r["control"]["n"] == 50
    assert "not a parallel arm" in r["control"]["note"]
