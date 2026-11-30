"""Transcript chunker ported from the vault's `_meta/tools/build_index.py`.

Chunk ids must equal the live index's ids for the same file, so this mirrors
`front`, `split_long`, `chunk_transcript` and the id key exactly:
    sha1(f"{folder}/{fn}|{seq}|{off}|{k}|{txt}")[:16]
Run `python dream/parity.py <vault>` on the owner's PC to prove parity against the index.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from dream import local

FM = re.compile(r'^---\n(.*?)\n---\n', re.S)
# Speaker labels: built-ins plus the owner's own label from dream/local.toml (never committed).
MSG = re.compile(r'^#{2,3} (' + "|".join(map(re.escape, local.speakers())) + r')\s*[—-]\s*(\S+)\s*$', re.M)
MAX_CHARS = 2400
MIN_CHARS_MSG = 1
SIDECAR = "_meta/dream-runs/chunks.jsonl"
TRANSCRIPT_RE = re.compile(r"^Conversations/[^/\\]+\.md$")


def front(text):
    m = FM.match(text)
    if not m:
        return {}, text
    fm = dict(re.findall(r'^([a-z_]+):[ \t]*(.*)$', m.group(1), re.M))
    return {k: v.strip().strip('"\'') for k, v in fm.items()}, text[m.end():]


def split_long(s, cap=MAX_CHARS):
    """(offset, text) windows of at most cap chars, each a contiguous substring."""
    if len(s) <= cap:
        return [(0, s)]
    out, i = [], 0
    while i < len(s):
        if len(s) - i <= cap:
            out.append((i, s[i:]))
            break
        window_end, floor, cut = i + cap, i + cap // 2, -1
        for sep in ('\n\n', '\n', ' '):
            cut = s.rfind(sep, floor, window_end)
            if cut != -1:
                cut += len(sep)
                break
        if cut == -1:
            cut = window_end
        out.append((i, s[i:cut]))
        i = cut
    return out


def chunk_transcript(body):
    marks = list(MSG.finditer(body))
    if not marks:
        for off, p in split_long(body):
            yield ('unknown', 0, off, p)
        return
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        raw = body[start:end]
        seg = raw.strip()
        if len(seg) < MIN_CHARS_MSG:
            continue
        base = start + (len(raw) - len(raw.lstrip()))
        for off, p in split_long(seg):
            yield (m.group(1).lower(), i, base + off, p)


def chunk_file(vault, rel):
    """Rows for one transcript, keyed exactly as the index keys them."""
    rel = rel.replace("\\", "/")
    folder, fn = rel.split("/", 1)
    with open(Path(vault) / rel, encoding="utf-8", errors="replace") as fh:  # text mode, like the index
        fm, body = front(fh.read())
    rows = []
    for k, (who, seq, off, txt) in enumerate(chunk_transcript(body)):
        cid = hashlib.sha1(f'{folder}/{fn}|{seq}|{off}|{k}|{txt}'.encode()).hexdigest()[:16]
        rows.append({"chunk_id": cid, "path": rel, "speaker": who, "seq": seq,
                     "char_offset": off, "text": txt,
                     "conversation_id": fm.get("source_conversation_id", "")})
    return rows


def load(vault, ids, transcripts):
    """Trusted chunk text for ids: rows recomputed from protected transcripts plus the live index
    (read-only). The sidecar file is never trusted: the model can write it (review F-1)."""
    ids = {i for i in ids if isinstance(i, str)}
    found = {}
    for rel in sorted(set(transcripts)):
        if not isinstance(rel, str) or not TRANSCRIPT_RE.match(rel):
            continue  # only plain Conversations/<file>.md, never '..' or subfolders (review N-1)
        p = Path(vault) / rel
        if p.is_file() and not p.is_symlink():
            for row in chunk_file(vault, rel):
                if row["chunk_id"] in ids:
                    found[row["chunk_id"]] = row["text"]
    missing = sorted(ids - found.keys())
    db = Path(vault) / "_meta" / "index" / "vault.duckdb"
    if missing and db.is_file():
        import duckdb  # lazy: only on the owner's PC
        con = duckdb.connect(str(db), read_only=True)
        try:
            found.update(transcript_rows(con.execute(
                "SELECT chunk_id, path, text FROM chunks WHERE chunk_id IN (SELECT unnest(?))", [missing]).fetchall()))
        finally:
            con.close()
    return found


def transcript_rows(rows) -> dict:
    """Index rows usable as evidence: raw transcripts only, never derived notes (security review SR-6)."""
    return {cid: text for cid, path, text in rows if isinstance(path, str) and TRANSCRIPT_RE.match(path)}
