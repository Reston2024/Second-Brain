# F2 Specification               Spec ID: SP-001   Tier: 2   Owner: Reston2024
Every acceptance criterion has an ID (AC-n). gatecheck requires each AC-n to appear
in a test under tests/acceptance/ and in a passing row of the PR form.

## 1. Goal and scope
A local "dream" pass for the TEST_Claud Second Brain vault.
- It reads transcripts dated 2026-11-30 or later and a fixed sample of seed notes.
- It proposes cited connections, corrections and conflicts.
- Proposals go into the vault's existing review queue (`70-Connections/`) using the existing `connection-candidate` schema.
- The owner accepts or rejects them in Obsidian.

The model proposes; deterministic Python gates decide what may be written.

In scope:
- transcript selection
- seed-note sampling
- candidate validation (quote, chunk and schema checks)
- writing proposals
- run log and stop rules
- integrity guard
- batch report against the historical control
- the scheduled-task prompt

Out of scope:
- Applying proposals to notes. Proposals are `apply_action: flag-only` only, so accepting one writes nothing.
- The Aug 20 – Nov 29 gap.
- Index rebuilds, embeddings, vault-ask.
- Compiled wiki pages.
- Hosted dreaming.

## 2. User stories
- REQ-1 As the owner, I want proposals only from new conversations so that each run is small and the method is "fresh-only" (research memo [3]).
- REQ-2 As the owner, I want every proposal's quotes checked against the exact source chunk so that paraphrase can't pass as evidence (research memo [5]).
- REQ-3 As the owner, I want the dream pass unable to change anything but its own queue entries and run log so that the raw record stays intact (research memo [1]).
- REQ-4 As the owner, I want a bounded, reviewable queue and clear stop rules so that I'm not buried.
- REQ-5 As the owner, I want each batch compared with the historical control so that I can see the difference, including the reasoning in rejected proposals.

## 3. Acceptance criteria (EARS)
- AC-1 WHEN a run starts THE SYSTEM SHALL select only `Conversations/` transcripts whose filename date is on or after 2026-11-30 and whose path is not in the processed list of `_meta/dream-runs/state.json`. (REQ-1)
- AC-2 WHEN a run starts THE SYSTEM SHALL draw 10 seed notes (`maturity: seed`) at random using a seed recorded in the run log, so the same seed reproduces the same sample. (REQ-5)
- AC-3 IF a candidate quote, after whitespace normalization, does not appear verbatim in the text of its cited chunk THEN THE SYSTEM SHALL reject the candidate with reason `quote-not-in-chunk` and SHALL NOT write it. (REQ-2)
- AC-4 IF a candidate quote is shorter than 40 characters after normalization THEN THE SYSTEM SHALL reject it with reason `quote-too-short`. (REQ-2)
- AC-5 IF a candidate cites a chunk_id that is not 16 hexadecimal characters or does not exist in the chunk store THEN THE SYSTEM SHALL reject it with reason `unknown-chunk`. (REQ-2)
- AC-6 WHEN a candidate passes validation THE SYSTEM SHALL write it to `70-Connections/G2-<slug>.md`. (REQ-4)
  - The frontmatter includes `type: connection-candidate`, `connection_status: pending`, `generator: G2-dream`, `apply_action: flag-only`, no `maturity` key, an `evidence` list of `{chunk_id, quote}`, and `dream_run`.
  - The body includes the "Machine-generated proposal, not a finding" warning callout, the claim, and a non-empty `## Counter-evidence` section.
