# F5 Agent identity and permissions (single-account mode)
Every line here has a matching control in .claude/settings.json, a hook, the token scope, or GitHub.

| Item | Allowed | Enforced by |
| --- | --- | --- |
| Agent runtime / model | Claude (this session; Claude Code on the owner's PC for the dry run) | owner choice |
| Human owner of the agent | Reston2024 | - |
| GitHub identity | the owner's account; session or fine-grained token with Contents + Pull requests only | token scope |
| Repository access | push feature branches, open PRs | token scope; settings.json denies pushing to main |
| Secrets | none | not provided |
| Network egress | package registries and GitHub only (session allowlist) | sandbox network allowlist |
| Vault access during build | read-only (index schema check done); no writes to the real vault | owner-approved folder access; F4 constraint |
| Dream runtime writes | only `70-Connections/G2-*.md` and `_meta/dream-runs/` | `safe_write` (AC-10), integrity snapshot (AC-9) |
| Approve, merge, release, promote, re-run workflows | never | settings.json deny; owner-only release/promote jobs; token lacks Actions |
| Edit tests/acceptance/ after G1 | never | .claude/hooks/protect_paths.py + gatecheck hash |
| Edit .github/, .claude/, workflow/, tools/ | ask the owner; such a PR becomes Tier 3 | settings.json "ask" + approval policy |
| Logs retained | run logs in `_meta/dream-runs/`; git history | - |
| Kill switch | `_meta/dream-runs/STOP`; turn off the scheduled task | preflight (AC-14) |

Approved by owner: Reston2024  Date: 2026-11-29 (via the G2 approval of the production plan)
