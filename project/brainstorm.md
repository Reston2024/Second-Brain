# Brainstorm (step 03) — vault-compile-layer
Date: 2026-11-29. Inputs: project.yaml, feasibility-scan.md. Skill used: anthropic-skills:brainstorming.
Constraints carried in: local-only runtime, proposals-only writes, $50 cap, 2 weeks, owner review time is the scarce resource.

| Option | What it is | Cost / time | Main risk | Strongest objection |
| --- | --- | --- | --- | --- |
| **A. Verify-and-propose dream (recommended)** | Weekly local Claude Code job porting the cookbook method: one analyzer subagent per new transcript (plus a fixed sample of existing seed notes to re-verify) → one organizer writes proposals into 70-Connections, each citing chunk_ids, conflicts marked `CONFLICT:` not guessed. Adds index.md and a short hot.md. Ingest catch-up (Aug 20 → now) is its first run. | Subscription only; fits 2 weeks | Review queue grows faster than you clear it | It adds work for you before it saves any; value depends on your weekly review habit |
| B. Compile-first wiki pages | One cited page per active project (start with 10), synthesized across all chats, promoted only via promote.py | Moderate; review-heavy | Invented connective tissue — the vault's named failure mode — at its most concentrated | Each page needs a full human check before it is quotable; slow to reach value |
| C. Repair-only lint | Dream pass only re-verifies existing seed notes and proposes corrections; no new knowledge | Low | Low | Delivers none of the Karpathy compounding; the vault gets cleaner but not smarter |
| D. Catch-up + index only | Run the existing incremental runbook for Aug–Nov, add index.md/hot.md, stop | Lowest; days | Minimal | Doesn't address compile or dreaming at all |

**Steelman of the discarded ideas:** B is the only option that produces the reconciled, cross-chat page Karpathy's method is really about; it is deferred, not dropped — A's accepted proposals become B's raw material in a later project. C is the honest choice if the 40% defect rate is the real problem; A includes C's verification as half of every run.

**Recommendation:** A, because it delivers both halves (verify old, propose new) with nothing written outside the queue, and it produces the measurement (accept rate vs. existing extractors) that decides whether B is ever worth building.
