# F6 Change record
Change ID: CR-001   Spec: SP-001   Tier: 2   Baseline SHA: c78d4e6   Candidate SHA: (filled at step 12)
Reason for tier: new local tool writing into the owner's vault. It handles PII but makes no auth, infrastructure, CI or dependency changes beyond pinning duckdb, which the approval policy treats as Tier 3 if requirements.txt changes. See the note below.
Acceptance result on baseline (should fail): fails, 1 collection error (dream/ missing) at c78d4e6. On candidate (should pass): (step 10)
Recovery path: rollback (delete that run's G2 files). Migration rehearsed: n.a.
Evidence kept: CI check run IDs, review report, PR form, release artifact digest and provenance, dry-run log (canary record), rollback-record.md if used.

Note: adding `duckdb` to `tools/requirements.txt` matches the approval policy's never-auto list (dependencies). The policy is in observe mode, so the policy check will report "Tier 3 required" without blocking. To keep this PR Tier 2, no requirements file changes. duckdb 1.5.5 is already installed on the owner's PC, and `dream/chunks.py` imports it lazily. CI tests don't need it, because they pass chunks as a dict.
