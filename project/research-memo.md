# Research memo (step 05)          Date: 2026-11-29   Searches: 7 web searches, 3 page fetches (one fetch blocked waiting on approval)
Question and scope: For option A (local verify-and-propose dream pass), what does current evidence say about (1) LLM memory consolidation risks, (2) checking a claim against its cited source, and (3) running Claude Code on a schedule at near-zero cost? Skills: anthropic-skills:deep-research method run inline (no subagents), anthropic-skills:gate-spec-claim grading.

## Findings
| # | Claim | Design | Source | Grade |
| --- | --- | --- | --- | --- |
| 1 | LLM-written consolidated memories are often faulty even from good experiences; utility rises, then degrades, and can fall below a no-memory baseline. An episodic-only control (keep raw episodes) stays competitive. Authors recommend treating raw episodes as first-class evidence and gating consolidation explicitly. | Controlled experiments (ARC-AGI, ScienceWorld); peer-reviewed (NeurIPS 2026) | [1][2] | Strong |
| 2 | Even consolidating from ground-truth solutions, GPT-5.4 failed 54% of ARC-AGI problems it had solved without memory; the regression traces to the consolidation step. | Same study | [1] | Strong (single study) |
| 3 | Fresh-only consolidation (current task's experience) outperformed cumulative consolidation across all prior tasks; "misgrouping" of unlike episodes is a named failure mode. | Secondary summary of [1] | [3] | Moderate (secondary) |
| 4 | Survey proposes "dual-buffer consolidation": new memories sit in a hot buffer on probation and are promoted only after reverification, deduplication and importance scoring. | Survey (proposal, not tested) | [4] | Weak (untested design) |
| 5 | Citation-verification practice: normalize the claim, retrieve evidence, then ground evidence to exact source sentences in post-processing because LLMs paraphrase or shorten what they quote. | Peer-reviewed method paper (2026) | [5] | Moderate |
| 6 | Strict pass/fail judgments (retrieval + entailment + metadata checks) beat scalar plausibility scores for citation alignment; citation precision and recall are the standard metrics. | Peer-reviewed method; industry practice | [6][7] | Moderate |
| 7 | Citation hallucination rates of 11%–57% are documented across commercial models. | Literature summary within a 2026 preprint | [8] | Moderate |
| 8 | `claude -p` billing: Anthropic announced a move to a separate Agent SDK credit from 15 Jun 2026, then paused it on that day; a later help-center revision (7 Oct 2026) says Max, Ultra and Team plans include monthly API credits. Current treatment of `claude -p` on your plan is not settled by what I could read. | Vendor help center, multiple revisions | [9][10][11] | UNVERIFIED (current state) |
| 9 | Claude Code also offers local Desktop scheduled tasks (run on your machine) and cloud scheduled tasks. Cloud tasks act through your connected GitHub identity and count against your account's usage. | Vendor docs | [12][13] | Strong for cloud; local billing unread (fetch blocked) |

## Conflicts and null results
- Findings 1–3 vs. Anthropic's dreaming result (13% → 48% on a wiki test as sessions scaled): Anthropic's test measured a consolidated store's usefulness for answering questions; the NeurIPS study measured downstream task accuracy over repeated updates. Both can hold. The common ground is that the raw record must survive untouched, and consolidation must be gated.
- Null: no study found measuring a human-review accept rate for LLM-proposed knowledge-base links. The F1 kill criterion is our own metric; there is no external benchmark for it.
- Finding 8 conflicts across help-center revisions; resolve by test, not by reading.

## Steelman against the chosen direction
- Strongest case against: findings 1–2 say consolidation itself is the failure point, and the episodic-only control was competitive. Your vault already has strong episodic retrieval (the DuckDB index and vault-ask found the recorded answer for 10 of 11 answerable questions). A dream pass could add review burden without beating plain retrieval.
- What would change our decision: if the first 20-transcript test run's proposals fall below the 60% accept bar, or if they mostly restate what vault-ask already retrieves, stop. Option D (catch-up and index only) would then be the right scope.

## Does this overturn F1?
no. The research supports option A's specific guards: raw sources untouched, proposals instead of rewrites, gated promotion, and fresh-only batches. It sharpens the design but doesn't reverse it. G0 stands.

## Implications for the spec
- Candidate acceptance criteria:
  - AC: the dream pass never writes outside `70-Connections/` and its own run log. Conversations/, 60-Traces/, existing notes and the index are byte-identical before and after a run.
  - AC: every proposal cites at least one chunk_id, and each cited quote is found verbatim in that chunk. The grounding post-check is the step that fixes LLM paraphrase (finding 5).
  - AC: each run reads only transcripts new since the last run, plus a fixed random sample of seed notes to re-verify. Fresh-only, per finding 3.
  - AC: the coverage check fails the run if any assigned transcript was not read. This comes from the cookbook recipe.
  - AC: conflicts are emitted as `CONFLICT:` proposals, never resolved silently.
  - AC: the run records proposal count, your accept/reject decisions, and the accept rate, so the F1 kill criterion is computable.
  - AC: the run aborts if it would exceed a per-run usage budget, written as a number in the plan at step 08.
- New risks for the register:
  - R: the billing treatment of headless runs (`claude -p`) on your plan is unverified. Test: one small headless run, then read the usage page before scheduling.
  - R: review fatigue. Proposals pile up unreviewed, which is the "hoarding" failure from [4]. Mitigation: a cap on proposals per run.
  - R: the reviewer is the same model family as the extractor. A grounding check by exact string match, not by LLM judgment, covers quotes.

## Sources
[1] Zhang et al., "Useful Memories Become Faulty When Continuously Updated by LLMs", arXiv:2605.12978, 13 May 2026, https://arxiv.org/abs/2605.12978
[2] Same paper, NeurIPS 2026 abstract, https://neurips.cc/virtual/2026/174843
[3] "Memory consolidation agents" (summary of [1]), AI Beat, May 2026, https://ai-beat.github.io/news/2026/05/memory-consolidation-agents/
[4] "Memory for Autonomous LLM Agents: Mechanisms, Evaluation, and Emerging Frontiers", arXiv:2603.07670, 2026, https://arxiv.org/pdf/2603.07670
[5] "Understanding before verifying: Claim normalization for automated citation verification", arXiv:2608.30145, 2026, https://arxiv.org/pdf/2608.30145
[6] Bader et al., "CoVeGAT", ACL Anthology (EthicalLLMs 2025), https://aclanthology.org/anthology-files/pdf/ethicalllms/2025.ethicalllms-1.2.pdf
[7] Dataiku, "Grounding verification in AI", 9 Oct 2026, https://www.dataiku.com/blog/grounding-verification-in-ai
[8] Onweller et al., "Cited but Not Verified", arXiv:2605.06635, 7 May 2026, https://arxiv.org/html/2605.06635
[9] Anthropic Help Center, "Use the Claude Agent SDK with your Claude plan" (revisions May–Oct 2026), https://support.claude.com/en/articles/15036540
[10] The New Stack, "Anthropic pauses Claude Agent SDK subscription change", 16 Jun 2026, https://thenewstack.io/anthropic-pauses-claude-agent-sdk-subscription-change-
[11] The Register, 14 May 2026, https://www.theregister.com/ai-ml/2026/05/14/anthropic-tosses-agents-into-the-api-billing-pool/5240748
[12] Claude Code docs, "Cloud scheduled tasks", read 2026-11-29, https://code.claude.com/docs/en/web-scheduled-tasks
[13] Claude Code docs, "Routines", https://code.claude.com/docs/en/routines.md
