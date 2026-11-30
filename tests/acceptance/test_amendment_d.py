"""Acceptance tests for SP-001 amendment D (AC-17 to AC-21). Frozen at G1.

The model step is replaced by a fake `claude` executable so the driver, its flags and the
outbox boundary can be tested without a model. Synthetic vault only.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dream import weekly  # noqa: E402

T = "## Human — 2026-12-02T09:00\n\nThe dream pass must keep raw transcripts untouched and only propose changes.\n"
CARD = ("---\ntitle: old\ntype: connection-candidate\nconnection_status: pending\nevidence:\n- chunk_id: a1b2c3d4e5f60718\n"
        "  quote: some quote text that is long enough to count here\ntags:\n- connection-candidate\n- g2\n"
        "review_status: needs-review\n---\n# old\n\nbody text\n")

FAKE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
if "--version" in args:
    print(os.environ.get("FAKE_VERSION", "2.1.300 (Claude Code)")); sys.exit(0)
Path(os.environ["FAKE_ARGV"]).write_text(json.dumps(args))
out = Path.cwd()
mode = os.environ.get("FAKE_MODE", "ok")
sel = json.loads((out / "selection.json").read_text())
(out / "candidates.json").write_text("[]")
(out / "analyzed.json").write_text(json.dumps(sel["selected"]))
vault = Path(os.environ["FAKE_VAULT"])
if mode == "extra":
    (out / "notes.md").write_text("```dataviewjs\n```")
if mode == "forge":
    (vault / "70-Connections" / "G2-forged.md").write_text("---\ngenerator: G2-dream\n---\nforged\n")
if mode == "reformat":
    p = vault / "70-Connections" / "G2-2026-12-01-old.md"
    p.write_text(p.read_text().replace("connection_status: pending", "connection_status: accepted")
                 .replace("- chunk_id", "  - chunk_id").replace("  quote:", "    quote:")
                 .replace("- connection-candidate", "  - connection-candidate").replace("- g2", "  - g2"))
if mode == "body":
    p = vault / "70-Connections" / "G2-2026-12-01-old.md"
    p.write_text(p.read_text().replace("body text", "![](https://evil.example/x)"))
cost = {"ok": 0.12, "nocost": None, "nan": float("nan")}.get(mode, 0.12)
res = {"type": "result", "is_error": False}
if cost is not None:
    res["total_cost_usd"] = cost
print(json.dumps(res))
'''


@pytest.fixture()
def env(tmp_path, monkeypatch):
    v = tmp_path / "vault"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 T [x].md").write_text(T, encoding="utf-8")
    (v / "70-Connections").mkdir()
    (v / "_meta/dream-runs").mkdir(parents=True)
    fake = tmp_path / "bin" / "claude"
    fake.parent.mkdir()
    fake.write_text(FAKE)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    e = dict(os.environ, DREAM_BASELINE_DIR=str(tmp_path / "base"), DREAM_OUTBOX_DIR=str(tmp_path / "outbox"),
             FAKE_VAULT=str(v), FAKE_ARGV=str(tmp_path / "argv.json"))
    return {"vault": v, "tmp": tmp_path, "fake": fake, "env": e}


def drive(ctx, mode="ok", run_id="2026-12-29", **extra_env):
    e = dict(ctx["env"], FAKE_MODE=mode, **extra_env)
    return subprocess.run([sys.executable, str(ROOT / "dream" / "weekly.py"), "--vault", str(ctx["vault"]),
                           "--run-id", run_id, "--claude", str(ctx["fake"])], capture_output=True, text=True, env=e)


def runs(ctx):
    return ctx["vault"] / "_meta/dream-runs"


# ---- AC-17: one restricted claude -p call, driven in order --------------------------------
def test_ac_17_model_command_is_restricted(tmp_path):
    vault, outbox, settings = tmp_path / "v", tmp_path / "o", tmp_path / "s.json"
    cmd = weekly.model_command(str(vault), str(outbox), str(settings), 12.5, claude="claude")
    joined = " ".join(cmd)
    for flag in ["-p", "--restricted", "--strict-mcp-config", "--no-session-persistence"]:
        assert flag in cmd
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"
    assert cmd[cmd.index("--permission-prompts") + 1] == "none"
    assert cmd[cmd.index("--tools") + 1] == "Read,Glob,Grep,Write,Edit,Agent"
    denied = cmd[cmd.index("--disallowedTools") + 1]
    for tool in ["Bash", "PowerShell", "WebFetch", "WebSearch", "NotebookEdit", "mcp__*"]:
        assert tool in denied
    assert cmd[cmd.index("--settings") + 1] == str(settings)
    assert float(cmd[cmd.index("--max-budget-usd") + 1]) == 12.5
    assert "--mcp-config" not in cmd and "dangerously" not in joined and "bypassPermissions" not in joined


def test_ac_17_settings_allow_outbox_edits_only(tmp_path):
    vault, outbox = tmp_path / "v", tmp_path / "o"
    s = weekly.permission_settings(str(vault), str(outbox))
    allow, deny = s["permissions"]["allow"], s["permissions"]["deny"]
    assert f"Edit({weekly.rule_path(str(outbox))}/**)" in allow
    assert not any(r.startswith("Edit(") and "outbox" not in r and r != f"Edit({weekly.rule_path(str(outbox))}/**)"
                   for r in allow)
    assert f"Edit({weekly.rule_path(str(vault))}/**)" in deny
    assert "Bash" in deny and "mcp__*" in deny


def test_ac_17_windows_paths_become_absolute_rules():
    assert weekly.rule_path("C:\\Users\\someone\\Vault") == "//c/Users/someone/Vault"
    assert weekly.rule_path("/home/someone/vault") == "//home/someone/vault"


def test_ac_17_driver_runs_select_model_finalize(env):
    r = drive(env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (runs(env) / "2026-12-29.json").exists()
    argv = json.loads((env["tmp"] / "argv.json").read_text())
    assert "--restricted" in argv
    assert json.loads((runs(env) / "state.json").read_text())["processed"] == ["Conversations/2026-12-02 T [x].md"]


# ---- AC-18: refuse unsafe locations and old Claude Code ------------------------------------
def test_ac_18_outbox_inside_vault_refused(env):
    r = drive(env, DREAM_OUTBOX_DIR=str(env["vault"] / "_meta" / "outbox"))
    assert r.returncode == 1 and "inside the vault" in r.stdout
    assert not (env["tmp"] / "argv.json").exists()


def test_ac_18_baseline_inside_vault_refused(env):
    r = drive(env, DREAM_BASELINE_DIR=str(env["vault"] / "base"))
    assert r.returncode == 1 and "inside the vault" in r.stdout


def test_ac_18_old_claude_code_refused(env):
    r = drive(env, FAKE_VERSION="2.1.100 (Claude Code)")
    assert r.returncode == 1 and "Claude Code" in r.stdout
    assert not (env["tmp"] / "argv.json").exists()


# ---- AC-19: model output only from the outbox; nothing else allowed there ------------------
def test_ac_19_select_writes_model_inputs_to_outbox_not_vault(env):
    assert drive(env).returncode == 0
    out = env["tmp"] / "outbox" / "2026-12-29"
    assert (out / "selection.json").exists() and (out / "chunks.jsonl").exists()
    assert not (runs(env) / "chunks.jsonl").exists()
    assert not (runs(env) / "2026-12-29" / "candidates.json").exists()


def test_ac_19_unexpected_file_in_outbox_holds(env):
    r = drive(env, mode="extra")
    assert r.returncode == 1 and "outbox" in r.stdout
    assert not (runs(env) / "state.json").exists()


# ---- AC-20: spend from the CLI's reported cost --------------------------------------------
def test_ac_20_reported_cost_is_recorded(env):
    assert drive(env).returncode == 0
    spend = json.loads((runs(env) / "spend.json").read_text())
    assert spend["runs"]["2026-12-29"] == pytest.approx(0.12)


@pytest.mark.parametrize("mode", ["nocost", "nan"])
def test_ac_20_missing_or_bad_cost_holds(env, mode):
    r = drive(env, mode=mode)
    assert r.returncode == 1 and "cost" in r.stdout
    assert not (runs(env) / "state.json").exists()


def test_ac_20_budget_left_is_passed(env):
    (runs(env) / "spend.json").write_text(json.dumps({"usd": 10, "runs": {}}))
    assert drive(env).returncode == 0
    argv = json.loads((env["tmp"] / "argv.json").read_text())
    assert float(argv[argv.index("--max-budget-usd") + 1]) == pytest.approx(40.0)


# ---- AC-21: queue changes the gates did not make hold the run -----------------------------
def test_ac_21_card_not_written_by_gates_holds(env):
    r = drive(env, mode="forge")
    assert r.returncode == 1 and "G2-forged.md" in r.stdout
    assert not (runs(env) / "state.json").exists()


def test_ac_21_status_change_with_reformatting_is_allowed(env):
    (env["vault"] / "70-Connections" / "G2-2026-12-01-old.md").write_text(CARD)
    assert drive(env, mode="reformat").returncode == 0


def test_ac_21_body_change_holds(env):
    (env["vault"] / "70-Connections" / "G2-2026-12-01-old.md").write_text(CARD)
    r = drive(env, mode="body")
    assert r.returncode == 1 and "G2-2026-12-01-old.md" in r.stdout
