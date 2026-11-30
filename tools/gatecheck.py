#!/usr/bin/env python3
"""Fail-closed gate checker. Exit 0 = may proceed, exit 1 = hold (reasons printed).

Stages (each includes the checks of the stages before it):
  design   G0 approved and not stale
  build    G0-G2 approved and not stale; project.yaml valid; regulatory artifacts
           present for flagged regimes; canary policy and budget cap set
  merge    every acceptance criterion (AC-n) in the spec has an acceptance test and
           a passing evidence row in the PR form; owner confirmations ticked;
           evidence and review are bound to --head-sha (a later commit voids them);
           review report has no open must-fix finding; Tier 3 has a second review
           pass and a security review that both passed
  release  an artifact entry exists for --candidate-sha (the commit being released)
  promote  G5 approved via github by the owner for exactly --digest, and a healthy
           canary result is recorded for that digest

Solo model: there is one human approver (owner_github). Independence comes from a
fresh reviewer agent, CI and checks run from the base branch, never a second person.

Usage: gatecheck.py --stage merge --head-sha $HEAD_SHA
       gatecheck.py --stage release --candidate-sha $GITHUB_SHA
       gatecheck.py --stage promote --digest sha256:...
"""
from __future__ import annotations

import argparse
import json
import re
import sys

import yaml

import wf

STAGES = ["design", "build", "merge", "release", "promote"]
AC_RE = re.compile(r"\bAC-\d+\b")
FLAG_KEYS = {"fda", "hipaa", "eu_ai_act"}


def check_gates(root, entries, gates, required, problems):
    state = wf.gate_state(entries)
    for gid in required:
        e = state.get(gid)
        if not e:
            problems.append(f"{gid} ({gates[gid]['name']}) has no decision")
            continue
        if e["kind"] == "reopen":
            problems.append(f"{gid} was reopened: {e.get('note', '')}")
            continue
        if e.get("decision") != "approved":
            problems.append(f"{gid} is on hold: {e.get('note', '')}")
            continue
        for rel, recorded in (e.get("inputs") or {}).items():
            current = wf.hash_path(root, rel)
            if current != recorded:
                problems.append(f"{rel} changed after {gid} approval; reopen {gid} and re-approve")


def check_project(root, project, wfdef, problems):
    if not project:
        problems.append("project/project.yaml missing")
        return
    tier = str(project.get("tier", ""))
    if tier not in wfdef["tiers"]:
        problems.append(f"project.yaml tier must be 1, 2 or 3 (got {tier!r})")
    cap = project.get("budget_cap_usd")
    if not isinstance(cap, (int, float)) or cap <= 0:
        problems.append("project.yaml budget_cap_usd must be a positive number")
    flags = set(project.get("regulatory_flags") or [])
    unknown = flags - FLAG_KEYS
    if unknown:
        problems.append(f"unknown regulatory flags: {sorted(unknown)}")
    for flag in sorted(flags & FLAG_KEYS):
        for name in wfdef["regulatory_flags"][flag]:
            if not (root / "project" / "regulatory" / name).is_file():
                problems.append(f"{flag} flagged but project/regulatory/{name} is missing")
    owner, agent = project.get("owner_github"), project.get("agent_github")
    if not owner:
        problems.append("project.yaml owner_github (your GitHub handle, the only approver) is not set")
    # agent_github is optional: single-account mode (the default) runs the agent on a
    # restricted fine-grained token under the owner's account. If a separate machine
    # account is used, it must not be the owner.
    if owner and agent and owner == agent:
        problems.append("owner_github and agent_github must differ: the agent must not act as you")
    if "hipaa" in flags and project.get("baa_confirmed") is not True:
        problems.append("hipaa flagged but baa_confirmed is not true; no PHI until a BAA covers the AI vendor")


def check_canary_policy(root, problems):
    path = root / "project" / "canary-policy.yaml"
    if not path.is_file():
        problems.append("project/canary-policy.yaml missing (limits must be set before build)")
        return
    pol = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for key in ("window_minutes", "min_requests"):
        if not isinstance(pol.get(key), (int, float)) or pol[key] <= 0:
            problems.append(f"canary-policy.yaml {key} must be a positive number")
    metrics = pol.get("metrics") or []
    if not metrics:
        problems.append("canary-policy.yaml needs at least one metric")
    for m in metrics:
        if not m.get("name") or not any(k in m for k in ("max_delta_vs_control", "max_ratio_vs_control", "max_value")):
            problems.append(f"canary metric {m.get('name')!r} needs a name and a limit")