- AC-7 WHILE more than 25 candidates pass validation in one run THE SYSTEM SHALL write the first 25 and record the rest in the run log as `carried`. None are dropped. (REQ-4)
- AC-8 IF any selected transcript has no analyzer output THEN THE SYSTEM SHALL mark the run `failed-coverage` and write no proposals. (REQ-3)
- AC-9 WHEN a run ends THE SYSTEM SHALL compare hashes of all protected paths to their pre-run values (`Conversations/`, `60-Traces/`, the PARA folders, `50-Entities/`, existing non-G2 `70-Connections/` files, `_meta/index/`). Existing `G2-*.md` proposals are deliberately excluded, so the owner can set accepted/rejected while a run is in progress (owner decision F-7, 2026-11-30). IF any differ, it SHALL mark the run `BREACH`, exit non-zero, and write `_meta/dream-runs/STOP`. (REQ-3)
- AC-10 IF a write would land outside `70-Connections/G2-*.md` or `_meta/dream-runs/` THEN THE SYSTEM SHALL refuse the write and fail the run. (REQ-3)
- AC-11 IF a candidate's evidence chunk_ids and target match an existing candidate in `70-Connections/` THEN THE SYSTEM SHALL not write it and SHALL count it as `duplicate`. (REQ-5)
- AC-12 WHEN two or more valid candidates in one run name the same target with different claims THE SYSTEM SHALL write one proposal titled `CONFLICT: …` that carries every claim and evidence set, and SHALL NOT choose between them. Order of operations: validate, then de-duplicate, then group conflicts, then apply the cap. (REQ-2)
- AC-13 WHEN a run ends THE SYSTEM SHALL write `_meta/dream-runs/<run_id>.json` with: transcripts selected, seed and sampled notes, candidates generated, rejected by reason, written, carried, duplicates, conflicts, and status. (REQ-5)
- AC-14 IF more than 100 `G2-dream` proposals have stayed `pending` for more than 28 days, OR `_meta/dream-runs/STOP` exists, OR recorded spend has reached `budget_cap_usd`, THEN THE SYSTEM SHALL refuse to start and log the reason. (REQ-4)
- AC-15 IF a candidate sets any `apply_action` other than `flag-only`, or names any path or target outside the vault, THEN THE SYSTEM SHALL reject it with reason `forbidden-action`. (REQ-3)
- AC-16 WHEN the batch report is generated THE SYSTEM SHALL show, from the vault's own G2 proposals:
  - accepted, rejected and pending counts, and the accept rate
  - the share of duplicates
  - the historical control (40.0% material defect, n=50, 2026-09-11), shown next to them with the sentence: "Historical control, not a parallel arm: differences may reflect different transcripts." (REQ-5)

### Amendment D (G1 reopened 2026-11-30, owner chose option D after three review rounds)
The model step gets **no write access to the vault**. A deterministic driver runs the whole pass; the
model writes only into a per-run outbox outside the vault, and permissions enforced by Claude Code
(not the prompt) keep it there. AC-1 to AC-16 are unchanged.
- AC-17 WHEN a run is started THE SYSTEM SHALL run it through `dream/weekly.py`, which performs select, the model step and finalize in that order, and the model step SHALL be one `claude -p` call with: `--restricted`, `--strict-mcp-config` and no MCP config, `--tools "Read,Glob,Grep,Write,Edit,Agent"`, `--disallowedTools` covering `Bash`, `PowerShell`, `WebFetch`, `WebSearch`, `NotebookEdit` and `mcp__*`, `--permission-mode dontAsk`, `--permission-prompts none`, and a `--settings` file that allows `Edit` only under the run's outbox and denies `Edit` under the vault. (REQ-3)
- AC-18 IF the outbox or the baseline directory resolves inside the vault, or the installed Claude Code is older than the minimum version the flags in AC-17 need, THEN THE SYSTEM SHALL refuse to start and log the reason. (REQ-3)
- AC-19 WHEN finalize runs THE SYSTEM SHALL read `candidates.json` and `analyzed.json` only from the run's outbox, and SHALL hold if the outbox holds any other file the model created. The chunk sidecar and the selection copy the model reads are written into the outbox by select, not into the vault. (REQ-3)
- AC-20 WHEN the model step ends THE SYSTEM SHALL record that run's spend from the CLI's reported cost, SHALL hold if the cost is missing or not a finite, non-negative number, and SHALL pass `--max-budget-usd` equal to the budget left. (REQ-4)
- AC-21 IF, between select and finalize, a `G2-*.md` card appears that the gates did not write, or an existing card's content changes beyond its `connection_status` and `review_status` fields (compared as parsed frontmatter plus body), THEN THE SYSTEM SHALL hold, list the cards, and not advance state; a status change or a deleted card is the owner reviewing and is allowed. (REQ-3)

