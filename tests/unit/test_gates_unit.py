"""Unit tests for dream/gates.py helpers (not frozen; written before the code)."""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dream import gates  # noqa: E402


def test_normalize_collapses_whitespace_and_applies_nfc():
    decomposed = unicodedata.normalize("NFD", "café\t  au\n lait ")
    assert gates.normalize(decomposed) == "café au lait"


def test_normalize_is_case_sensitive():
    assert gates.normalize("Vault") != gates.normalize("vault")


@pytest.mark.parametrize("bad", ["../x.md", "a/../../x.md", "/etc/passwd", "C:/Users/x.md", "C:\\Users\\x.md", ""])
def test_rel_refuses_escapes_and_absolute_paths(tmp_path, bad):
    with pytest.raises(PermissionError):
        gates.rel_path(tmp_path, bad)


def test_rel_accepts_plain_relative_paths(tmp_path):
    assert gates.rel_path(tmp_path, "20-Projects\\Note.md") == "20-Projects/Note.md"


def test_safe_write_refuses_g2_in_subfolder(tmp_path):
    with pytest.raises(PermissionError):
        gates.safe_write(tmp_path, "70-Connections/sub/G2-x.md", "x")


def test_slug_is_ascii_and_unique(tmp_path):
    (tmp_path / "70-Connections").mkdir()
    (tmp_path / "70-Connections" / "G2-conflict-agpl.md").write_text("x")
    assert gates.unique_slug(tmp_path, "CONFLICT: AGPL", taken=set()) == "conflict-agpl-2"
    assert gates.unique_slug(tmp_path, "Café — links", taken=set()) == "cafe-links"
