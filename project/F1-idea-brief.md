# F1 Idea brief                      ID: IB-001   Date: 2026-11-29   Owner: Reston2024
Chosen option (from brainstorm): A. Verify-and-propose dream

Problem (who, pain, evidence):
Only you use the vault. It holds 356 transcripts and ~1,273 derived notes. Two problems:
- It does not compound: cross-conversation synthesis was never attempted, and nothing has been ingested since 2026-08-20.
- Its derived notes are unreliable: 40.0% material defect rate (n=50, Wilson 95% 27.6–53.8%) and only ~33 notes `tended`.
Source: vault AGENTS.md and _meta/reviews/2026-09-11, read 2026-11-29.

Value hypothesis: If a local dream pass runs on new transcripts going forward (from 2026-11-30), re-verifies a sample of seed notes, and proposes cited cross-chat connections and corrections into 70-Connections, then its output, including the reasoning shown in proposals you reject, will be more useful to you than the existing extraction. Comparison is observational against the historical control: the 2026-09-11 sample (40.0% material defect, n=50) and the existing notes. Measured and reported each batch, not used as a kill rule: your accept rate, the material defect rate on a sample, and the share of duplicates.

Scope change (owner, 2026-11-29): forward-only. The 2026-08-20 → 2026-11-29 gap stays unprocessed by this project. The control is historical, not a parallel arm (the owner chose this over a paired blind design). This is the weakest of the three comparison designs offered; its limit is that differences may come from different transcripts, not the method.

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

Riskiest assumption and the cheapest test of it:
That reviewing dream proposals is worth your time. Cheapest test: the first run on new transcripts (a test of up to 20), triaged by you, before the weekly schedule is turned on.

Kill criteria (stop if ___ by ___):
The accept rate is not a kill rule; you value rejected proposals for the reasoning they show. Stop the scheduled runs if any of the following happens, at any time:
- A run writes anywhere outside 70-Connections/ and its run log, or changes the index file (an integrity breach).
- More than 100 proposals sit unreviewed for 4 consecutive weeks (the queue isn't being used).
- Usage or spend reaches the $50 cap.

Feasibility verdict (from feasibility-scan.md):
Proceed with conditions:
- local-only runtime
- proposals-only writes
- agent machine account created before step 10
- success measured by sampled defect rate and accept rate

## G0 decision (owner)
approve for discovery / hold (reason) / back to brainstorm / stop and archive
Recorded in project/record.jsonl entry #___
