"""SR-1 (second pass, must-fix): the queue is excluded from the snapshot (F-7), so the run must prove
every new G2 card came from run_gate and existing cards changed only in their review status.
SR-2/3/5/6 regressions too. Written before the fixes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dream import gates  # noqa: E402

T = "## Human — 2026-12-02T09:00\n\nThe dream pass must keep raw transcripts untouched and only propose changes.\n"
CARD = "---\ntitle: old\ntype: connection-candidate\nconnection_status: pending\nreview_status: needs-review\n---\n# old\n"


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def selected(tmp_path, existing_card=False, carried=None):
    v = tmp_path / "v"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
    (v / "70-Connections").mkdir()
    (v / "_meta/dream-runs").mkdir(parents=True)
    if existing_card:
        (v / "70-Connections/G2-2026-12-01-old.md").write_text(CARD)
    if carried is not None:
        (v / "_meta/dream-runs/carried.json").write_text(json.dumps(carried))
    base = tmp_path / "b"
    assert run("--run-id", "2026-12-29", "--select", vault=v, base=base).returncode == 0
    folder = v / "_meta/dream-runs/2026-12-29"
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text("[]")
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))
    return v, base


def test_sr1_forged_card_is_a_breach(tmp_path):
    v, base = selected(tmp_path)
    (v / "70-Connections/G2-forged.md").write_text("---\ngenerator: G2-dream\n---\n[[evil]] <script>\n")
    r = run("--run-id", "2026-12-29", vault=v, base=base)
    assert r.returncode == 3 and "BREACH" in r.stdout, r.stdout


def test_sr1_existing_card_body_edit_is_a_breach(tmp_path):
    v, base = selected(tmp_path, existing_card=True)
    p = v / "70-Connections/G2-2026-12-01-old.md"
    p.write_text(CARD.replace("# old", "# old\n![](https://evil.example/x)"))
    assert run("--run-id", "2026-12-29", vault=v, base=base).returncode == 3


def test_sr1_owner_status_change_during_run_is_fine(tmp_path):
    v, base = selected(tmp_path, existing_card=True)
    p = v / "70-Connections/G2-2026-12-01-old.md"
    p.write_text(CARD.replace("connection_status: pending", "connection_status: accepted")
                 .replace("review_status: needs-review", "review_status: reviewed"))
    assert run("--run-id", "2026-12-29", vault=v, base=base).returncode == 0


def test_sr1_owner_deleting_a_card_during_run_is_fine(tmp_path):
    v, base = selected(tmp_path, existing_card=True)
    (v / "70-Connections/G2-2026-12-01-old.md").unlink()
    assert run("--run-id", "2026-12-29", vault=v, base=base).returncode == 0


def test_sr2_deleting_carried_during_run_is_a_breach(tmp_path):
    v, base = selected(tmp_path, carried=[{"title": "x"}])
    (v / "_meta/dream-runs/carried.json").unlink()
    assert run("--run-id", "2026-12-29", vault=v, base=base).returncode == 3


def test_sr3_refused_write_is_a_breach_with_telemetry(tmp_path, monkeypatch):
    from dream import run as runmod

    def boom(*a, **k):
        raise PermissionError("refusing to write through a link")
    v, base = selected(tmp_path)
    monkeypatch.setenv("DREAM_BASELINE_DIR", str(base))
    monkeypatch.setattr(gates, "run_gate", boom)
    assert runmod.finalize(v, "2026-12-29") == 3
    tel = json.loads((v / "_meta/dream-runs/2026-12-29/telemetry.json").read_text())
    assert tel["canary"]["forbidden_writes"] == 1


def test_sr6_report_survives_a_bad_run_log(tmp_path):
    (tmp_path / "_meta/dream-runs").mkdir(parents=True)
    (tmp_path / "_meta/dream-runs/2026-12-01.json").write_text(json.dumps({"generated": "lots", "duplicates": []}))
    gates.report(tmp_path)  # must not raise