SHA_LINE = re.compile(r"^\s*(Evidence|Reviewed) SHA:\s*([0-9a-f]{7,40})\s*$", re.I | re.M)


def bound_sha(text, label):
    for m in SHA_LINE.finditer(text):
        if m.group(1).lower() == label:
            return m.group(2).lower()
    return None


MIN_SHA = 7  # a shorter prefix matches too many commits to bind anything (second pass CR-5)


def sha_matches(recorded, head):
    if not recorded or not head or len(recorded) < MIN_SHA or len(head) < MIN_SHA:
        return False
    return head.lower().startswith(recorded.lower()) or recorded.lower().startswith(head.lower())


def check_review(root, project, head_sha, problems):
    tier = str((project or {}).get("tier", ""))
    path = root / "project" / "review-report.md"
    if tier == "1":
        return  # fast lane: CI evidence only; no separate review step
    if not path.is_file():
        problems.append("project/review-report.md missing (independent review, step 11)")
        return
    text = path.read_text(encoding="utf-8")
    reviewed = bound_sha(text, "reviewed")
    if not reviewed:
        problems.append("review report has no 'Reviewed SHA:' line")
    elif head_sha and not sha_matches(reviewed, head_sha):
        problems.append("review report was for a different commit; re-review the head commit")
    for ln in text.splitlines():
        cells = [c.strip().lower() for c in ln.strip().strip("|").split("|")]
        if ln.strip().startswith("|") and "must-fix" in cells and "open" in cells:
            problems.append(f"open must-fix finding: {ln.strip()}")
    if re.search(r"builder'?s reasoning\?\s*yes", text, re.I):
        problems.append("reviewer saw the builder's reasoning; review is not independent")
    if tier == "3":
        for label in ("Second pass", "Security review"):
            if not re.search(rf"^{label}:\s*pass\b", text, re.I | re.M):
                problems.append(f"Tier 3 needs '{label}: pass' in the review report")


def check_traceability(root, project, problems, head_sha=None):
    spec = root / "project" / "F2-spec.md"
    if not spec.is_file():
        problems.append("project/F2-spec.md missing")
        return
    acs = sorted(set(AC_RE.findall(spec.read_text(encoding="utf-8"))), key=lambda s: int(s[3:]))
    if not acs:
        problems.append("spec has no acceptance criteria (AC-n)")
    test_dir = root / "tests" / "acceptance"
    test_text = ""
    if test_dir.is_dir():
        test_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                              for p in sorted(test_dir.rglob("*")) if p.is_file())
    for ac in acs:
        if not re.search(rf"\b{ac}\b", test_text):
            problems.append(f"{ac} has no acceptance test under tests/acceptance/")
    pr = root / "project" / "F9-pr-form.md"
    if not pr.is_file():
        problems.append("project/F9-pr-form.md missing (owner PR form)")
        return
    pr_text = pr.read_text(encoding="utf-8")
    evidence = bound_sha(pr_text, "evidence")
    if not evidence:
        problems.append("PR form has no 'Evidence SHA:' line (evidence must name the commit it covers)")
    elif head_sha and not sha_matches(evidence, head_sha):
        problems.append("PR form evidence is for a different commit; a later commit voids it")
    rows =[ln for ln in pr_text.splitlines() if ln.strip().startswith("|")]
    for ac in acs:
        hit = [r for r in rows if re.search(rf"\b{ac}\b", r)]
        if not hit:
            problems.append(f"{ac} has no evidence row in the PR form")
        elif not any(re.search(r"\|\s*pass\s*\|", r, re.I) for r in hit):
            problems.append(f"{ac} evidence row does not show 'pass'")
    section = pr_text.split("## Owner confirmation", 1)
    if len(section) < 2:
        problems.append("PR form is missing the 'Owner confirmation' section")
    else:
        boxes = re.findall(r"- \[( |x|X)\]", section[1].split("\n## ", 1)[0])
        if not boxes:
            problems.append("PR form owner confirmation has no checkboxes")
        elif any(b == " " for b in boxes):
            problems.append("PR form owner confirmation has unticked boxes")


