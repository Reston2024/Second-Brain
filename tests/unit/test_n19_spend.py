"""N-19: spend values must be finite and non-negative, or the budget cap can be bypassed
(NaN >= cap is always False; a negative entry silently raises the cap). Written before the fix."""
from __future__ import annotations

import datetime as dt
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


def vault_with_spend(tmp_path, spend):
    v = tmp_path / "v"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
    (v / "70-Connections").mkdir()
    (v / "_meta/dream-runs").mkdir(parents=True)
    if spend is not None:
        (v / "_meta/dream-runs/spend.json").write_text(spend)
    return v


@pytest.mark.parametrize("spend", ['{"usd": NaN}', '{"usd": -1000}', '{"usd": Infinity}', '{"usd": "ten"}'])
def test_preflight_holds_on_bad_total(tmp_path, spend):
    ok, reason = gates.preflight(vault_with_spend(tmp_path, spend), 50, dt.date(2026, 12, 7))
    assert not ok and "spend" in reason


def test_preflight_allows_normal_total(tmp_path):
    ok, _ = gates.preflight(vault_with_spend(tmp_path, '{"usd": 3.5, "runs": {}}'), 50, dt.date(2026, 12, 7))
    assert ok


def run(*args, vault, base):
    env = dict(os.environ, DREAM_BASELINE_DIR=str(base))
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True, env=env)


def prepared(tmp_path, spend=None):
    v = vault_with_spend(tmp_path, spend)
    base = tmp_path / "b"
    assert run("--run-id", "2026-12-29", "--select", vault=v, base=base).returncode == 0
    folder = v / "_meta/dream-runs/2026-12-29"
    sel = json.loads((folder / "selection.json").read_text())
    (folder / "candidates.json").write_text("[]")
    (folder / "analyzed.json").write_text(json.dumps(sel["selected"]))
    return v, base


@pytest.mark.parametrize("usd", ["nan", "-5", "inf"])
def test_finalize_holds_on_bad_usd_argument(tmp_path, usd):
    v, base = prepared(tmp_path)
    r = run("--run-id", "2026-12-29", "--usd", usd, vault=v, base=base)
    assert r.returncode == 1 and "spend" in r.stdout and "Traceback" not in r.stderr
    assert not (v / "_meta/dream-runs/state.json").exists()


def test_finalize_holds_on_nan_in_runs(tmp_path):
    v, base = prepared(tmp_path, '{"usd": 1, "runs": {"old": NaN}}')
    r = run("--run-id", "2026-12-29", vault=v, base=base)
    assert r.returncode == 1 and "spend" in r.stdout
    assert not (v / "_meta/dream-runs/state.json").exists()
