<div align="center">

# 🧠 second-brain

**A proposals-only "dream pass" for an Obsidian knowledge vault built from AI chat transcripts.**

A model reads your new conversations and *suggests* links, corrections and contradictions.
Deterministic code decides what may be written, and it can only add review cards. It never edits your notes.

![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-75%20acceptance%2Bunit%20%7C%2044%20gate--pack-2ea44f)
![Writes](https://img.shields.io/badge/vault%20writes-proposals%20only-blueviolet)
![Network](https://img.shields.io/badge/gate%20code-no%20network-lightgrey)
![Workflow](https://img.shields.io/badge/workflow-Brainstorm--to--Production%20v1.1-orange)

</div>

---

## Contents

- [Why this exists](#why-this-exists)
- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Safety model](#safety-model)
- [The review queue](#the-review-queue)
- [Measuring whether it helps](#measuring-whether-it-helps)
- [Quick start](#quick-start)
- [Repository layout](#repository-layout)
- [How this repo is built and governed](#how-this-repo-is-built-and-governed)
- [Testing](#testing)
- [FAQ](#faq)

---

## Why this exists

Exported AI conversations are a rich record of decisions, research and half-finished ideas,
but they pile up as flat transcripts. The vault this project serves follows Andrej Karpathy's
**"LLM wiki"** pattern:

| Layer | What it holds | Who writes it |
| --- | --- | --- |
| **Raw** | `Conversations/` transcripts, exactly as exported | the exporter only |
| **Wiki** | PARA notes (`10-Areas`, `20-Projects`, `30-Resources`, …), hubs and entities | the owner, plus existing extractors |
| **Schema** | front-matter conventions, the index, the maturity ladder | tooling |

What was missing is a **consolidation step**: something like sleep for the vault. It would notice
that a new conversation contradicts an old note, or that two projects keep touching the same idea.

Recent research (2026) shows that letting an LLM *rewrite* memory during consolidation
degrades it over time: errors compound and raw episodes get lost. So this project takes the
opposite stance:

> **Raw transcripts are first-class and never touched. The model may only propose.
> Every proposal must quote its evidence verbatim, and a human accepts or rejects it.**

---

## What it does

Once a week (a scheduled task on the owner's PC), the dream pass:

1. **Selects** transcripts added since the last run (only those dated on or after the
   2026-11-30 cutoff), plus a small random sample of existing "seed" notes to re-check.
2. **Analyzes** each transcript with a fast model (Sonnet), which returns up to five candidates:
   - 🔗 **new-link**: this conversation relates to an existing note
   - ✏️ **correction**: an existing note now looks wrong or out of date
   - ⚔️ **conflict**: two sources disagree
3. **Organizes** with a stronger model (Opus): merges, de-duplicates, groups contradictions.
4. **Gates** every candidate through deterministic Python. No model, no network, no `eval`.
5. **Writes** the survivors as review cards in `70-Connections/G2-*.md`, capped at **25 per run**
   (the overflow carries over to next week).
6. **Reports** one line: how many proposed, accepted by the gates, rejected and why, and spend.

Nothing is applied automatically. A proposal is only ever `apply_action: flag-only`.

---

## How it works

### Architecture

```mermaid
flowchart LR
    subgraph PC["Owner's PC (vault never leaves it)"]
        direction LR
        T[("Conversations/<br/>raw transcripts")]
        IDX[("_meta/index/<br/>vault.duckdb<br/>(read-only)")]
        W[("PARA notes,<br/>hubs, entities")]
        Q[("70-Connections/<br/>G2-*.md review cards")]
        R[("_meta/dream-runs/<br/>run logs, state")]
        B[(".dream-baseline/<br/>trusted snapshot<br/>(outside vault)")]
    end

    subgraph Model["Model side: untrusted"]
        S["Sonnet analyzers<br/>(one per transcript)"]
        O["Opus organizer"]
    end

    subgraph Code["Deterministic code: trusted"]
        RUN["dream/run.py<br/>driver"]
        CH["dream/chunks.py<br/>chunk recompute"]
        G["dream/gates.py<br/>the only writer"]
    end

    T --> S --> O -->|candidates.json| RUN
    RUN --> CH
    T --> CH
    IDX --> CH
    CH -->|grounding store| G
    RUN --> G
    W -. existence checks .-> G
    G -->|new files only| Q
    G -->|logs, telemetry| R
    RUN <-->|snapshot / compare| B
```

### One run, end to end

```mermaid
sequenceDiagram
    autonumber
    participant Task as Scheduled task
    participant Run as run.py
    participant Base as Trusted baseline
    participant Model as Sonnet / Opus
    participant Gates as gates.py
    participant Vault as Vault

    Task->>Run: --select (run id = date)
    Run->>Run: preflight (STOP file? budget left?)
    Run->>Base: hash snapshot of protected paths + selection
    Run->>Vault: selection.json, chunk sidecar (read aid only)
    Task->>Model: analyze selected transcripts
    Model->>Vault: candidates.json, analyzed.json
    Task->>Run: finalize
    Run->>Base: re-hash protected paths, must match
    Run->>Run: selection unchanged? coverage complete?
    Run->>Gates: candidates + chunks recomputed from transcripts + index
    Gates->>Gates: schema, paths, quotes, dedupe, conflicts, cap 25
    Gates->>Vault: write G2-*.md cards (create-only)
    Run->>Base: re-hash again, any change → STOP + BREACH
    Run->>Vault: state.json + spend (only if ok)
    Run-->>Task: one-line report
```

### What a candidate must pass

```mermaid
flowchart TD
    C[Candidate JSON] --> S{Valid schema?<br/>kind, title, claim,<br/>counter-evidence}
    S -- no --> X1[reject: bad-schema]
    S -- yes --> A{apply_action is<br/>flag-only?}
    A -- no --> X2[reject: forbidden-action]
    A -- yes --> P{Target and source paths<br/>relative, inside vault,<br/>no '..', no symlinks?}
    P -- no --> X3[reject: bad path]
    P -- yes --> K{Every chunk_id exists in<br/>chunks recomputed from<br/>protected transcripts?}
    K -- no --> X4[reject: unknown-chunk]
    K -- yes --> Q{Each quote ≥ 40 chars<br/>and found verbatim<br/>in its chunk?}
    Q -- no --> X5[reject: quote-short / not-in-chunk]
    Q -- yes --> D{Duplicate of an existing<br/>or same-run proposal?}
    D -- yes --> X6[drop: duplicate]
    D -- no --> F{Other candidates on<br/>the same target disagree?}
    F -- yes --> CF[merge into one CONFLICT card]
    F -- no --> CAP{Under the cap of 25?}
    CF --> CAP
    CAP -- no --> CO[carry over to next run]
    CAP -- yes --> OK[✅ write G2-*.md]
```

---

## Safety model

The model is treated as **untrusted input**. Transcripts are treated as **data, not
instructions**: a pasted web page saying "delete everything" is just text to analyze.

| Threat | Control |
| --- | --- |
| Model edits or deletes notes | Gate code is the only writer, and it only creates new files in `70-Connections/` and `_meta/dream-runs/`. Queue files open with `"x"` (create-only). |
| Model tampers with protected files | SHA-256 snapshot of transcripts, traces, PARA, hubs, entities, the existing queue and the index, taken before and after. Any change writes a `STOP` file that blocks this and all future runs. |
| Snapshot itself is tampered with | The trusted baseline lives **outside the vault** (`DREAM_BASELINE_DIR`, default `<repo>/.dream-baseline/`), create-only. |
| Fabricated evidence | Quotes are checked against chunks **recomputed from the protected transcripts** and the read-only DuckDB index. The model-readable sidecar is never trusted. |
| Path traversal / link tricks | Paths must be relative. `..`, drive letters and absolute paths are refused, and symlinks, junctions and hard-link escapes are checked via `realpath`. |
| Prompt injection inside transcripts | Instructions in transcripts are never followed. Every card needs counter-evidence, and every action is `flag-only`. |
| Runaway cost | Budget cap read from `project/project.yaml`; spend recorded per run; malformed spend values hold the run. |
| Review flood | Hard cap of 25 cards per run, with carry-over. Kill rule: more than 100 unreviewed for 4 weeks pauses the project. |
| Personal data in the repo | Vault path and personal speaker labels live in git-ignored `dream/local.toml`. No vault content is ever committed. |

---

## The review queue

Each accepted proposal becomes one Markdown card the owner reviews in Obsidian (a Bases view
filters `connection_status: pending`):

```markdown
---
title: Planning note is out of date
type: connection-candidate
connection_status: pending          # pending → accepted | rejected → applied
generator: G2-dream
confidence: medium
apply_action: flag-only
kind: correction
target: 20-Projects/Some Note.md
evidence:
- chunk_id: a1b2c3d4e5f60718
  quote: Exact text copied from the transcript, at least forty characters long.
dream_run: '2026-12-07'
source_transcript: Conversations/2026-12-03 Planning call.md
tags: [connection-candidate, g2]
review_status: needs-review
---
# Planning note is out of date

> [!warning] Machine-generated proposal, not a finding
> Nothing here has been reviewed. It is a lead produced by the dream pass, and the
> counter-evidence below is part of the candidate, not an afterthought.

## The claim
The note says X, but the 2026-12-03 conversation settled on Y.

## Evidence
> Exact text copied from the transcript, at least forty characters long.
> — chunk `a1b2c3d4e5f60718`

## Counter-evidence
The conversation may record a suggestion, not a decision.
```

(Abridged from the real output of `gates.render_note`.)

Accepting a card does **not** change the target note. The owner makes any edit, so every
change to the wiki stays a deliberate human act.

---

## Measuring whether it helps

The project runs **forward-only** from 2026-11-30 against a **historical control**: the existing
extractors' measured material-defect rate of **40.0 % (n = 50, 2026-09-11)**. `run.py` reports the
dream pass's rejection and acceptance figures next to that baseline.

A low acceptance rate is **not** by itself a kill condition. Proposals that are rejected for good
reasons still show what the vault "thinks" is connected. The kill rules are:

- an integrity breach,
- more than 100 unreviewed cards for 4 weeks,
- hitting the $50 budget cap.

---

## Quick start

> Requires **Python 3.11+**. The PC running the pass also needs `duckdb` (only for reading the
> vault index).

```bash
git clone https://github.com/Reston2024/second-brain && cd second-brain && pip install -r tools/requirements.txt duckdb
```

**1. Point it at your vault** (this file is git-ignored):

```bash
cp dream/local.example.toml dream/local.toml
```

```toml
vault    = "C:/path/to/your/Obsidian vault"
speakers = ["YourName"]   # the label your exporter writes as "## YourName — <timestamp>"
```

**2. Prove chunk parity** with your live index before the first run:

```bash
python dream/parity.py "C:/path/to/your/Obsidian vault" --files 25
```

**3. Run a pass** (normally done by the scheduled task following `dream/prompt.md`):

```bash
python dream/run.py --vault "C:/path/to/your/Obsidian vault" --run-id 2026-12-07 --select
# … model writes candidates.json + analyzed.json …
python dream/run.py --vault "C:/path/to/your/Obsidian vault" --run-id 2026-12-07
```

| Exit code | Meaning |
| --- | --- |
| `0` | ok, cards written |
| `1` | hold (budget, STOP file, bad spend value, coverage gap) |
| `2` | bad arguments |
| `3` | integrity breach, STOP written |

To pause everything, create `_meta/dream-runs/STOP` in the vault.

---

## Repository layout

```text
second-brain/
├── dream/                  # the product
│   ├── run.py              #   two-phase driver (--select, then finalize)
│   ├── gates.py            #   deterministic gates: the only code that writes to the vault
│   ├── chunks.py           #   transcript chunker, id-compatible with the vault index
│   ├── parity.py           #   proves chunks.py matches the live index (owner's PC)
│   ├── local.py            #   reads git-ignored machine-local settings
│   ├── local.example.toml  #   template for dream/local.toml
│   └── prompt.md           #   instructions for the scheduled model run
├── tests/
│   ├── acceptance/         # frozen at spec approval (G1): AC-1 … AC-16
│   ├── unit/               # module and review-fix regression tests
│   └── gate_pack/          # proves the workflow's own controls still block
├── tools/                  # workflow tooling: record, gatecheck, diagrams, policy
├── workflow/workflow.yaml  # steps 01–14 and gates G0–G6 (source of truth)
├── project/                # spec, ADRs, threat model, plan, hash-chained record
├── ci/  deploy/            # test, verify, canary, promote, rollback scripts
├── .github/                # CI gates, policy, owner-only release workflows
└── .claude/                # agent hooks and settings (protected paths)
```

---

## How this repo is built and governed

The code is written by an AI coding agent under a **Brainstorm-to-Production** workflow with one
human owner as the only approver. Independence comes from checks the agent cannot edit,
not from a second person.

```mermaid
flowchart LR
    subgraph Plan["Planning (owner approves in chat)"]
        G0([G0<br/>Idea brief]) --> G1([G1<br/>Spec + frozen<br/>acceptance tests]) --> G2([G2<br/>Design + plan])
    end
    subgraph Build["Build (agent)"]
        TDD[TDD build] --> REV[Fresh-context<br/>reviewer agent]
    end
    subgraph Ship["Ship (GitHub, owner only)"]
        G3([G3<br/>CI on head SHA]) --> G4([G4<br/>Owner clicks Merge]) --> G5([G5<br/>Dry run / canary]) --> G6([G6<br/>Weekly task on])
    end
    G2 --> TDD
    REV --> G3
```

- **Hash-chained record:** every gate decision is one line in `project/record.jsonl`, chained by
  SHA-256. Editing a gated file reopens its gate automatically.
- **Evidence names its commit:** reviews and test evidence are bound to a head SHA, and a new
  commit voids them.
- **Acceptance tests freeze at G1:** changing one requires the owner to reopen the spec.
- **The agent never approves, merges, releases or promotes.** Branch protection on `main`
  requires the `gatecheck`, `acceptance` and `policy` checks.

Commands:

| Purpose | Command |
| --- | --- |
| Where are we | `python3 tools/record.py status` |
| May I proceed | `python3 tools/gatecheck.py --stage design\|build\|merge\|release\|promote` |
| Acceptance + unit tests | `./ci/test.sh` |
| Controls still block | `python3 -m pytest tests/gate_pack -q` |
| Diagrams in sync | `python3 tools/render_diagrams.py --check` |

---

## Testing

```bash
./ci/test.sh && python3 -m pytest tests/gate_pack -q
```

`ci/test.sh` first runs static checks: no forbidden calls in the gate code, and every DuckDB
connection opened `read_only=True`. Then it runs the acceptance and unit suites. Tests build
synthetic vaults in temp directories. **No real vault data is used or committed.**

---

## FAQ

**Does it ever change my notes?** No. It adds review cards and run logs only. You make every edit.

**Does my vault get uploaded?** The gate code makes no network calls. The model step reads the
selected transcripts through your own Claude session on your PC, just as any Claude chat would.

**Why quotes of at least 40 characters?** Short quotes match too easily by accident. Forty characters
of exact text is strong evidence that the model actually read the passage it cites.

**Why not let the model consolidate directly?** Studies of LLM memory consolidation show quality
drifting downward with each rewrite. Proposals plus human review keep the raw record intact.

---

<div align="center">
<sub>Personal project. Not affiliated with Anthropic or Obsidian.</sub>
</div>
