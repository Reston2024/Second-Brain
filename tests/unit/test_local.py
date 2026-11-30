"""Machine-local settings: the owner's speaker label and vault path come from
dream/local.toml or env, never from committed files."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dream import local  # noqa: E402

T = "---\nsource_conversation_id: x\n---\n## Pat — 2026-12-02T09:00\n\nHello there from the owner.\n\n## Claude — 2026-12-02T09:01\n\nHi.\n"


def _chunks_with(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("DREAM_SPEAKERS", raising=False)
    else:
        monkeypatch.setenv("DREAM_SPEAKERS", value)
    monkeypatch.setattr(local, "LOCAL_FILE", Path("/nonexistent/local.toml"))
    from dream import chunks
    return importlib.reload(chunks)


def test_owner_label_from_env_is_parsed(monkeypatch):
    c = _chunks_with(monkeypatch, "Pat")
    assert [m.group(1) for m in c.MSG.finditer(T.split("---\n", 2)[2])] == ["Pat", "Claude"]


def test_unknown_label_is_not_a_message_without_config(monkeypatch):
    c = _chunks_with(monkeypatch, None)
    assert [m.group(1) for m in c.MSG.finditer(T)] == ["Claude"]


def test_builtins_always_present(monkeypatch):
    monkeypatch.delenv("DREAM_SPEAKERS", raising=False)
    monkeypatch.setattr(local, "LOCAL_FILE", Path("/nonexistent/local.toml"))
    assert set(local.BUILTIN_SPEAKERS) <= set(local.speakers())


def test_vault_from_env(monkeypatch):
    monkeypatch.setenv("DREAM_VAULT", "/tmp/v")
    assert local.vault() == "/tmp/v"


def teardown_module():
    from dream import chunks
    importlib.reload(chunks)
