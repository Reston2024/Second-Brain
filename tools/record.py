#!/usr/bin/env python3
"""Append-only, hash-chained project record (project/record.jsonl).

Every gate decision, reopen and release artifact is one line. Each line carries the
hash of the previous line, so an edited or deleted line breaks the chain and
gatecheck fails. The skill resumes from this file, never from chat history.

Usage:
  record.py init                      start the record (needs project/project.yaml)
  record.py gate G1 approved --by NAME --via chat|github|ci [--note TEXT]
  record.py gate G1 held --by NAME --via chat --note "why"
  record.py reopen G1 --by NAME --note "spec changed: AC-4 added"
  record.py artifact --candidate-sha SHA --digest sha256:... [--note TEXT]
  record.py canary --digest sha256:... --result healthy|hold|breach
  record.py status

Solo model: project.yaml names owner_github (the only human approver) and
agent_github (the agent's machine identity). The agent identity can never record an
approval, and a github-via approval must be recorded under the owner's handle.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

import wf

CHAT_ALLOWED = {"G0", "G1", "G2"}  # planning gates; G3+ need platform evidence


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def append(entry: dict) -> dict:
    root = wf.repo_root()
    entries = wf.read_record(root)
    problems = wf.verify_chain(entries)
    if problems:
        sys.exit("refusing to append: " + "; ".join(problems))
    entry["seq"] = len(entries)
    entry["ts"] = now()
    entry["prev"] = entries[-1]["hash"] if entries else "genesis"
    entry["hash"] = wf.entry_hash(entry)
    path = root / wf.RECORD_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def cmd_init(_args) -> None:
    root = wf.repo_root()
    project = wf.load_project(root)
    if not project:
        sys.exit("project/project.yaml is missing; run intake first")
    if wf.read_record(root):
        sys.exit("record already started")
    wfv = wf.load_workflow(root)
    append({"kind": "init", "project": project.get("name"), "tier": str(project.get("tier")),
            "workflow_version": wfv.get("version"),
            "inputs": {wf.PROJECT_REL: wf.hash_path(root, wf.PROJECT_REL)}})
    print("record started")


def cmd_gate(args) -> None:
    root = wf.repo_root()
    gates = wf.gate_map(wf.load_workflow(root))
    if args.gate not in gates:
        sys.exit(f"unknown gate {args.gate}")
    if args.via == "chat" and args.gate not in CHAT_ALLOWED:
        sys.exit(f"{args.gate} needs platform evidence (--via github or ci), not a chat approval")
    if args.decision == "held" and not args.note:
        sys.exit("a hold needs --note explaining why")
    project = wf.load_project(root) or {}
    owner, agent = project.get("owner_github", ""), project.get("agent_github", "")
    if agent and args.by == agent:
        sys.exit(f"{args.by} is the agent identity; the agent never approves a gate")
    if args.decision == "approved" and args.via == "github" and owner and args.by != owner:
        sys.exit(f"{args.gate} via github must be approved by the owner ({owner}), not {args.by}")
    paths = gates[args.gate].get("material_inputs", [])
    if str(project.get("deploy_target", "")).strip().lower() == "none":
        # No deployment, so no canary policy (project/decisions/2026-12-10-remove-release-gates.md).
        paths = [p for p in paths if p != "project/canary-policy.yaml"]
    inputs = {p: wf.hash_path(root, p) for p in paths}
    missing = [p for p, h in inputs.items() if h is None]
    if args.decision == "approved" and missing:
        sys.exit("cannot approve; missing inputs: " + ", ".join(missing))
    e = append({"kind": "gate", "gate": args.gate, "decision": args.decision, "by": args.by,
                "via": args.via, "note": args.note or "", "inputs": inputs,
                "candidate_sha": args.candidate_sha or "", "digest": args.digest or ""})
    print(f"{args.gate} {args.decision} (entry {e['seq']})")


def cmd_reopen(args) -> None:
    e = append({"kind": "reopen", "gate": args.gate, "by": args.by, "note": args.note})
    print(f"{args.gate} reopened (entry {e['seq']})")


def cmd_artifact(args) -> None:
    e = append({"kind": "artifact", "candidate_sha": args.candidate_sha, "digest": args.digest,
                "note": args.note or ""})
    print(f"artifact recorded (entry {e['seq']})")


def cmd_canary(args) -> None:
    e = append({"kind": "canary", "digest": args.digest, "result": args.result,
                "note": args.note or ""})
    print(f"canary {args.result} recorded (entry {e['seq']})")


def cmd_status(_args) -> None:
    root = wf.repo_root()
    entries = wf.read_record(root)
    problems = wf.verify_chain(entries)
    print("chain: " + ("intact" if not problems else "BROKEN: " + "; ".join(problems)))
    state = wf.gate_state(entries)
    for g in wf.load_workflow(root)["gates"]:
        e = state.get(g["id"])
        label = "pending" if not e else ("reopened" if e["kind"] == "reopen" else e["decision"])
        print(f"{g['id']:<3} {label:<9} {g['name']}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    g = sub.add_parser("gate")
    g.add_argument("gate")
    g.add_argument("decision", choices=["approved", "held"])
    g.add_argument("--by", required=True)
    g.add_argument("--via", required=True, choices=["chat", "github", "ci"])
    g.add_argument("--note")
    g.add_argument("--candidate-sha")
    g.add_argument("--digest")
    g.set_defaults(fn=cmd_gate)
    r = sub.add_parser("reopen")
    r.add_argument("gate")
    r.add_argument("--by", required=True)
    r.add_argument("--note", required=True)
    r.set_defaults(fn=cmd_reopen)
    a = sub.add_parser("artifact")
    a.add_argument("--candidate-sha", required=True)
    a.add_argument("--digest", required=True)
    a.add_argument("--note")
    a.set_defaults(fn=cmd_artifact)
    c = sub.add_parser("canary")
    c.add_argument("--digest", required=True)
    c.add_argument("--result", required=True, choices=["healthy", "hold", "breach"])
    c.add_argument("--note")
    c.set_defaults(fn=cmd_canary)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
