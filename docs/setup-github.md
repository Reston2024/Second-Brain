# GitHub setup, solo model (one time per repository)

> **This project (2026-12-10):** the release sections below (G5, G6, `release.yml`, `promote.yml`,
> `deploy/`) no longer apply. Those files were moved to `archive/release-gates/` because the project
> has nothing to deploy. The change followed AI-simulated expert advice, not a human review. See
> `project/decisions/2026-12-10-remove-release-gates.md`.

You are the only human approver and there is only one GitHub account: yours. Independence
comes from a fresh reviewer agent, CI checks that run from the base branch, and an agent token
that cannot start workflows, so it can never release.

Plan check: protected branches and rulesets on a **private** repo need GitHub Pro or Team
(Free covers public repos only). Environment required reviewers on private repos need
Enterprise, so this kit does **not** use them; G5/G6 are owner-only workflow runs instead.

## 1. One account, one restricted token for the agent
- **You:** your account. Set `owner_github` in `project/project.yaml`. Leave `agent_github` empty.
- **The agent** uses a **fine-grained personal access token on your account**, for this repo only:
  Contents read/write, Pull requests read/write, Metadata read. **No** Actions, Workflows,
  Administration, Environments or Secrets.
  - Without Actions it cannot start or re-run release/promote (G5/G6 stay yours alone).
  - Without Workflows it cannot push changes under `.github/workflows/`.
- **What one account cannot do:** GitHub sees you and the agent as the same person, so it cannot
  stop the agent's token from merging a PR whose checks pass. G4 is "you click Merge"; the agent's
  refusal to merge is backed by `.claude/settings.json` deny rules (a guardrail, not a boundary).
  Residual risk: an agent merge would still need every check to pass, and nothing reaches use
  until you start a release.

## 2. Repository variable
Settings > Secrets and variables > Actions > Variables: `B2P_OWNER` = your GitHub handle.
`release.yml` and `promote.yml` refuse any run not started by this account.

## 3. Protect `main` (Settings > Rules > Rulesets)
1. Require a pull request with **0 required approvals** (GitHub blocks self-approval, and every PR is yours).
2. Require status checks: `gatecheck`, `acceptance`, `policy`. Require branches to be up to date.
3. Block force pushes and deletion. Bypass list: empty (you merge through PRs too).
4. `.github/CODEOWNERS` already names you.

## 4. Approval policy rollout (observe, then enforce)
`.github/approval-policy.yaml` starts in `mode: observe`: the `policy` check reports what it
would block but always passes. After two weeks, compare its "would block" notes against your
own decisions; if they agree, change to `mode: enforce` in a Tier 3 PR. The policy is always
read from the base branch, so a PR cannot loosen its own rules.

## 5. Artifact attestations
`release.yml` uses `actions/attest-build-provenance@v3`; `promote.yml` re-verifies with
`gh attestation verify`. Check GitHub's current plan requirements for private repositories.

## 6. Configure the fail-closed scripts
Each exits 1 until you replace it: `ci/build.sh` (must write `dist/artifact.tar.gz`),
`deploy/canary.sh`, `deploy/export-telemetry.sh`, `deploy/promote.sh`, `deploy/rollback.sh`.
For Tier 3, rehearse `deploy/rollback.sh` once before the first G5 and note it in `production-plan.md`.

## 7. Release (you start both runs)
- G5: `gh workflow run release.yml` (from main). Builds once, attests, records G5 under your
  handle, deploys the canary and records healthy / hold / breach. Breach rolls back automatically.
- G6: `gh workflow run promote.yml -f release_run_id=<id>` after a healthy canary. It checks the
  release run was yours, on main, successful, re-verifies provenance and promotes that digest only.

## 8. Prove it blocks (the live drill; this is what turns "A pending" into A)
On a throwaway repository, confirm each is stopped:
| Scenario | Expected stop |
| --- | --- |
| Agent session runs `gh pr merge` | denied by `.claude/settings.json` (guardrail) |
| Agent token runs `gh workflow run release.yml` | 403 (no Actions permission) |
| Someone other than B2P_OWNER starts release.yml | `owner-check` job fails |
| PR edits `.github/workflows/gates.yml` at Tier 2 (enforce mode) | `policy` check fails |
| PR edits `tools/gatecheck.py` to always pass | merge check still runs the base copy; HOLD |
| Edit `tests/acceptance/` after G1 | hook blocks the agent; `gatecheck` HOLD |
| New commit after the PR form was filled | `gatecheck` HOLD: evidence for a different commit |
| Open must-fix finding in review-report.md | `gatecheck` HOLD |
| Promote a run whose canary was hold or breach | `promote.yml` HOLD |

## 9. Keep the record
CI uploads `project/record.jsonl` as `release-record` and `record-final`. At step 14, commit
the final file back through a PR so the repository holds the full chain.

## Residual risk you accept (state it at G2 for Tier 3)
With one human, nobody independently checks **your** judgment. The controls make sure the agent
cannot approve, release or weaken the checks; they cannot make a rushed approval careful. The
policy check's "Before you approve" list is there to slow that one moment down.

## Windows note
The hook command runs `python3`. If your machine only has `python`, change it in `.claude/settings.json`.
