"""Gate pack: proves the controls block bad outcomes before anyone relies on them.

Run from the repository root:  python3 -m pytest tests/gate_pack -q
Each test builds a throwaway project in a temp folder; nothing in the real repo is touched.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[2]
TOOLS = KIT / "tools"

SPEC = """# Spec SP-1: rate limit
AC-1 WHEN a client sends an 11th request within 60 s THE SYSTEM SHALL respond 429.
AC-2 IF the store is unavailable THEN THE SYSTEM SHALL fail open and emit rl_store_down.
"""
TESTS = "def test_ac_1_blocks_eleventh():  # AC-1\n    pass\n\ndef test_ac_2_fail_open():  # AC-2\n    pass\n"
HEAD = "a1b2c3d4e5f6a7b8c9d0a1b2c3d4e5f6a7b8c9d0"
PROJECT = "name: demo\ntier: {tier}\nbudget_cap_usd: 50\nregulatory_flags: {flags}\nowner_github: owner\nagent_github: owner-agent\n"
REVIEW = """# Review report
Reviewed SHA: a1b2c3d4e5f6
Did the reviewer see the builder's reasoning? no
| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| R-1 | should-fix | rename helper | open |
| R-2 | must-fix | missing timeout | resolved |
"""
PR_FORM = """# PR form
Evidence SHA: a1b2c3d4e5f6
| AC | How verified | Result | Link |
| --- | --- | --- | --- |
| AC-1 | test_ac_1_blocks_eleventh | pass | run 1 |
| AC-2 | test_ac_2_fail_open | pass | run 1 |

## Owner confirmation
- [x] Matches what I asked for
- [x] Scope is right
- [x] Evidence is complete
- [x] I accept the risk tier
"""
POLICY = """window_minutes: 30
min_requests: 500
metrics:
  - name: error_rate
    max_delta_vs_control: 0.005
  - name: p95_latency_ms
    max_ratio_vs_control: 1.10
