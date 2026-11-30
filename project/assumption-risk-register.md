# Assumption and risk register
Severity: high = wrong answer changes the design or causes harm; medium = rework; low = cosmetic.
G1 holds while any HIGH item is open. Step 06 pop-ups answered 2026-11-29.

| ID | Assumption or risk | Severity | Source (ASSUMED / research [n] / owner) | Resolution | Status (open / resolved / accepted) |
| --- | --- | --- | --- | --- | --- |
| A-1 | New transcripts can be obtained | high | owner | Forward-only from 2026-11-30: owner exports monthly; the job ingests only conversations created after the cutoff and not already in the vault. The Aug 20 – Nov 29 gap is out of scope. | resolved |
| A-13 | Historical control is comparable | medium | owner choice | Accepted limitation: the control is the 2026-09-11 sample, not a parallel arm, so differences may reflect different transcripts. Reported with every batch result. | accepted |
| A-2 | Headless `claude -p` runs are covered by the subscription | high | research memo [9]–[11]: unverified | Avoided: runner is a Claude desktop local scheduled task. The first run is a 20-transcript test; the owner checks the usage page before the weekly schedule is enabled. | resolved (test required before scheduling) |
| A-3 | The owner keeps up with the review queue | high | research memo (review-fatigue risk) | Cap of 25 proposals per run (~15–20 min triage); excess carried to the next run, never dropped silently. | resolved |
| A-4 | Re-verification sample size per run | medium | owner | 10 random seed notes per run, fixed seed recorded in the run log; builds the defect-rate trend. | resolved |
| A-5 | Where review happens | medium | owner | Obsidian Bases view over 70-Connections; status property `proposed / accepted / rejected`, plus a reason on reject. | resolved |
| A-6 | Model choice vs. accuracy on legal/OSINT text | medium | owner | Sonnet analyzers (one per transcript), Opus organizer (once per batch). | resolved |
| A-7 | Effect of accepting a proposal | high | owner | Accept keeps it as `maturity: seed`. It becomes quotable only through promote.py with typed evidence, as today. Accept is not evidence. | resolved |
| A-8 | LLM consolidation degrades memory over repeated updates | high | research memo [1][2] | Proposals only; raw sources and notes never rewritten; fresh-only batches; promotion gated. | accepted (mitigated) |
| A-9 | Quotes in proposals may be paraphrased by the model | high | research memo [5] | Every quote is checked by exact string match against its cited chunk; a failed match rejects the proposal before it reaches the queue. | resolved |
| A-10 | Dream output may just repeat what vault-ask already retrieves | medium | research memo (steelman) | The run log tags each proposal `new-link / correction / duplicate-of-existing`; a duplicate share above 50% over 2 runs triggers a scope review (option D). | resolved |
| A-11 | Live DuckDB index damage (vault constraint C-18) | high | vault handoff capsule v5 | All new tools open the index read-only; no rebuilds. A test asserts the index file's hash is unchanged after a run. | resolved |
| A-12 | `main` not yet protected (GitHub Pro purchase not yet applied to Reston2024) | medium | observed 2026-11-29 | Retry scheduled; until then the owner checks green CI before merging. | open (does not block G1) |
