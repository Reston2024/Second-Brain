"""Deterministic gates for the dream pass (SP-001).

The model proposes candidate JSON; this module alone decides what may be written.
No network, no model calls, no eval. Writes only new 70-Connections/G2-*.md files and
files under _meta/dream-runs/.
"""
from __future__ import annotations

import collections
import datetime as dt
import fnmatch
import hashlib
import json
import os
import random
import re
import unicodedata
from pathlib import Path, PurePosixPath

import yaml

CUTOFF = dt.date(2026, 11, 30)
QUEUE = "70-Connections"
RUNS = "_meta/dream-runs"
PARA = ["00-Inbox", "10-Areas", "20-Projects", "30-Resources", "50-Entities", "90-Archive"]
PROTECTED = ["Conversations", "Conversations-GPT", "60-Traces", "00-Inbox", "10-Areas", "20-Projects",
             "30-Resources", "40-Hubs", "50-Entities", "90-Archive", QUEUE, "_meta/index",
             # code-bearing paths a model could use to run code when a note opens (security review S-3);
             # .obsidian/workspace*.json changes on every click, so only plugins and snippets are hashed
             ".obsidian/plugins", ".obsidian/snippets", "_meta/tools"]
GENERATOR = "G2-dream"
MIN_QUOTE = 40
CHUNK_RE = re.compile(r"^[0-9a-f]{16}$")
DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}) ")
REQUIRED = ["title", "kind", "target", "claim", "evidence", "counter_evidence", "apply_action"]
KINDS = {"new-link", "correction", "conflict"}
CARRIED = f"{RUNS}/carried.json"
WARNING = ("> [!warning] Machine-generated proposal, not a finding\n"
           "> Nothing here has been reviewed. It is a lead produced by the dream pass, and the\n"
           "> counter-evidence below is part of the candidate, not an afterthought.")
CONTROL = {"defect_rate": 0.40, "n": 50, "date": "2026-09-11",
           "note": "Historical control, not a parallel arm: differences may reflect different transcripts."}


# ---- small helpers -----------------------------------------------------------
def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "")).strip()


MAX_TITLE, MAX_TEXT = 200, 2000
_INERT = [("\\", "\\\\"), ("`", "\\`"), ("~", "\\~"), ("<", "&lt;"), ("[", "\\["), ("]", "\\]"),
          ("%%", "%\\%"), ("{{", "{\\{"), ("::", ":\\:"), ("#", "\\#")]


def inert(text: str, limit: int = MAX_TEXT) -> str:
    """Model or transcript text made safe to render in Obsidian (security review S-1): one line,
    length-capped, with code spans and backtick/tilde fences, HTML, Templater tags, wikilinks,
    embeds, Markdown links, comments, template braces, Dataview inline fields and tags escaped so
    they show as plain text. Bare URLs may still auto-link (a click, never an automatic load)."""
    t = normalize(text)
    if len(t) > limit:
        t = t[:limit - 1].rstrip() + "…"
    for a, b in _INERT:
        t = t.replace(a, b)
    return re.sub(r"^([#>\-+*|=])", r"\\\1", t)


def rel_path(vault, rel: str) -> str:
    """A safe vault-relative POSIX path; refuses absolute paths and escapes."""
    r = (rel or "").replace("\\", "/")
    if not r or r.startswith("/") or re.match(r"^[A-Za-z]:", r):
        raise PermissionError(f"not a vault-relative path: {rel!r}")
    parts = PurePosixPath(r).parts
    if ".." in parts:
        raise PermissionError(f"path escapes the vault: {rel!r}")
    return str(PurePosixPath(*parts))


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        return {}
    try:
        data = yaml.safe_load(text[4:end]) or {}
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _as_date(v):
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---- write boundary (AC-10) and integrity (AC-9) -------------------------------
def _is_link(p: Path) -> bool:
    return p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction())


def _no_links(vault: Path, rel: str) -> None:
    """Refuse if the vault root's children on the path, or the target, are links/junctions."""
    cur = vault
    for part in PurePosixPath(rel).parts:
        cur = cur / part
        if _is_link(cur):
            raise PermissionError(f"dream pass will not write through a link: {cur}")
    real_vault = Path(os.path.realpath(vault))
    real_target = Path(os.path.realpath(vault / rel))
    if real_vault != real_target and real_vault not in real_target.parents:
        raise PermissionError(f"write resolves outside the vault: {rel}")