def check_release(entries, candidate_sha, problems):
    if not candidate_sha:
        problems.append("--candidate-sha is required for the release stage")
        return
    arts = [e for e in entries if e.get("kind") == "artifact"]
    if not arts:
        problems.append("no release artifact recorded")
    elif arts[-1].get("candidate_sha") != candidate_sha:
        problems.append("latest recorded artifact was built from a different commit (stale candidate)")


def check_promote(entries, project, digest, problems):
    if not digest:
        problems.append("--digest is required for the promote stage")
        return
    owner = (project or {}).get("owner_github")
    e = wf.gate_state(entries).get("G5")
    if not e or e.get("kind") != "gate" or e.get("decision") != "approved":
        problems.append("G5 authorization missing")
    elif e.get("via") != "github":
        problems.append("G5 must be authorized by your GitHub workflow run, not chat")
    elif owner and e.get("by") != owner:
        problems.append("G5 was not authorized by the owner")
    elif e.get("digest") != digest:
        problems.append("digest being promoted is not the digest authorized at G5")
    canaries = [c for c in entries if c.get("kind") == "canary" and c.get("digest") == digest]
    if not canaries:
        problems.append("no canary result recorded for this digest")
    elif canaries[-1].get("result") != "healthy":
        problems.append(f"latest canary result for this digest is {canaries[-1].get('result')}, not healthy")


FORM_PATHS = ("project/F9-pr-form.md", "project/review-report.md")


def evidence_commit(root):
    """Last commit that changed anything other than the two forms, or None outside git.

    The forms are written after the evidence they describe, so commits that touch only
    them do not move the evidence commit. Any other change does."""
    import subprocess
    cmd = ["git", "-C", str(root), "log", "-1", "--format=%H", "HEAD", "--", "."]
    cmd += [f":(exclude){p}" for p in FORM_PATHS]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    sha = r.stdout.strip()
    return sha if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else None


def bind_evidence(root, head_sha, problems):
    """N-17a: the gate, not the CI wiring, decides which commit the forms must name."""
    derived = evidence_commit(root)
    if head_sha is None:
        if derived is None:
            problems.append("cannot determine the evidence commit: not a git checkout; pass --head-sha")
        return derived
    if derived is not None and not sha_matches(head_sha, derived):
        problems.append(f"commits after {head_sha[:12]} change more than the PR form and review report; "
                        f"evidence must name {derived[:12]}")
    return head_sha


def run(stage, candidate_sha=None, digest=None, head_sha=None):
    root = wf.repo_root()
    wfdef = wf.load_workflow(root)
    gates = wf.gate_map(wfdef)
    entries = wf.read_record(root)
    problems = list(wf.verify_chain(entries))
    if stage == "merge":  # release/promote run on main after the merge commit; binding is a PR-time check
        head_sha = bind_evidence(root, head_sha, problems)
    if not entries:
        problems.append("project/record.jsonl is empty; run record.py init")
    level = STAGES.index(stage)
    project = wf.load_project(root)
    check_gates(root, entries, gates, ["G0"] if level == 0 else ["G0", "G1", "G2"], problems)
    if level >= 1:
        check_project(root, project, wfdef, problems)
        check_canary_policy(root, problems)
    if level >= 2:
        check_traceability(root, project, problems, head_sha)
        check_review(root, project, head_sha, problems)
    if level >= 3 and stage != "promote":
        check_release(entries, candidate_sha, problems)
    if stage == "promote":
        check_promote(entries, project, digest, problems)
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True, choices=STAGES)
    ap.add_argument("--candidate-sha")
    ap.add_argument("--digest")
    ap.add_argument("--head-sha", help="commit the evidence and review must name (PR head)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    problems = run(args.stage, args.candidate_sha, args.digest, args.head_sha)
    if args.json:
        print(json.dumps({"stage": args.stage, "pass": not problems, "problems": problems}, indent=2))
    elif problems:
        print(f"HOLD at {args.stage}:")
        for p in problems:
            print(f"  - {p}")
    else:
        print(f"PASS: {args.stage}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
