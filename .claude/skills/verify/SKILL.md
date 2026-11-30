---
name: verify
description: Use before claiming any task in this repository is done, before pushing, and before filling the evidence table in project/F9-pr-form.md.
---

# Verify

Proves the change works by running the real system, not only unit tests. Evidence is
bound to one commit; a later commit voids it.

## Steps
1. `git status --porcelain` must be empty (commit first). Record `SHA=$(git rev-parse HEAD)`.
2. Boot the app: `./ci/verify-boot.sh` (project-specific; fails closed until configured at step 10).
3. Smoke test the critical flow: `./ci/verify-smoke.sh` (project-specific). On failure, save the
   step trace and any screenshot under `evidence-pack/$SHA/`.
4. Acceptance: `./ci/test.sh`. Every AC-n in project/F2-spec.md must pass.
5. Gates: `python3 tools/gatecheck.py --stage merge` (it derives the evidence commit itself;
   a later code commit voids the forms, a commit touching only F9/review-report does not).
6. Write `Evidence SHA: $SHA` and the AC rows into F9 from what you observed in steps 3-5.

## Rules
- A failing check says why. Read prior findings in `evidence-pack/` before re-running.
- Never retry-until-green, add sleeps or skip a test. Find the cause or delete with a reason.
- After 3 failed rounds on the same task: stop and escalate to the owner.

## Red flags (stop)
| Thought | Reality |
| --- | --- |
| "Unit tests pass, that's enough" | The app was never run. Run steps 2-3. |
| "The evidence is from a minute ago" | Any commit since then voids it. Re-run on the head SHA. |
| "It's flaky, one more run" | Retry-until-green hides the bug. Find the cause. |