def safe_write(vault, rel: str, text: str) -> None:
    vault = Path(vault)
    rel = rel_path(vault, rel)
    is_queue = fnmatch.fnmatch(rel, f"{QUEUE}/G2-*.md") and rel.count("/") == 1
    if not (rel.startswith(RUNS + "/") or is_queue):
        raise PermissionError(f"dream pass may not write {rel}")
    _no_links(vault, rel)
    target = vault / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    _no_links(vault, rel)  # re-check after creating folders
    if is_queue:
        try:  # queue files are create-only (O_EXCL): never overwrite, never follow a planted file
            with open(target, "x", encoding="utf-8") as fh:
                fh.write(text)
        except FileExistsError:
            raise PermissionError(f"dream pass never overwrites {rel}") from None
        return
    # run files: write a fresh temp file and atomically replace, so a hard link planted at the
    # target is broken instead of written through (review N-3)
    for _ in range(5):
        tmp = target.with_name(f".{target.name}.{os.getpid()}.{os.urandom(6).hex()}.tmp")
        try:
            with open(tmp, "x", encoding="utf-8") as fh:
                fh.write(text)
            break
        except FileExistsError:
            continue
    else:
        raise PermissionError(f"could not create a temp file for {rel}")
    try:
        os.replace(tmp, target)
    except OSError:
        tmp.unlink(missing_ok=True)  # never leave a stray temp file behind (review N-13)
        raise


def _is_queue_card(rel: str) -> bool:
    """A top-level 70-Connections/G2-*.md card (excluded from the snapshot by owner decision F-7).
    fnmatch's * also crosses '/', so nested paths are checked explicitly (second pass CR-7)."""
    return rel.count("/") == 1 and fnmatch.fnmatch(rel, f"{QUEUE}/G2-*.md")


_REVIEW_FIELDS = re.compile(r"^(connection_status|review_status):.*$", re.M)


def queue_cards(vault) -> dict:
    """Hashes of the top-level G2 cards with the owner's review fields masked (second pass SR-1).
    F-7 keeps cards out of the snapshot so reviewing never trips a breach; this lets finalize
    still prove that only run_gate added cards and nobody else rewrote one."""
    q = Path(vault) / QUEUE
    out = {}
    for p in sorted(q.glob("G2-*.md")) if q.is_dir() else []:
        if p.is_file():
            masked = _REVIEW_FIELDS.sub(r"\1: -", p.read_text(encoding="utf-8", errors="replace"))
            out[f"{QUEUE}/{p.name}"] = hashlib.sha256(masked.encode("utf-8")).hexdigest()
    return out


def queue_tampered(before: dict, after: dict, written) -> list:
    """Cards that are new but not written by run_gate, or whose content changed beyond review fields.
    Deleted cards are fine: deleting is how the owner discards a proposal."""
    written = set(written or [])
    return sorted(rel for rel, h in after.items()
                  if (rel not in before and rel not in written) or (rel in before and before[rel] != h))


def snapshot(vault) -> dict:
    vault = Path(vault)
    out = {}
    for top in PROTECTED:
        base = vault / top
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(vault).as_posix()
            if _is_queue_card(rel):
                continue
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def check_integrity(vault, before: dict) -> str:
    if snapshot(vault) == before:
        return "ok"
    safe_write(vault, f"{RUNS}/STOP", f"integrity breach detected {dt.datetime.now().isoformat()}\n")
    return "BREACH"


# ---- selection (AC-1, AC-2) -------------------------------------------------------
def select_transcripts(vault, cutoff=CUTOFF, state=None) -> list:
    vault = Path(vault)
    done = set((state or {}).get("processed", []))
    out = []
    folder = vault / "Conversations"
    for p in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        m = DATE_RE.match(p.name)
        if not m or _as_date(m.group(1)) is None or _as_date(m.group(1)) < cutoff:
            continue
        rel = f"Conversations/{p.name}"
        if rel not in done:
            out.append(rel)
    return out


def sample_seed_notes(vault, n=10, seed=0) -> list:
    vault = Path(vault)
    pool = []
    for top in PARA:
        base = vault / top
        if base.is_dir():
            for p in sorted(base.rglob("*.md")):
                if read_frontmatter(p).get("maturity") == "seed":
                    pool.append(p.relative_to(vault).as_posix())
    pool.sort()
    return random.Random(seed).sample(pool, k=min(n, len(pool)))


