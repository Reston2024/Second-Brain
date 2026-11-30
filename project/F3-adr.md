# F3 Architecture decision record     ADR-001   Status: proposed
Context:
- The vault already has a review queue for machine proposals: `70-Connections/`, schema `connection-candidate`.
- It has a gated apply path (`governed_apply.py` and the plugin, which apply only `accepted`).
- Its measured failure mode is invented connections. Research (memo [1]) shows LLM consolidation degrades memory unless raw episodes stay first-class and consolidation is gated.
- The data is PII and must stay on the owner's PC.

Decision:
1. **The model proposes; Python decides.**
   - A Claude desktop scheduled task on the owner's PC runs analyzers (Sonnet, one per new transcript) and an organizer (Opus).
   - They emit candidate JSON only.
   - `dream/gates.py` (deterministic, no network, no model calls) validates, de-duplicates, groups conflicts, caps, and is the only code that writes.
2. **The queue is reused, with one new generator.** Proposals are `connection-candidate` notes with `generator: G2-dream` and `apply_action: flag-only`. Accepting one writes nothing; it stays a lead until `promote.py` checks its evidence.
3. **Write boundary in code.** `safe_write` allows only new `70-Connections/G2-*.md` files and `_meta/dream-runs/`. A before/after hash snapshot of everything else turns any other change into a `BREACH` and a STOP file.
4. **Forward-only, fresh-only.** Each run reads only transcripts dated 2026-11-30 or later that haven't been processed yet, plus 10 sampled seed notes.
5. **The index is read-only.** The chunk store is read through DuckDB with `read_only=True`. No rebuilds (vault constraint C-18).

Alternatives rejected (and why):
- Hosted Managed Agents Dreams or the cookbook runtime: vault data would leave the PC, and the service isn't ZDR-eligible.
- An LLM judging quotes: it has the same failure mode as the extractor. Exact-match grounding is used instead (memo [5]).
- `set-frontmatter` or `create-note` actions: `create-note` is what grew 50-Entities to 368 unreviewed notes (frontmatter schema notes).
- Compiled wiki pages: deferred by F1.

Consequences (+/-):
- (+) The raw record and existing notes cannot be changed by this code. Every proposal can be traced to a chunk_id and exact quote.
- (+) Reuses Connections.base and the existing gates, so review needs no new UI.
- (-) Accepted proposals do nothing until the owner promotes evidence. Value comes from review and reading, not automatic merging.
- (-) Exact-match grounding rejects true claims whose quotes the model paraphrased; the run log counts these so the rate is visible.
- (-) The model steps aren't unit-testable; only the gates are. The first run is a supervised test.

## Invariants agents must preserve (copied into AGENTS.md)
- The dream pass writes only new `70-Connections/G2-*.md` files and `_meta/dream-runs/`.
- Proposals are always `connection_status: pending` and `apply_action: flag-only`, and never carry `maturity`.
- Every written proposal cites chunk_ids whose text contains each quote verbatim (≥ 40 characters).
- The index is opened read-only. Never run `build_index.py`.

## How each invariant is checked (lint rule / architecture test / property test)
- Write boundary: AC-9, AC-10 (snapshot and safe_write tests).
- Schema and status: AC-6, AC-15.
- Grounding: AC-3, AC-4, AC-5.
- Index read-only: AC-9 (`_meta/index/` is in the protected snapshot), plus a code review check that `duckdb.connect` is only called with `read_only=True`.
