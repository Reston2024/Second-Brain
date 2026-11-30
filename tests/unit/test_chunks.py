"""Unit tests for dream/chunks.py: a port of the vault index's transcript chunker.

The real parity check (ids equal to the live index) runs on the owner's PC via
`python dream/parity.py`; these tests pin the algorithm's shape.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dream import chunks  # noqa: E402

TRANSCRIPT = """---
source_conversation_id: abc
---
# Title

## Human — 2026-12-01T10:00

First question about the vault.

## Claude — 2026-12-01T10:01

An answer that is long enough to keep.
"""


def test_chunks_follow_message_headers_and_index_key_format(tmp_path):
    p = tmp_path / "Conversations" / "2026-12-01 Test [abcd].md"
    p.parent.mkdir()
    p.write_text(TRANSCRIPT, encoding="utf-8")
    rows = chunks.chunk_file(tmp_path, "Conversations/2026-12-01 Test [abcd].md")
    assert [r["speaker"] for r in rows] == ["human", "claude"]
    first = rows[0]
    key = f"Conversations/2026-12-01 Test [abcd].md|{first['seq']}|{first['char_offset']}|0|{first['text']}"
    assert first["chunk_id"] == hashlib.sha1(key.encode()).hexdigest()[:16]
    assert first["text"] == "First question about the vault."


def test_split_long_windows_are_contiguous():
    s = ("word " * 1200).strip()
    parts = chunks.split_long(s)
    assert "".join(t for _, t in parts) == s
    assert all(len(t) <= chunks.MAX_CHARS for _, t in parts)


def test_file_without_message_headers_is_one_unknown_chunk(tmp_path):
    p = tmp_path / "Conversations" / "2026-12-02 Plain.md"
    p.parent.mkdir()
    p.write_text("just text", encoding="utf-8")
    rows = chunks.chunk_file(tmp_path, "Conversations/2026-12-02 Plain.md")
    assert len(rows) == 1 and rows[0]["speaker"] == "unknown"
