# F1 Idea brief                      ID: IB-001   Date: 2026-11-29 (revised 2026-12-10)   Owner: Reston2024
Chosen option (from brainstorm): A. Verify-and-propose dream, cut down to its smallest useful form (see Revision note)

Revision note (2026-12-10):
This brief was simplified after an AI-simulated expert critique: Claude's judgment of how an
experienced engineer would view the project, not a human review. The owner chose to rely on it. The
critique found the process larger than the product, the review queue stalled, and the inputs stale.
The release gates were removed separately (`project/decisions/2026-12-10-remove-release-gates.md`).

Problem (who, pain, evidence):
Only you use the vault. It holds 356 transcripts and ~1,273 derived notes. Three problems:
- It does not compound: no pass looks across conversations for connections you would not think to search for.
- Its inputs are stale: the newest transcript is from 2026-09-04.
- Its derived notes are unreliable: 40.0% material defect rate (n=50, Wilson 95% 27.6–53.8%). The verbatim index (`chunks`) is the reliable layer.
Source: vault AGENTS.md and _meta/reviews/2026-09-11, read 2026-11-29; 70-Connections, read 2026-12-10.

Baseline (found 2026-12-10, not in the original brief):
Two earlier generators (G1 acceptance-contradiction, G4 prompt-reuse) wrote 23 proposals to 70-Connections in September. You decided 18: 8 accepted or applied, 10 rejected (44%). 5 G4 proposals have waited since 2026-09-12 unreviewed. The G1 card format (counter-evidence first, speaker-tagged quotes, "what accepting does", a query to check the evidence) is the starting point for this project's cards.

Value hypothesis: If a weekly local pass puts the 3–5 strongest cross-conversation connections in front of you, in the G1 card format, then at least some of the connections you accept will be ones you go on to use. This is measured by one number: accepted connections you later used.

What gets built:
1. Restart ingestion: run the existing incremental runbook on a fresh Claude export (you request the export).
2. One weekly script that writes at most 5 cards into 70-Connections, ranked strongest first.

Non-goals:
- Compiled wiki pages (option B), deferred to a later project fed by accepted proposals.
- Any hosted dreaming on vault data.
- Writing to Conversations/, 60-Traces/ or existing notes.
- Rebuilding the DuckDB index.
- Embeddings or retrieval changes.
- vault-ask changes.
- Statistical apparatus beyond counting. With a handful of decisions a week, intervals and calibration checks cannot say anything yet.

Constraints (regulatory flags, data class, latency, budget cap):
- No regulatory flags. Data class is PII.
- Local runtime only, on the Claude Code subscription; API spend capped at $50.
- Nothing to deploy (`deploy_target: none`): the release gates do not apply.
- Code lives in a public GitHub repo; vault data never leaves your PC.
- Every card quotes one verbatim line, with its chunk_id and speaker, from each conversation it links. Before a card enters 70-Connections, every quote must pass the vault's `check_quotes`, and a shortened quote ("...") must not drop a negation (never, not, no, without). A card that fails is held back, and each run notes how many were held back.
- The script writes only inside the vault, which lives outside this repository. Nothing it produces is written into the repo folder. CI fails any commit that adds vault content (transcripts, notes, proposals, logs, `.duckdb` files).
- A connection already proposed (same sorted chunk_id pair) is never proposed again.

Riskiest assumption and the cheapest test of it:
That you will keep reviewing. The September queue stalled with 5 proposals unreviewed. Cheapest test: clear those 5 before anything is built. If that does not happen, stop here.

Kill criteria (stop if ___ by ___):
Stop if, after 4 weekly runs, you have used none of the connections you accepted, or if 2 consecutive weekly batches go unreviewed. Date: set at G0, counted from the first weekly run.

Feasibility verdict (from feasibility-scan.md):
Proceed with conditions:
- local-only runtime
- proposals-only writes
- agent machine account created before step 10
- success measured by accepted connections later used, not by volume

## G0 decision (owner)
approve for discovery / hold (reason) / back to brainstorm / stop and archive
Recorded in project/record.jsonl entry #___