# ---- validation (AC-3, AC-4, AC-5, AC-15) -----------------------------------------
def _nonempty_str(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_candidate(cand: dict, chunks: dict, existing=None):
    if not isinstance(cand, dict) or any(k not in cand for k in REQUIRED):
        return False, "bad-schema"
    if not all(_nonempty_str(cand.get(k)) for k in ("title", "kind", "target", "claim", "counter_evidence",
                                                      "apply_action")):
        return False, "bad-schema"
    if cand["kind"] not in KINDS:
        return False, "bad-schema"
    ev = cand.get("evidence")
    if not isinstance(ev, list) or not ev or not all(
            isinstance(e, dict) and isinstance(e.get("chunk_id"), str) and isinstance(e.get("quote"), str)
            for e in ev):
        return False, "bad-schema"
    src = cand.get("source_transcript", "")
    if src is not None and not isinstance(src, str):
        return False, "bad-schema"
    if cand["apply_action"] != "flag-only":
        return False, "forbidden-action"
    try:
        rel_path(None, cand["target"])
        if src:
            rel_path(None, src)
    except PermissionError:
        return False, "forbidden-action"
    for e in ev:
        cid = e["chunk_id"]
        if not CHUNK_RE.match(cid) or cid not in chunks:
            return False, "unknown-chunk"
    for e in ev:
        q = normalize(str(e.get("quote", "")))
        if len(q) < MIN_QUOTE:
            return False, "quote-too-short"
        if q not in normalize(chunks[e["chunk_id"]]):
            return False, "quote-not-in-chunk"
    return True, None


# ---- rendering (AC-6) -----------------------------------------------------------
def unique_slug(vault, title: str, taken: set) -> str:
    ascii_ = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")[:60] or "proposal"
    slug, i = base, 1
    while slug in taken or (Path(vault) / QUEUE / f"G2-{slug}.md").exists():
        i += 1
        slug = f"{base}-{i}"
    taken.add(slug)
    return slug


def render_note(cand: dict, run_id: str) -> str:
    fm = {
        "title": inert(cand["title"], MAX_TITLE), "type": "connection-candidate", "connection_status": "pending",
        "generator": GENERATOR, "generated": dt.date.today().isoformat(), "confidence": "medium",
        "apply_action": "flag-only", "kind": cand["kind"], "target": cand["target"],
        "evidence": [{"chunk_id": e["chunk_id"], "quote": normalize(e["quote"])} for e in cand["evidence"]],
        "dream_run": run_id, "source_conversation_id": "n/a",
        "source_conversation_title": "(machine-generated candidate — evidence is cited below)",
        "source_transcript": cand.get("source_transcript", ""),
        "tags": ["connection-candidate", "g2"], "review_status": "needs-review",
    }
    claims = cand.get("claims") or [cand["claim"]]
    body = [f"# {inert(cand['title'], MAX_TITLE)}", "", WARNING, "", "## The claim"]
    body += [f"- {inert(c)}" for c in claims] if len(claims) > 1 else [inert(claims[0])]
    body += ["", "## Evidence"]
    for e in cand["evidence"]:
        body += [f"> {inert(e['quote'])}", f"> — chunk {inert(e['chunk_id'], 32)}", ""]
    body += ["## Counter-evidence", inert(cand["counter_evidence"]), ""]
    return "---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n" + "\n".join(body)


# ---- pipeline (AC-6, 7, 8, 11, 12, 13) ---------------------------------------------
def _existing_keys(vault: Path) -> set:
    keys = set()
    q = vault / QUEUE
    for p in sorted(q.glob("*.md")) if q.is_dir() else []:
        fm = read_frontmatter(p)
        ids = frozenset(str(e.get("chunk_id")) for e in (fm.get("evidence") or []) if isinstance(e, dict))
        if fm.get("target") and ids:
            try:
                keys.add((rel_path(None, str(fm["target"])), ids))
            except PermissionError:
                keys.add((str(fm["target"]), ids))
    return keys


def _target(c) -> str:
    return rel_path(None, c["target"])


def _key(c):
    return (_target(c), frozenset(e["chunk_id"] for e in c["evidence"]))


def load_carried(vault) -> list:
    p = Path(vault) / CARRIED
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def _merge_conflict(group: list) -> dict:
    seen, evidence = set(), []
    for c in group:
        for e in c["evidence"]:
            k = (e["chunk_id"], normalize(e["quote"]))
            if k not in seen:
                seen.add(k)
                evidence.append(e)
    return {"title": f"CONFLICT: {group[0]['target']}", "kind": "conflict", "target": group[0]["target"],
            "claim": " | ".join(c["claim"] for c in group), "claims": [c["claim"] for c in group],
            "evidence": evidence, "apply_action": "flag-only",
            "counter_evidence": "Claims disagree; the dream pass does not choose. "
                                + " ".join(normalize(c["counter_evidence"]) for c in group),
            "source_transcript": group[0].get("source_transcript", "")}


def run_gate(vault, candidates, selected, analyzed, chunks, run_id, cap=25, seed=None, sampled=None) -> dict:
    vault = Path(vault)
    log = {"run_id": run_id, "selected": list(selected), "analyzed": list(analyzed), "seed": seed,
           "sampled": list(sampled or []), "generated": len(candidates), "rejected": {}, "written": 0,
           "written_files": [], "carried": [], "duplicates": 0, "conflicts": 0, "status": "ok"}
    missing = sorted(set(selected) - set(analyzed))
    if missing:
        log.update(status="failed-coverage", coverage_missing=missing)
        safe_write(vault, f"{RUNS}/{run_id}.json", json.dumps(log, indent=2))
        return log
    rejected = collections.Counter()
    valid = []
    for c in candidates:
        ok, reason = validate_candidate(c, chunks)
        if ok:
            valid.append({k: v for k, v in c.items() if k != "claims"})  # only _merge_conflict sets claims (N-6)
        else:
            rejected[reason] += 1
    existing, seen_in_run, unique = _existing_keys(vault), set(), []
    for c in valid:
        if _key(c) in existing or (_key(c), normalize(c["claim"])) in seen_in_run:
            log["duplicates"] += 1
            continue
        seen_in_run.add((_key(c), normalize(c["claim"])))
        unique.append(c)
    groups = collections.OrderedDict()
    for c in unique:
        c = dict(c, target=_target(c))
        groups.setdefault(c["target"], []).append(c)
    final = []
    for group in groups.values():
        if len({normalize(c["claim"]) for c in group}) > 1:
            final.append(_merge_conflict(group))
            log["conflicts"] += 1
        else:
            final.extend(group)
    taken = set()
    for c in final[:cap]:
        rel = f"{QUEUE}/G2-{unique_slug(vault, c['title'], taken)}.md"
        safe_write(vault, rel, render_note(c, run_id))
        log["written_files"].append(rel)
    log["written"] = len(log["written_files"])
    log["carried"] = [{"title": c["title"], "target": c["target"]} for c in final[cap:]]
    # full candidates are kept so the next run re-validates and writes them (AC-7: none dropped)
    safe_write(vault, CARRIED, json.dumps(final[cap:], indent=2))
    log["rejected"] = dict(rejected)
    safe_write(vault, f"{RUNS}/{run_id}.json", json.dumps(log, indent=2))
    return log


# ---- stop rules (AC-14) and report (AC-16) -------------------------------------------
def _g2_notes(vault: Path):
    q = vault / QUEUE
    for p in sorted(q.glob("G2-*.md")) if q.is_dir() else []:
        fm = read_frontmatter(p)
        if fm.get("generator") == GENERATOR:
            yield fm


def preflight(vault, budget_cap_usd, today):
    vault = Path(vault)
    if (vault / RUNS / "STOP").exists():
        return False, f"STOP file present ({RUNS}/STOP); remove it after reviewing the breach"
    stale = sum(1 for fm in _g2_notes(vault) if fm.get("connection_status") == "pending"
                and _as_date(fm.get("generated")) and (today - _as_date(fm.get("generated"))).days > 28)
    if stale > 100:
        return False, f"{stale} proposals unreviewed for more than 28 days; review the queue first"
    spend = vault / RUNS / "spend.json"
    try:
        cap = money(budget_cap_usd)
        data = json.loads(spend.read_text(encoding="utf-8")) if spend.is_file() else {}
        usd = money(data.get("usd", 0) if isinstance(data, dict) else "bad")
    except (TypeError, ValueError) as exc:
        return False, f"spend.json or the budget cap is unreadable ({exc}); fix it by hand"
    if usd >= cap:
        return False, f"budget cap reached: spend ${usd:.2f} of ${cap:.2f}"
    return True, "ok"


def money(value) -> float:
    """A dollar amount: finite and not negative. NaN, infinity, negatives and text raise
    ValueError, because any of them would let spend slip past the budget cap (review N-19)."""
    if isinstance(value, bool):
        raise ValueError(f"not an amount: {value!r}")
    amount = float(value)
    if amount != amount or amount in (float("inf"), float("-inf")) or amount < 0:
        raise ValueError(f"not a finite, non-negative amount: {value!r}")
    return amount


def report(vault) -> dict:
    vault = Path(vault)
    counts = collections.Counter(fm.get("connection_status", "pending") for fm in _g2_notes(vault))
    acc, rej = counts.get("accepted", 0) + counts.get("applied", 0), counts.get("rejected", 0)
    generated = duplicates = 0
    runs = vault / RUNS
    for p in sorted(runs.glob("*.json")) if runs.is_dir() else []:
        try:
            log = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(log, dict) and "generated" in log:
            try:  # run logs sit in a model-writable folder; skip a malformed one (SR-6)
                g, d = int(log.get("generated", 0)), int(log.get("duplicates", 0))
            except (TypeError, ValueError):
                continue
            generated, duplicates = generated + g, duplicates + d
    return {"accepted": acc, "rejected": rej, "pending": counts.get("pending", 0),
            "accept_rate": (acc / (acc + rej)) if (acc + rej) else None,
            "duplicate_share": (duplicates / generated) if generated else None,
            "control": dict(CONTROL)}
