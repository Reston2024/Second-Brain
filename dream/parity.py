#!/usr/bin/env python3
"""Parity check (owner's PC only): recompute chunk ids for existing transcripts with
dream/chunks.py and require an exact match with the live index. Opens the index read-only.

    python dream/parity.py "<vault path from dream/local.toml>" [--files 25]

Exit 0 = every recomputed (id, text) pair exists in the index and every index row for those
files was recomputed. Exit 1 = mismatch (do not run the dream pass; the spec's chunk store is wrong).
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dream import chunks  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("vault")
    ap.add_argument("--files", type=int, default=25)
    ap.add_argument("--seed", type=int, default=20261130)
    a = ap.parse_args(argv)
    import duckdb
    vault = Path(a.vault)
    files = sorted(p.name for p in (vault / "Conversations").glob("*.md"))
    pick = random.Random(a.seed).sample(files, k=min(a.files, len(files)))
    con = duckdb.connect(str(vault / "_meta/index/vault.duckdb"), read_only=True)
    bad = 0
    try:
        for fn in pick:
            rel = f"Conversations/{fn}"
            mine = {(r["chunk_id"], r["text"]) for r in chunks.chunk_file(vault, rel)}
            theirs = set(con.execute("SELECT chunk_id, text FROM chunks WHERE path = ?", [rel]).fetchall())
            if mine != theirs:
                bad += 1
                print(f"MISMATCH {rel}: ours {len(mine)} rows, index {len(theirs)} rows, "
                      f"common {len(mine & theirs)}")
    finally:
        con.close()
    print(f"parity: {len(pick) - bad}/{len(pick)} files identical")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
