# Decision: remove the release gates from this project

Date: 2026-12-10
Decided by: Reston2024 (owner), in chat
Status: proposed until the owner merges the PR that adds this file

## Basis for the decision: AI-simulated expert advice, not a human review

This downgrade follows a critique that Claude (Anthropic's AI assistant) wrote when the owner asked
"what would a real engineering expert think of this project". It is Claude's simulation of how an
experienced engineer would likely judge the project. **No human engineer reviewed this project.**
The owner chose to rely on that simulated advice. Weigh it accordingly, and reverse this decision
if a real review or later evidence disagrees with it.

## What the simulated critique said

- The release stages (canary, promote, telemetry export, rollback) are release-engineering controls
  for a deployed service. This project has `deploy_target: none`: a weekly script on one PC for one
  user, with nothing to deploy. "Canary the approved digest" has no meaning here.
- The process had grown larger than the product. Effort should go to the product and to the owner's
  review cost, and the process should grow only if the product earns it.

## What changed

- `.github/workflows/release.yml`, `.github/workflows/promote.yml` and `deploy/` moved to
  `archive/release-gates/`. Nothing was deleted; moving them back restores them.
- `tools/gatecheck.py`: when `deploy_target` is `none`, the release and promote stages hold with
  "not applicable", and the build stage no longer requires `project/canary-policy.yaml`.
- `tools/record.py`: when `deploy_target` is `none`, G2 approval no longer lists
  `project/canary-policy.yaml` as a material input.
- `tests/gate_pack/`: three tests prove the change and prove that projects with a deploy target
  still require the canary policy.
- G5 and G6 still appear as pending in `record.py status`. For this project they are not applicable.

## What stays

Branch protection, CODEOWNERS, CI running the tests, the agent's no-merge rules, G0-G4, the
proposals-only rule for the vault, the quote check, and the rule that no vault content enters this
repository.

## How to reverse

Move the files in `archive/release-gates/` back, set `deploy_target` to a real target in
`project/project.yaml` (which reopens G2), and add `project/canary-policy.yaml`.
