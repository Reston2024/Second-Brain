# F4 Agent task brief (the prompt contract)
Task: implement SP-001 AC-1 to AC-16 only, following docs/plans/2026-11-30-dream-gates.md tasks 1–10.     Branch: build/dream-gates   Baseline SHA: c78d4e6
Read first: project/F2-spec.md (including the §4 amendment), project/F3-adr.md, AGENTS.md, dream/, tests/acceptance/test_dream_gates.py
Constraints:
- touch only: dream/, tests/unit/, ci/test.sh, ci/verify-boot.sh, ci/verify-smoke.sh, project/ forms for steps 09–12
- do not modify tests/acceptance/ (frozen at G1; the hook blocks it)
- no new dependency files; duckdb (already on the owner's PC) is imported lazily, only in dream/chunks.py
- never open the vault index writable; never run build_index.py; never write into the real vault during build (synthetic vaults only)
Definition of done:
- all 16 acceptance tests pass, and they fail on the baseline SHA (they do: dream/ doesn't exist there)
- unit tests pass
- gate pack passes
- ci/test.sh green
Evidence to return: commands run with output, test names, files changed, and what you did NOT verify and why (the chunk parity test and the dry run need the owner's PC)
Budget: max 3 failed rounds per task, then stop and report; $0 API (subscription only)
