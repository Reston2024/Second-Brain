#!/usr/bin/env python3
"""Decide whether a pull request may reach the owner's approval at its declared tier.

Solo model: this never approves. It blocks a change whose files require a higher tier
than the project declares, and prints the owner checklist for G4.

CI runs it from the BASE branch (pull_request_target, no checkout of PR code) with:
  --policy   base-branch .github/approval-policy.yaml
  --project  the PR's project/project.yaml (fetched as data, not executed)
  --changes  JSON from GET /repos/{o}/{r}/pulls/{n}/files  [{filename, additions, deletions}]

Exit 0 = allow (or observe mode), 1 = block in enforce mode, 2 = bad input.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import yaml


def glob_re(glob: str) -> re.Pattern:
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


def matches(path: str, globs) -> bool:
    return any(glob_re(g).match(path) for g in globs)


def decide(policy: dict, project: dict, changes: list[dict]) -> dict:
    mode = policy.get("mode", "observe")
    if mode not in ("observe", "enforce"):
        raise ValueError(f"policy mode must be observe or enforce, got {mode!r}")
    tier = int(project.get("tier", 0))
    reasons, required = [], 1
    files = [c["filename"] for c in changes]
    lines = sum(int(c.get("additions", 0)) + int(c.get("deletions", 0)) for c in changes)

    for rule in policy.get("never_auto") or []:
        hit = [f for f in files if matches(f, [rule["glob"]])]
        if hit:
            required = 3
            reasons.append(f"Tier 3 required: {', '.join(hit)} ({rule['why']})")

    t1 = policy.get("tier1") or {}
    if tier == 1:
        outside = [f for f in files if not matches(f, t1.get("allowed_globs", []))]
        if outside:
            required = max(required, 2)
            reasons.append(f"Tier 1 fast lane does not cover: {', '.join(outside)}")
        if lines > t1.get("max_changed_lines", 0) or len(files) > t1.get("max_files", 0):
            required = max(required, 2)
            reasons.append(f"Tier 1 limits exceeded ({len(files)} files, {lines} lines)")

    block = tier < required
    checklist = ["Result matches what you asked for (F9 section 1)",
                 "Scope: nothing changed outside the task brief (F9 section 2)",
                 "Every AC row shows pass for the head commit (gatecheck passed)"]
    if required >= 2 or tier >= 2:
        checklist.append("Review report: no open must-fix finding")
    if required == 3 or tier == 3:
        checklist.append("Review report: Second pass and Security review both pass")
        checklist.append("Rollback rehearsed before release (production plan)")
    return {"mode": mode, "declared_tier": tier, "required_tier": required,
            "decision": "block" if block else "allow", "reasons": reasons,
            "files": len(files), "changed_lines": lines, "owner_checklist": checklist}


def summary_md(r: dict) -> str:
    verdict = r["decision"].upper() + (" (observe mode: not enforced)" if r["mode"] == "observe" and r["decision"] == "block" else "")
    out = [f"### Approval policy: {verdict}",
           f"Declared tier {r['declared_tier']}, required tier {r['required_tier']}, "
           f"{r['files']} files, {r['changed_lines']} lines."]
    out += [f"- {x}" for x in r["reasons"]] or ["- No rule matched."]
    out += ["", "**Before you approve:**"] + [f"- [ ] {x}" for x in r["owner_checklist"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--changes", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        policy = yaml.safe_load(Path(a.policy).read_text(encoding="utf-8")) or {}
        project = yaml.safe_load(Path(a.project).read_text(encoding="utf-8")) or {}
        changes = json.loads(Path(a.changes).read_text(encoding="utf-8"))
        r = decide(policy, project, changes)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"policy input error (fail closed): {exc}", file=sys.stderr)
        return 2
    print(json.dumps(r, indent=2) if a.json else summary_md(r))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(summary_md(r))
    return 1 if (r["decision"] == "block" and r["mode"] == "enforce") else 0


if __name__ == "__main__":
    sys.exit(main())
