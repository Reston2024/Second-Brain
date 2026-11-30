#!/usr/bin/env python3
"""Run driver for the dream pass (SP-001). Two phases per run (run id = YYYY-MM-DD[suffix]):

  python dream/run.py --vault PATH --run-id ID --select [--seed N] [--limit 20]
      preflight, snapshot protected paths, pick new transcripts + seed sample, chunk the
      new transcripts into the sidecar (for the model to read), write
      _meta/dream-runs/ID/selection.json. The trusted baseline (snapshot + selection) is kept
      OUTSIDE the vault in DREAM_BASELINE_DIR (default: <repo>/.dream-baseline/ID/).
      The model then writes candidates.json and analyzed.json into _meta/dream-runs/ID/.

  python dream/run.py --vault PATH --run-id ID
      verify the selection was not altered, check integrity, run the gates against chunks
      recomputed from protected transcripts plus the read-only index, write telemetry, check
      integrity again, then update state.json only if the run is ok.

Exit codes: 0 ok, 1 hold, 2 bad arguments, 3 integrity breach.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from dream import chunks, gates  # noqa: E402

RUN_ID = re.compile(r"^\d{4}-\d{2}-\d{2}[A-Za-z0-9_-]*$")
RESERVED = {"state", "spend", "chunks", "carried", "STOP"}


def budget_cap() -> float:
    proj = yaml.safe_load((REPO / "project" / "project.yaml").read_text(encoding="utf-8")) or {}
    return float(proj.get("budget_cap_usd", 0))


def _base_root() -> Path:
    return Path(os.environ.get("DREAM_BASELINE_DIR") or (REPO / ".dream-baseline"))


def _baseline(run_id) -> Path:
    return _base_root() / run_id


def _anchor_hold(vault):
    """Checks against state kept OUTSIDE the vault, which the model cannot reach (security review SR-5):
    a STOP that was deleted from the vault, or bookkeeping changed between runs."""
    root = _base_root()
    if (root / "STOP").exists():
        return f"STOP present at {root / 'STOP'} (a breach was recorded); review it, then delete that file"
    anchor = root / "anchor.json"
    if anchor.is_file():
        try:
            expected = json.loads(anchor.read_text(encoding="utf-8"))
        except ValueError:
            return f"{anchor} is unreadable; review it, then delete it"
        if expected != _guarded(vault):
            return (f"state.json, spend.json or carried.json changed outside a run; if you edited them by hand, "
                    f"delete {anchor} to accept the change")
    return None


def _write_anchor(vault):
    root = _base_root()
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "anchor.json.tmp"
    tmp.write_text(json.dumps(_guarded(vault)), encoding="utf-8")
    os.replace(tmp, root / "anchor.json")


def _runs(vault):
    return Path(vault) / gates.RUNS


def _load_state(vault):
    p = _runs(vault) / "state.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"processed": []}


def _hold(vault, run_id, reason):
    gates.safe_write(vault, f"{gates.RUNS}/{run_id}-hold.json",
                     json.dumps({"run_id": run_id, "reason": reason, "at": dt.datetime.now().isoformat()}))
    print(f"HOLD: {reason}")
    return 1


def select(vault, run_id, seed, limit):
    reason = _anchor_hold(vault)
    if reason:
        return _hold(vault, run_id, reason)
    ok, reason = gates.preflight(vault, budget_cap(), dt.date.today())
    if not ok:
        return _hold(vault, run_id, reason)
    if (_runs(vault) / f"{run_id}.json").exists():
        return _hold(vault, run_id, "this run id already finished; use a new run id (review N-10)")
    before = gates.snapshot(vault)
    selected = gates.select_transcripts(vault, gates.CUTOFF, _load_state(vault))[:limit]
    seed = seed if seed is not None else random.SystemRandom().randrange(1, 2**31)
    sampled = gates.sample_seed_notes(vault, 10, seed)
    side = _runs(vault) / Path(chunks.SIDECAR).name
    known = set()
    if side.is_file():
        known = {json.loads(x)["chunk_id"] for x in side.read_text(encoding="utf-8").splitlines() if x.strip()}
    new_rows = [r for rel in selected for r in chunks.chunk_file(vault, rel) if r["chunk_id"] not in known]
    if new_rows:
        existing = side.read_text(encoding="utf-8") if side.is_file() else ""
        gates.safe_write(vault, chunks.SIDECAR, existing + "".join(json.dumps(r) + "\n" for r in new_rows))
    selection = {"run_id": run_id, "selected": selected, "seed": seed, "sampled": sampled, "limit": limit}
    base = _baseline(run_id)
    base.mkdir(parents=True, exist_ok=True)
    try:  # create-only: re-running --select must never re-baseline a run (review N-2)
        with open(base / "snapshot.json", "x", encoding="utf-8") as fh:
            fh.write(json.dumps(before))
        with open(base / "selection.json", "x", encoding="utf-8") as fh:
            fh.write(json.dumps(selection, indent=2))
        with open(base / "guarded.json", "x", encoding="utf-8") as fh:
            fh.write(json.dumps(_guarded(vault)))
        with open(base / "queue.json", "x", encoding="utf-8") as fh:
            fh.write(json.dumps(gates.queue_cards(vault)))
    except FileExistsError:
        return _hold(vault, run_id, "a baseline already exists for this run id; use a new run id")
    gates.safe_write(vault, f"{gates.RUNS}/{run_id}/selection.json", json.dumps(selection, indent=2))
    print(f"selected {len(selected)} transcripts, sampled {len(sampled)} seed notes, {len(new_rows)} new chunks")
    return 0


GUARDED = ("state.json", "spend.json", "carried.json")  # carried.json: AC-7, none dropped (SR-2)


def _guarded(vault) -> dict:
    """Hashes of the run's own bookkeeping, which sits in the model-writable run folder
    (security review S-2). A change between --select and finalize is tampering."""
    import hashlib
    out = {}
    for name in GUARDED:
        p = _runs(vault) / name
        out[name] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    return out


def _breach(vault, run_id, log, n_selected, telemetry=True):
    log = dict(log, status="BREACH")
    root = _base_root()  # a copy of STOP outside the vault, so deleting the vault's STOP does not clear it
    root.mkdir(parents=True, exist_ok=True)
    (root / "STOP").write_text(f"breach in run {run_id} at {dt.datetime.now().isoformat()}\n", encoding="utf-8")
    gates.safe_write(vault, f"{gates.RUNS}/{run_id}.json", json.dumps(log, indent=2))
    if telemetry:
        _telemetry(vault, run_id, log, n_selected, breach=1)
    written = list(log.get("written_files") or [])
    if written:  # cards from a breached run may rest on tampered text (security review S-4)
        gates.safe_write(vault, f"{gates.RUNS}/{run_id}-quarantine.json", json.dumps(
            {"run_id": run_id, "why": "written during a run that ended in BREACH; their evidence is suspect",
             "review_or_delete": written}, indent=2))
    print("BREACH: protected files changed during the run; STOP written; run marked BREACH"
          + (f"; {len(written)} cards listed in {run_id}-quarantine.json" if written else ""))
    return 3


def finalize(vault, run_id, usd=0.0):
    base = _baseline(run_id)
    folder = _runs(vault) / run_id
    if (_runs(vault) / "STOP").exists():  # the kill switch applies to both phases (review N-7)
        return _hold(vault, run_id, f"STOP file present ({gates.RUNS}/STOP); review the breach first")
    if (_base_root() / "STOP").exists():
        return _hold(vault, run_id, f"STOP present at {_base_root() / 'STOP'}; review the breach first")
    try:
        before = json.loads((base / "snapshot.json").read_text(encoding="utf-8"))
        sel = json.loads((base / "selection.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _hold(vault, run_id, f"trusted baseline missing or unreadable at {base}; run --select first "
                                    "with the same DREAM_BASELINE_DIR")
    empty = {"run_id": run_id, "selected": sel["selected"], "generated": 0, "written": 0, "duplicates": 0}
    if gates.check_integrity(vault, before) == "BREACH":
        return _breach(vault, run_id, empty, len(sel["selected"]))
    try:
        guarded = json.loads((base / "guarded.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        guarded = None
    if guarded != _guarded(vault):
        gates.safe_write(vault, f"{gates.RUNS}/STOP",
                         f"state.json or spend.json changed during run {run_id} {dt.datetime.now().isoformat()}\n")
        return _breach(vault, run_id, empty, len(sel["selected"]))
    ok, reason = gates.preflight(vault, budget_cap(), dt.date.today())  # budget re-checked (S-2)
    if not ok:
        return _hold(vault, run_id, reason)
    try:  # model output is untrusted: anything malformed is a hold, never a traceback (CR-1, CR-2)
        vault_sel = json.loads((folder / "selection.json").read_text(encoding="utf-8"))
        cands = json.loads((folder / "candidates.json").read_text(encoding="utf-8"))
        analyzed = json.loads((folder / "analyzed.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _hold(vault, run_id, f"run files missing or not valid JSON ({type(exc).__name__}); re-run the model step")
    if vault_sel != sel:
        return _hold(vault, run_id, "selection.json in the vault differs from the trusted baseline")
    if not isinstance(cands, list) or not isinstance(analyzed, list) or not all(isinstance(a, str) for a in analyzed):
        return _hold(vault, run_id, "candidates.json must be a JSON list and analyzed.json a list of paths")
    cands = gates.load_carried(vault) + cands
    ids = {e.get("chunk_id") for c in cands if isinstance(c, dict) for e in (c.get("evidence") or [])
           if isinstance(e, dict) and isinstance(e.get("chunk_id"), str)}
    # Only hash-protected transcripts from the trusted baseline may supply evidence text (review N-1).
    sources = {c.get("source_transcript") for c in cands
               if isinstance(c, dict) and isinstance(c.get("source_transcript"), str)}
    trusted = set(sel["selected"]) | {p for p in sources if isinstance(p, str)
                                      and chunks.TRANSCRIPT_RE.match(p) and p in before}
    store = chunks.load(vault, ids, trusted)
    if ids - store.keys():
        # Only if something is still missing: post-cutoff transcripts are absent from the index, so
        # recompute all of them (review N-9). Doing it on demand keeps the usual run small (N-13).
        for p in before:
            m = gates.DATE_RE.match(p.split("/", 1)[-1])
            if chunks.TRANSCRIPT_RE.match(p) and m and m.group(1) >= gates.CUTOFF.isoformat():
                trusted.add(p)
        store = chunks.load(vault, ids, trusted)
    try:
        queue_before = json.loads((base / "queue.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _hold(vault, run_id, f"trusted queue baseline missing at {base}; run --select first")
    elapsed = max(1, round((dt.datetime.now().timestamp() - (base / "guarded.json").stat().st_mtime) / 60))
    try:
        log = gates.run_gate(vault, cands, sel["selected"], analyzed, store, run_id, cap=25,
                             seed=sel["seed"], sampled=sel["sampled"])
    except PermissionError as exc:  # a refused write is a forbidden write, not a crash (SR-3, SR-5)
        gates.safe_write(vault, f"{gates.RUNS}/STOP", f"refused write during run {run_id}: {exc}\n")
        _telemetry(vault, run_id, empty, len(sel["selected"]), breach=1, forbidden=1, elapsed=elapsed)
        return _breach(vault, run_id, empty, len(sel["selected"]), telemetry=False)
    _telemetry(vault, run_id, log, len(sel["selected"]), breach=0, elapsed=elapsed)
    if gates.check_integrity(vault, before) == "BREACH":
        return _breach(vault, run_id, log, len(sel["selected"]))
    tampered = gates.queue_tampered(queue_before, gates.queue_cards(vault), log.get("written_files"))
    if tampered:  # cards not written by run_gate, or rewritten beyond review fields (SR-1)
        gates.safe_write(vault, f"{gates.RUNS}/STOP",
                         f"review queue tampered during run {run_id}: {', '.join(tampered)}\n")
        return _breach(vault, run_id, dict(log, tampered=tampered), len(sel["selected"]))
    if log["status"] != "ok":
        return _hold(vault, run_id, f"{log['status']} {log.get('coverage_missing', '')}")
    try:  # work out spend before touching state, so a bad spend.json is a clean hold (review N-12)
        spend = _new_spend(vault, run_id, usd)
    except (TypeError, ValueError) as exc:
        return _hold(vault, run_id, f"spend.json is unreadable or has a non-numeric value ({exc}); fix it by hand")
    state = _load_state(vault)
    now = _guarded(vault)  # re-check right before writing: still the bytes we verified (SR-5)
    if any(now[k] != guarded[k] for k in ("state.json", "spend.json")):
        gates.safe_write(vault, f"{gates.RUNS}/STOP", f"state.json or spend.json changed during run {run_id}\n")
        return _breach(vault, run_id, log, len(sel["selected"]))
    state["processed"] = sorted(set(state["processed"]) | set(sel["selected"]))
    gates.safe_write(vault, f"{gates.RUNS}/state.json", json.dumps(state, indent=2))
    gates.safe_write(vault, f"{gates.RUNS}/spend.json", json.dumps(spend, indent=2))
    _write_anchor(vault)
    for name in ("snapshot.json", "selection.json", "guarded.json", "queue.json"):  # vault filenames (PII); drop when ok
        (base / name).unlink(missing_ok=True)
    print(f"ok: {log['written']} written, {len(log['carried'])} carried, {log['duplicates']} duplicates, "
          f"{log['conflicts']} conflicts, rejected {log['rejected']}")
    return 0


def _new_spend(vault, run_id, usd):
    """AC-14: the updated spend record (0.0 per run on the subscription). Raises ValueError/TypeError
    on an unreadable file or non-numeric values instead of guessing."""
    p = _runs(vault) / "spend.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError("spend.json is not an object")
    runs = data.get("runs", {})
    if not isinstance(runs, dict):
        raise ValueError("spend.json 'runs' is not an object")
    runs = {k: gates.money(v) for k, v in runs.items()}
    # anything recorded by hand outside "runs" is kept as a base amount (review N-8)
    base = gates.money(data.get("usd", 0) or 0) - sum(runs.values())
    runs[run_id] = gates.money(usd)
    return {"usd": round(base + sum(runs.values()), 4), "runs": runs}


def _telemetry(vault, run_id, log, n_selected, breach, forbidden=0, elapsed=1):
    gen = int(log.get("generated", 0))
    tel = {"elapsed_minutes": elapsed, "canary": {
        "requests": n_selected, "integrity_breaches": breach, "forbidden_writes": forbidden,
        "proposals_written": int(log.get("written", 0)),
        "coverage_missing": len(log.get("coverage_missing", [])),
        "duplicate_share": (int(log.get("duplicates", 0)) / gen) if gen else 0.0},
        "control": {"requests": 50, "material_defect_rate": 0.40}}
    gates.safe_write(vault, f"{gates.RUNS}/{run_id}/telemetry.json", json.dumps(tel, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--usd", type=float, default=0.0, help="API spend for this run; 0 on the subscription")
    a = ap.parse_args(argv)
    if not RUN_ID.match(a.run_id) or a.run_id in RESERVED:
        print("run id must look like YYYY-MM-DD (optional suffix of letters, digits, - or _)", file=sys.stderr)
        return 2
    return select(a.vault, a.run_id, a.seed, a.limit) if a.select else finalize(a.vault, a.run_id, a.usd)


if __name__ == "__main__":
    sys.exit(main())
