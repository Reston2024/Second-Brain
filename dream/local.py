"""Machine-local settings that must never be committed.

Read from `dream/local.toml` (git-ignored) or environment variables, env winning:

    vault    = "D:/path/to/your/vault"     # or DREAM_VAULT
    speakers = ["YourName"]                # or DREAM_SPEAKERS="YourName,Other"

`speakers` lists extra transcript speaker labels (the `## <Name> — <timestamp>` headings
your exporter writes). They are added to the built-in labels, so chunk ids match the
vault index exactly. See `dream/local.example.toml`.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

LOCAL_FILE = Path(__file__).with_name("local.toml")
BUILTIN_SPEAKERS = ("Claude", "ChatGPT", "Human", "Assistant")


def load() -> dict:
    data: dict = {}
    if LOCAL_FILE.is_file():
        with LOCAL_FILE.open("rb") as fh:
            data = tomllib.load(fh)
    if os.environ.get("DREAM_VAULT"):
        data["vault"] = os.environ["DREAM_VAULT"]
    if os.environ.get("DREAM_SPEAKERS"):
        data["speakers"] = [s.strip() for s in os.environ["DREAM_SPEAKERS"].split(",") if s.strip()]
    return data


def speakers() -> tuple[str, ...]:
    extra = [s for s in load().get("speakers", []) if isinstance(s, str) and s.strip()]
    return tuple(dict.fromkeys([*extra, *BUILTIN_SPEAKERS]))


def vault() -> str | None:
    v = load().get("vault")
    return v if isinstance(v, str) and v.strip() else None
