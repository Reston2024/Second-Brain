"""Shared helpers for the Brainstorm-to-Production tools (stdlib + PyYAML only)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import yaml

RECORD_REL = "project/record.jsonl"
PROJECT_REL = "project/project.yaml"
WORKFLOW_REL = "workflow/workflow.yaml"


def repo_root() -> Path:
    """Repository root: $B2P_ROOT if set, else the current directory."""
    return Path(os.environ.get("B2P_ROOT", os.getcwd())).resolve()


def load_workflow(root: Path | None = None) -> dict:
    """B2P_WORKFLOW lets CI judge a PR with the base branch's workflow definition."""
    root = root or repo_root()
    path = os.environ.get("B2P_WORKFLOW") or (root / WORKFLOW_REL)
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_project(root: Path | None = None) -> dict:
    root = root or repo_root()
    path = root / PROJECT_REL
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def gate_map(workflow: dict) -> dict:
    return {g["id"]: g for g in workflow["gates"]}


CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def _is_cache(rel: Path) -> bool:
    """Tool cache folders written by running the tests are not material inputs: hashing them made a
    plain test run look like an edit to frozen acceptance tests. Loose .pyc files outside those
    folders still count: Python imports them, so one could shadow a module (security review SR-2)."""
    return bool(CACHE_DIRS.intersection(rel.parts[:-1]))


def hash_path(root: Path, rel: str) -> str | None:
    """sha256 of a file, or of a directory's sorted (relative path, content) pairs.

    Returns None when the path does not exist, so a deleted input reads as changed.
    """
    target = root / rel
    if target.is_file():
        return "sha256:" + hashlib.sha256(target.read_bytes()).hexdigest()
    if target.is_dir():
        digest = hashlib.sha256()
        for f in sorted(p for p in target.rglob("*") if p.is_file() and not _is_cache(p.relative_to(target))):
            digest.update(str(f.relative_to(target)).replace(os.sep, "/").encode())
            digest.update(b"\0")
            digest.update(f.read_bytes())
            digest.update(b"\0")
        return "sha256:" + digest.hexdigest()
    return None


def canonical(entry: dict) -> bytes:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def entry_hash(entry: dict) -> str:
    return "sha256:" + hashlib.sha256(canonical(entry)).hexdigest()


def read_record(root: Path | None = None) -> list[dict]:
    root = root or repo_root()
    path = root / RECORD_REL
    if not path.exists():
        return []
    entries = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def verify_chain(entries: list[dict]) -> list[str]:
    """Return problems with the hash chain (empty list = intact)."""
    problems = []
    prev = "genesis"
    for i, e in enumerate(entries):
        if e.get("seq") != i:
            problems.append(f"record entry {i}: seq is {e.get('seq')}, expected {i}")
        if e.get("prev") != prev:
            problems.append(f"record entry {i}: prev hash does not match entry {i - 1}")
        if e.get("hash") != entry_hash(e):
            problems.append(f"record entry {i}: content was altered after it was written")
        prev = e.get("hash")
    return problems


def gate_state(entries: list[dict]) -> dict:
    """Latest decision per gate: {gate: entry}. A 'reopen' entry clears approval."""
    state: dict = {}
    for e in entries:
        if e.get("kind") in ("gate", "reopen") and e.get("gate"):
            state[e["gate"]] = e
    return state
