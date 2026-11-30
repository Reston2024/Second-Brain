# Production plan (step 08)       Tier: 2   Approved at G2 with the canary policy
Project: vault-compile-layer, SP-001. Implementation tasks: `docs/plans/2026-11-30-dream-gates.md`.

## Test strategy (sized to tier)
| Layer | What | Tool / command | Required at |
| --- | --- | --- | --- |
| Acceptance | AC-1…AC-16 on a synthetic vault | `./ci/test.sh` (pytest tests/acceptance) | G3 |
| Unit / property | quote normalization (whitespace and Unicode NFC), slug uniqueness, glob boundary of `safe_write`, snapshot determinism | `pytest tests/unit` | G3 |
| Security | dependency pin check; no `eval`/`exec`/`subprocess` in `dream/`; `duckdb.connect` only with `read_only=True` | review-checklist RC-1/RC-4, grep check in CI | G3 |
| Gate pack | workflow controls still block | `pytest tests/gate_pack` | G3 |
| Mutation (Tier 3) | not required at Tier 2 | – | – |

## Rollout
There is no live service, so the "canary" is the first supervised run. It's governed by `project/canary-policy.yaml`.

1. **Dry run.** Run the gates on a copy of the vault (`TEST_Claud Second Brain` copied to `vault-a-scratch`) with up to 20 transcripts dated on or after the cutoff. If there are fewer than 5 new transcripts yet, the run waits.
   - The integrity snapshot is compared on the copy.
   - You triage the proposals.
   - You check the Claude usage page after the run.
2. **First live run.** Same as 1, on the real vault, only after the dry run's `canary_check` result is `healthy`. You start it by hand.
3. **Scheduled.** The Claude desktop app's local scheduled task, weekly (Sunday 3 AM local), is turned on only after you've seen run 2's report.

Feature flag: the scheduled task's on/off toggle in the desktop app. Scope: one vault. Policy: `project/canary-policy.yaml`.

## Recovery (no Tier 3 rehearsal required; rehearsed in the dry run anyway)
Trigger: an integrity BREACH, a policy limit exceeded, or you reject a run.

Method: roll back by deletion.
- Remove the `70-Connections/G2-*.md` files whose `dream_run` equals the run id, and move that run's log to `_meta/dream-runs/rolled-back/`.
- Nothing else is ever written, so nothing else needs undoing.
- If BREACH: restore the affected files from the vault's git history (the vault is a git repo, 94 commits). The STOP file stays until you delete it.

Data migrations reversible? There are no migrations.

Rehearsal: during the dry run (step 1 above). Result: recorded in `rollback-record.md`.

## Budget caps
- **Total:** $50 (project.yaml). Subscription runs record $0; any API spend is entered into `_meta/dream-runs/spend.json`.
- **Per run:** at most 20 transcripts, 25 written proposals, 10 re-verified seed notes. The scheduled-task prompt stops the model after the organizer finishes; no retries inside a run.
- **Agent loop caps (build, steps 10–11):** 3 failed rounds per task, then escalate to you. Build work happens in this session or Claude Code on your PC, not in the scheduled task.

## Release authority (solo)
G4, G5, G6: you (owner_github: Reston2024), on one account. G4 is your merge click. For this local tool:
- **G5 is the dry run you start.** `deploy_target: none`, so the release workflow's build and attestation produce the gates package, and the "canary" is the supervised run.
- **G6 is turning on the weekly schedule.**

## Tier 3 (raised 2026-11-30, owner chose one PR at Tier 3)
Why: the PR changes `.github/`, `tools/`, `tests/gate_pack/` and `project/record.jsonl`.
Extra controls: a second independent review pass and a security review, both recorded in
`review-report.md` (gatecheck holds without `Second pass: pass` and `Security review: pass`), and a
rollback rehearsal before G5: on the vault copy, delete that run's `G2-*.md` cards and run folder,
restore `state.json`/`spend.json` from the copy, and confirm the integrity snapshot matches.

Residual risks the owner accepts at G2:
| # | Risk | Why accepted |
| --- | --- | --- |
| R-1 | A bad spend value holds the run *after* cards are written (N-14). | State does not advance, so the next run re-selects the same transcripts and de-duplication drops repeats. Cost: one re-run, no data loss. |
| R-2 | Files outside the protected folders (vault root, `.obsidian/`, other `_meta/` files) are not hash-checked. | Only the prompt rule protects them; the gate code never writes there. |
| R-3 | `record.jsonl` and the forms are PR data; the hash chain catches edits, not rebuilt or added entries. | Any record change is Tier 3 and shown to the owner, who reads its diff before G4. |
| R-4 | The model step reads selected transcripts through the owner's Claude session (data class: PII). | Same exposure as any Claude chat; gate code makes no network calls; no vault content is committed. |