## 4. Interfaces, data contracts and invariants (must never change without reopening G1)
- Module `dream/gates.py` (deterministic, no network, no LLM calls) exposes:
  - `select_transcripts(vault, cutoff, state) -> list[str]`
  - `sample_seed_notes(vault, n, seed) -> list[str]`
  - `validate_candidate(cand, chunks, existing) -> (ok, reason)`
  - `render_note(cand, run_id) -> str`
  - `run_gate(vault, candidates, selected, analyzed, chunks, run_id, cap=25, seed=None, sampled=None) -> dict`
  - `snapshot(vault) -> dict` (protected paths only; `G2-*.md` and `_meta/dream-runs/` excluded)
  - `check_integrity(vault, before) -> "ok" | "BREACH"` (writes `_meta/dream-runs/STOP` on breach)
  - `safe_write(vault, rel, text)` (raises `PermissionError` outside the allowed paths, and for any existing non-G2 file)
  - `preflight(vault, budget_cap_usd, today) -> (ok, reason)`
  - `report(vault) -> dict`
- Candidate contract (JSON from the analyzer and organizer):
  `{"title", "kind": "new-link"|"correction"|"conflict", "target", "claim", "evidence": [{"chunk_id", "quote"}], "counter_evidence", "apply_action": "flag-only", "source_transcript"}`.
- Chunk store: production reads `chunks(chunk_id, text)` from `_meta/index/vault.duckdb` with `read_only=True` (confirmed 2026-11-29: table `chunks` with columns `chunk_id, layer, path, conversation_id, conversation_title, source_date, speaker, seq, char_offset, n_chars, text`). Tests pass a dict.
- Amendment (G1 reopened 2026-11-29): the index is never rebuilt, so transcripts dated on or after the cutoff have no rows in it.
  - `dream/chunks.py` chunks those transcripts with the index's own algorithm: `chunk_transcript()` and `chunk_id = sha1(f"{folder}/{fn}|{seq}|{off}|{k}|{txt}")[:16]`, from `_meta/tools/build_index.py`.
  - It writes them to the run's outbox (`chunks.jsonl`), outside the vault (amendment D; previously `_meta/dream-runs/chunks.jsonl`).
  - The chunk store is the union of the index (read-only) and that sidecar.
  - A parity test recomputes chunk_ids for existing transcripts and requires an exact match with the live index; it runs on the owner's PC, not in CI.
- Driver `dream/weekly.py` (amendment D): `main(argv)` runs select → model step → finalize; the model step is built by `model_command(vault, outbox, settings_path, budget_left) -> list[str]` so its flags are unit-tested. Outbox: `<DREAM_OUTBOX_DIR or <repo>/.dream-outbox>/<run_id>/`.
- Invariants:
  - The dream pass never writes outside `70-Connections/G2-*.md` and `_meta/dream-runs/`.
  - The model step never has a tool that can write the vault or run commands (AC-17).
  - It never opens the index writable.
  - It never sets `maturity` and never sets `connection_status` to anything but `pending`.

## 5. Non-functional
- Data class: PII. Runs only on the owner's PC; no vault content leaves the machine except through the Claude app session itself.
- Runtime: Windows Task Scheduler runs `python dream/weekly.py` weekly (amendment D; previously a Claude desktop scheduled task, which gave the model a shell).
- Audit: every run leaves a JSON run log.
- Accessibility: not applicable.

## 6. Tests
- Visible acceptance tests: `tests/acceptance/test_dream_gates.py`, on a synthetic vault built in a temp folder. Frozen at G1; the hook blocks edits after approval.
- Held-out tests: none (Tier 2).

## 7. Stop condition for agents
Halt and ask the owner if any invariant or acceptance criterion must change.