"""


def run(tool, *args, root):
    env = dict(os.environ, B2P_ROOT=str(root))
    return subprocess.run([sys.executable, str(TOOLS / tool), *args], cwd=root, env=env,
                          capture_output=True, text=True)


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture()
def proj(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(KIT / "workflow", root / "workflow")
    write(root, "project/project.yaml", PROJECT.format(tier=2, flags="[]"))
    write(root, "project/review-report.md", REVIEW)
    for f in ["F1-idea-brief.md", "threat-model.md", "assumption-risk-register.md", "F3-adr.md",
              "production-plan.md"]:
        write(root, f"project/{f}", f"# {f}\n")
    write(root, "project/F2-spec.md", SPEC)
    write(root, "tests/acceptance/test_rate_limit.py", TESTS)
    write(root, "project/canary-policy.yaml", POLICY)
    write(root, "project/F9-pr-form.md", PR_FORM)
    assert run("record.py", "init", root=root).returncode == 0
    for g in ["G0", "G1", "G2"]:
        r = run("record.py", "gate", g, "approved", "--by", "owner", "--via", "chat", root=root)
        assert r.returncode == 0, r.stderr
    return root


def hold(result, text):
    assert result.returncode == 1, result.stdout + result.stderr
    assert text in result.stdout, result.stdout


# ---- the valid path -------------------------------------------------------
def merge(proj, sha=HEAD):
    return run("gatecheck.py", "--stage", "merge", "--head-sha", sha, root=proj)


def g5(proj, digest="sha256:aa", by="owner"):
    return run("record.py", "gate", "G5", "approved", "--by", by, "--via", "github", "--digest", digest, root=proj)


def test_valid_project_passes_merge(proj):
    r = merge(proj)
    assert r.returncode == 0, r.stdout


def test_valid_release_and_promote(proj):
    run("record.py", "artifact", "--candidate-sha", "abc123", "--digest", "sha256:aa", root=proj)
    assert run("gatecheck.py", "--stage", "release", "--candidate-sha", "abc123", root=proj).returncode == 0
    assert g5(proj).returncode == 0
    run("record.py", "canary", "--digest", "sha256:aa", "--result", "healthy", root=proj)
    r = run("gatecheck.py", "--stage", "promote", "--digest", "sha256:aa", root=proj)
    assert r.returncode == 0, r.stdout


# ---- solo approval: you are the only approver, the agent never is ----------
def test_agent_identity_cannot_approve(proj):
    r = run("record.py", "reopen", "G2", "--by", "owner", "--note", "x", root=proj)
    r = run("record.py", "gate", "G2", "approved", "--by", "owner-agent", "--via", "chat", root=proj)
    assert r.returncode != 0 and "agent never approves" in r.stderr


def test_only_owner_can_authorize_release(proj):
    r = g5(proj, by="someone-else")
    assert r.returncode != 0 and "must be approved by the owner" in r.stderr


def test_owner_and_agent_must_differ(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=2, flags="[]").replace("owner-agent", "owner"))
    hold(run("gatecheck.py", "--stage", "build", root=proj), "must differ")


def test_single_account_mode_needs_no_agent_identity(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=2, flags="[]").replace("agent_github: owner-agent\n", ""))
    r = run("gatecheck.py", "--stage", "build", root=proj)
    assert "agent_github" not in r.stdout, r.stdout


def test_missing_owner_identity_blocks(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=2, flags="[]").replace("owner_github: owner\n", ""))
    hold(run("gatecheck.py", "--stage", "build", root=proj), "owner_github")


def test_tier3_needs_no_second_human(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=3, flags="[]"))
    r = run("gatecheck.py", "--stage", "build", root=proj)
    assert "reviewer" not in r.stdout.lower()


# ---- evidence is bound to the head commit --------------------------------
def test_evidence_for_older_commit_blocks(proj):
    hold(merge(proj, sha="ffff0000ffff0000ffff0000ffff0000ffff0000"), "evidence is for a different commit")


def test_missing_evidence_sha_blocks(proj):
    write(proj, "project/F9-pr-form.md", PR_FORM.replace("Evidence SHA: a1b2c3d4e5f6\n", ""))
    hold(merge(proj), "no 'Evidence SHA:' line")


def test_review_of_older_commit_blocks(proj):
    write(proj, "project/review-report.md", REVIEW.replace("a1b2c3d4e5f6", "0000000aaaa1"))
    hold(merge(proj), "review report was for a different commit")


# ---- review findings and Tier 3 depth ------------------------------------
def test_open_must_fix_blocks(proj):
    write(proj, "project/review-report.md", REVIEW.replace("missing timeout | resolved", "missing timeout | open"))
    hold(merge(proj), "open must-fix finding")


def test_open_should_fix_does_not_block(proj):
    assert merge(proj).returncode == 0


def test_reviewer_saw_builder_reasoning_blocks(proj):
    write(proj, "project/review-report.md", REVIEW.replace("reasoning? no", "reasoning? yes"))
    hold(merge(proj), "not independent")


def test_tier3_needs_second_pass_and_security_review(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=3, flags="[]"))
    run("record.py", "reopen", "G2", "--by", "owner", "--note", "tier change", root=proj)
    run("record.py", "gate", "G2", "approved", "--by", "owner", "--via", "chat", root=proj)
    r = merge(proj)
    hold(r, "Second pass: pass")
    assert "Security review: pass" in r.stdout
    write(proj, "project/review-report.md", REVIEW + "Second pass: pass\nSecurity review: pass\n")
    assert merge(proj).returncode == 0


# ---- release needs a healthy canary for the same digest ------------------
def test_promote_without_canary_blocks(proj):
    g5(proj)
    hold(run("gatecheck.py", "--stage", "promote", "--digest", "sha256:aa", root=proj), "no canary result")


def test_promote_after_hold_blocks(proj):
    g5(proj)
    run("record.py", "canary", "--digest", "sha256:aa", "--result", "hold", root=proj)
    hold(run("gatecheck.py", "--stage", "promote", "--digest", "sha256:aa", root=proj), "not healthy")


# ---- each control must block ----------------------------------------------
def test_missing_acceptance_test_blocks(proj):
    write(proj, "tests/acceptance/test_rate_limit.py", "def test_ac_1():  # AC-1\n    pass\n")
    hold(merge(proj), "AC-2 has no acceptance test")


def test_failed_acceptance_evidence_blocks(proj):
    write(proj, "project/F9-pr-form.md", PR_FORM.replace("| AC-2 | test_ac_2_fail_open | pass |",
                                                          "| AC-2 | test_ac_2_fail_open | fail |"))
    hold(merge(proj), "AC-2 evidence row does not show 'pass'")


def test_unticked_owner_confirmation_blocks(proj):
    write(proj, "project/F9-pr-form.md", PR_FORM.replace("- [x] Scope is right", "- [ ] Scope is right"))
    hold(merge(proj), "unticked boxes")


def test_spec_change_after_g1_reopens(proj):
    write(proj, "project/F2-spec.md", SPEC + "AC-3 THE SYSTEM SHALL log every block.\n")
    hold(run("gatecheck.py", "--stage", "build", root=proj), "changed after G1 approval")


def test_acceptance_tests_edited_after_g1_blocks(proj):
    write(proj, "tests/acceptance/test_rate_limit.py", TESTS.replace("pass", "assert True"))
    hold(run("gatecheck.py", "--stage", "build", root=proj), "tests/acceptance/ changed after G1")


def test_missing_approval_blocks(proj):
    run("record.py", "reopen", "G2", "--by", "owner", "--note", "plan revised", root=proj)
    hold(run("gatecheck.py", "--stage", "build", root=proj), "G2 was reopened")


def test_stale_candidate_blocks(proj):
    run("record.py", "artifact", "--candidate-sha", "old111", "--digest", "sha256:aa", root=proj)
    hold(run("gatecheck.py", "--stage", "release", "--candidate-sha", "new222", root=proj), "stale candidate")


def test_wrong_digest_blocks(proj):
    g5(proj)
    hold(run("gatecheck.py", "--stage", "promote", "--digest", "sha256:bb", root=proj),
         "not the digest authorized at G5")


def test_chat_cannot_approve_release_gates(proj):
    r = run("record.py", "gate", "G5", "approved", "--by", "owner", "--via", "chat", root=proj)
    assert r.returncode != 0 and "platform evidence" in r.stderr


def test_tampered_record_blocks(proj):
    path = proj / "project/record.jsonl"
    lines = path.read_text().splitlines()
    first = json.loads(lines[1]); first["by"] = "someone-else"
    lines[1] = json.dumps(first, sort_keys=True)
    path.write_text("\n".join(lines) + "\n")
    hold(run("gatecheck.py", "--stage", "design", root=proj), "altered after it was written")


def test_regulatory_flag_requires_artifacts(proj):
    write(proj, "project/project.yaml", PROJECT.format(tier=2, flags="[hipaa]"))
    r = run("gatecheck.py", "--stage", "build", root=proj)
    hold(r, "hipaa flagged but project/regulatory/phi-data-flow.md is missing")
    assert "baa_confirmed is not true" in r.stdout


# ---- approval policy (runs from the base branch in CI) --------------------
POLICY_FILE = KIT / ".github" / "approval-policy.yaml"


def policy(proj, tier, files, mode=None):
    pol = POLICY_FILE.read_text()
    if mode:
        pol = pol.replace("mode: observe", f"mode: {mode}")
    write(proj, "pol.yaml", pol)
    write(proj, "proj.yaml", PROJECT.format(tier=tier, flags="[]"))
    write(proj, "changes.json", json.dumps([{"filename": f, "additions": 5, "deletions": 1} for f in files]))
    return run("approval_policy.py", "--policy", "pol.yaml", "--project", "proj.yaml", "--changes", "changes.json", root=proj)


def test_policy_blocks_ci_change_below_tier3(proj):
    r = policy(proj, 2, ["src/app.py", ".github/workflows/gates.yml"], mode="enforce")
    assert r.returncode == 1 and "Tier 3 required" in r.stdout


def test_policy_blocks_agent_config_change_below_tier3(proj):
    assert policy(proj, 2, [".claude/settings.json"], mode="enforce").returncode == 1


def test_policy_blocks_dependency_change_below_tier3(proj):
    assert policy(proj, 2, ["services/api/requirements.txt"], mode="enforce").returncode == 1


def test_policy_allows_tier3_change_to_reach_owner(proj):
    r = policy(proj, 3, [".github/workflows/gates.yml"], mode="enforce")
    assert r.returncode == 0 and "Security review" in r.stdout


def test_policy_tier1_fast_lane_limited_to_docs_and_tests(proj):
    assert policy(proj, 1, ["docs/readme.md", "tests/unit/test_x.py"], mode="enforce").returncode == 0
    r = policy(proj, 1, ["src/app.py"], mode="enforce")
    assert r.returncode == 1 and "fast lane does not cover" in r.stdout


def test_policy_observe_mode_reports_without_blocking(proj):
    r = policy(proj, 2, [".github/workflows/gates.yml"], mode="observe")
    assert r.returncode == 0 and "observe mode: not enforced" in r.stdout


def test_policy_bad_input_fails_closed(proj):
    write(proj, "changes.json", "not json")
    write(proj, "pol.yaml", POLICY_FILE.read_text())
    write(proj, "proj.yaml", PROJECT.format(tier=2, flags="[]"))
    r = run("approval_policy.py", "--policy", "pol.yaml", "--project", "proj.yaml", "--changes", "changes.json", root=proj)
    assert r.returncode == 2


# ---- canary --------------------------------------------------------------
def tel(proj, data):
    write(proj, "telemetry.json", json.dumps(data))
    return run("canary_check.py", "--policy", "project/canary-policy.yaml", "--telemetry", "telemetry.json", root=proj)


GOOD = {"elapsed_minutes": 35, "canary": {"requests": 900, "error_rate": 0.004, "p95_latency_ms": 210},
        "control": {"requests": 9000, "error_rate": 0.003, "p95_latency_ms": 200}}


def test_canary_healthy(proj):
    assert tel(proj, GOOD).returncode == 0


def test_missing_canary_telemetry_holds(proj):
    bad = json.loads(json.dumps(GOOD)); del bad["canary"]["p95_latency_ms"]
    r = tel(proj, bad)
    assert r.returncode == 2 and "missing telemetry" in r.stdout


def test_short_window_holds(proj):
    bad = dict(GOOD, elapsed_minutes=10)
    assert tel(proj, bad).returncode == 2


def test_canary_breach_stops(proj):
    bad = json.loads(json.dumps(GOOD)); bad["canary"]["error_rate"] = 0.02
    r = tel(proj, bad)
    assert r.returncode == 3 and "BREACH" in r.stdout


# ---- agent hook ------------------------------------------------------------
def hook(proj, rel):
    shutil.copytree(TOOLS, proj / "tools", dirs_exist_ok=True)
    payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit",
                          "tool_input": {"file_path": str(proj / rel)}})
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(proj))
    return subprocess.run([sys.executable, str(KIT / ".claude/hooks/protect_paths.py")], input=payload,
                          env=env, capture_output=True, text=True)


def test_hook_blocks_acceptance_edits_after_g1(proj):
    r = hook(proj, "tests/acceptance/test_rate_limit.py")
    assert r.returncode == 2 and "frozen by the G1 approval" in r.stderr


def test_hook_allows_acceptance_edits_after_reopen(proj):
    run("record.py", "reopen", "G1", "--by", "owner", "--note", "new AC", root=proj)
    assert hook(proj, "tests/acceptance/test_rate_limit.py").returncode == 0


def test_hook_blocks_record_edits(proj):
    r = hook(proj, "project/record.jsonl")
    assert r.returncode == 2 and "append-only" in r.stderr


def test_hook_allows_ordinary_code(proj):
    assert hook(proj, "src/app.py").returncode == 0


# ---- diagrams cannot drift from workflow.yaml ------------------------------
def test_diagram_drift_detected(proj):
    assert run("render_diagrams.py", root=proj).returncode == 0
    assert run("render_diagrams.py", "--check", root=proj).returncode == 0
    mmd = proj / "project/diagrams/workflow.mmd"
    mmd.write_text(mmd.read_text() + "%% hand edit\n")
    assert run("render_diagrams.py", "--check", root=proj).returncode == 1


# ---- N-17a: the gate itself binds the forms to the evidence commit -------------
FORMS = ("project/F9-pr-form.md", "project/review-report.md")


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def git_repo(root):
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.invalid")
    git(root, "config", "user.name", "t")
    for f in FORMS:  # forms are written after the evidence commit
        (root / f).unlink()
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "code")
    return git(root, "rev-parse", "HEAD")


def add_forms(root, sha):
    write(root, "project/F9-pr-form.md", PR_FORM.replace("a1b2c3d4e5f6", sha))
    write(root, "project/review-report.md", REVIEW.replace("a1b2c3d4e5f6", sha))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "forms")


def test_merge_without_head_sha_outside_git_holds(proj):
    hold(run("gatecheck.py", "--stage", "merge", root=proj), "cannot determine the evidence commit")


def test_merge_derives_evidence_commit_from_git(proj):
    sha = git_repo(proj)
    add_forms(proj, sha)
    r = run("gatecheck.py", "--stage", "merge", root=proj)
    assert r.returncode == 0, r.stdout


def test_code_commit_after_evidence_voids_it_without_head_sha(proj):
    sha = git_repo(proj)
    add_forms(proj, sha)
    write(proj, "src/app.py", "x = 1\n")
    git(proj, "add", "-A")
    git(proj, "commit", "-q", "-m", "later code")
    hold(run("gatecheck.py", "--stage", "merge", root=proj), "evidence is for a different commit")


def test_stale_head_sha_cannot_cover_later_code(proj):
    sha = git_repo(proj)
    add_forms(proj, sha)
    write(proj, "src/app.py", "x = 1\n")
    git(proj, "add", "-A")
    git(proj, "commit", "-q", "-m", "later code")
    hold(merge(proj, sha=sha), "change more than the PR form and review report")


# ---- running the tests must not look like editing them ---------------------
def test_bytecode_cache_does_not_reopen_g1(proj):
    cache = proj / "tests/acceptance/__pycache__"
    cache.mkdir()
    (cache / "test_rate_limit.cpython-312-pytest-8.pyc").write_bytes(b"\x00cache")
    (proj / "tests/acceptance/.pytest_cache").mkdir()
    (proj / "tests/acceptance/.pytest_cache/v").write_text("x")
    r = run("gatecheck.py", "--stage", "build", root=proj)
    assert r.returncode == 0, r.stdout


def test_real_acceptance_edit_still_reopens_g1(proj):
    (proj / "tests/acceptance/test_rate_limit.py").write_text(TESTS + "# edited\n")
    hold(run("gatecheck.py", "--stage", "build", root=proj), "changed after G1 approval")


# ---- CR-5: a SHA prefix shorter than 7 hex characters binds nothing -------------
def test_short_head_sha_is_refused(proj):
    hold(merge(proj, sha="a"), "evidence is for a different commit")


def test_short_evidence_sha_in_form_is_refused(proj):
    write(proj, "project/F9-pr-form.md", PR_FORM.replace("Evidence SHA: a1b2c3d4e5f6", "Evidence SHA: a1"))
    hold(merge(proj), "no 'Evidence SHA:' line")  # the form's own SHA pattern already needs 7+ hex


# ---- security re-review SR-2: a loose .pyc can shadow a module, so it counts as a change --
def test_loose_bytecode_in_acceptance_reopens_g1(proj):
    (proj / "tests/acceptance/yaml.pyc").write_bytes(b"\x00planted")
    hold(run("gatecheck.py", "--stage", "build", root=proj), "changed after G1 approval")
