# F1 Idea brief                      ID: IB-001   Date: 2026-11-29   Owner: Reston2024
Chosen option (from brainstorm): A. Verify-and-propose dream

Problem (who, pain, evidence):
Only you use the vault. It holds 356 transcripts and ~1,273 derived notes. Two problems:
- It does not compound: cross-conversation synthesis was never attempted, and nothing has been ingested since 2026-08-20.
- Its derived notes are unreliable: 40.0% material defect rate (n=50, Wilson 95% 27.6–53.8%) and only ~33 notes `tended`.
Source: vault AGENTS.md and _meta/reviews/2026-09-11, read 2026-11-29.

Value hypothesis: If a weekly local dream pass re-verifies a sample of seed notes and proposes cited cross-chat connections and corrections into 70-Connections, then the share of new knowledge you accept will be at least the existing extractors' 60% non-defect rate, and the defect rate on re-verified notes will fall. This is measured by your accept/reject decisions on the queue and a pre-registered sampled defect check.

Non-goals:
- Compiled wiki pages (option B), deferred to a later project fed by accepted proposals.
- Any hosted dreaming on vault data.
- Writing to Conversations/, 60-Traces/ or existing notes.
- Rebuilding the DuckDB index.
- Embeddings or retrieval changes.
- vault-ask changes.

Constraints (regulatory flags, data class, latency, budget cap):
- No regulatory flags. Data class is PII.
- Local runtime only, on the Claude Code subscription; API spend capped at $50.
- First usable version by 2026-12-13.
- Code lives in a private GitHub repo; vault data never leaves your PC.
- Every dream proposal quotes one verbatim line, with its chunk_id, from each conversation it links. Before a proposal enters 70-Connections, every quote must pass the vault's `check_quotes`, and a shortened quote ("...") must not drop a negation (never, not, no, without). A proposal that fails is held back from the review queue and logged with the reason.
- The dream pass writes only inside the vault, which lives outside this repository: proposals, the held-back log, run reports and any cache. Nothing it produces is written into the repo folder. CI fails any commit that adds vault content (transcripts, notes, proposals, logs, `.duckdb` files).

Riskiest assumption and the cheapest test of it:
That you will accept enough dream proposals for the review time to pay off. Cheapest test: run one pass on the 20 most recent transcripts, have you triage the proposals, and compute your accept rate. This happens before scheduling anything.

Kill criteria (stop if ___ by ___):
Stop if your accept rate is below 60% (the existing extractors' non-defect rate) across the first 2 weekly runs, by 2026-12-27.

Feasibility verdict (from feasibility-scan.md):
Proceed with conditions:
- local-only runtime
- proposals-only writes
- agent machine account created before step 10
- success measured by sampled defect rate and accept rate

## G0 decision (owner)
approve for discovery / hold (reason) / back to brainstorm / stop and archive
Recorded in project/record.jsonl entry #___
