# Threat model (step 07)
Scope: the scheduled task (analyzers + organizer, model-driven) → candidate JSON → `dream/gates.py` (deterministic) → `70-Connections/G2-*.md` and `_meta/dream-runs/`.
Trust boundaries:
1. Transcripts → model. All transcript text is untrusted data.
2. Model output → gates. Candidate JSON is untrusted until validated.
3. Gates → vault. Only `safe_write` crosses this boundary.
4. Owner review. Accept writes nothing; promotion stays in `promote.py`.

Category names follow the OWASP Top 10 for Agentic Applications 2026 (ASI01–ASI10, published 9 Dec 2025). ASI01–03 and 09–10 are confirmed from search results on 2026-11-29; ASI04–08 are from memory and should be checked against genai.owasp.org.

## Agentic risks
| Risk (OWASP) | Applies? | Where | Mitigation | Verified by |
| --- | --- | --- | --- | --- |
| ASI01 Agent Goal Hijack (prompt injection in transcripts: pasted web pages, tool output) | yes | analyzers | Prompt treats transcripts as data. Injected "do X" text can only produce a candidate, and candidates are rechecked by deterministic gates; forbidden actions and paths are rejected. | AC-15, AC-10 |
| ASI02 Tool Misuse and Exploitation | yes | scheduled task's file tools | Task's working folder limited to the vault; model never writes, only `gates.py` does; no shell or network for analyzers. | AC-10, AC-9 |
| ASI03 Identity and Privilege Abuse | low | owner's PC session | Runs as the owner locally; no tokens in the vault; GitHub token not used by the dream task. | F5 |
| ASI04 Agentic supply chain | yes | Python deps (duckdb, pyyaml) | Pinned in requirements; dependency changes are Tier 3 under the approval policy. | policy check |
| ASI05 Unexpected code execution | low | gates.py | No eval/exec of model output; JSON parsed with `json.loads` only. | code review checklist |
| ASI06 Memory and Context Poisoning | **yes, primary** | queue → future reasoning | Proposals stay `pending`/`flag-only`; never `maturity`; quotes exact-matched to chunks; raw sources hash-protected; fresh-only batches (memo [1][3]). | AC-3–6, AC-9 |
| ASI07 Insecure inter-agent communication | low | analyzer → organizer hand-off | Organizer output re-validated by gates; analyzers can't reach each other. | AC-3–5 |
| ASI08 Cascading failures | yes | a bad run repeated weekly | STOP file on breach; stalled-queue and budget stops. | AC-9, AC-14 |
| ASI09 Human-Agent Trust Exploitation | yes | owner trusting fluent proposals | Mandatory counter-evidence section and warning callout; accept ≠ verified. | AC-6 |
| ASI10 Rogue agents | low | scheduled task | Integrity snapshot catches any out-of-bounds change regardless of cause. | AC-9 |

## Application risks (STRIDE)
| Threat | Component | Mitigation | Test or check |
| --- | --- | --- | --- |
| Tampering: protected notes or transcripts modified | vault | before/after hash snapshot; BREACH + STOP | AC-9 |
| Tampering: index rewritten | `_meta/index/` | read-only connect; in snapshot | AC-9 |
| Spoofing: fake evidence (made-up chunk or quote) | gates | chunk must exist; quote verbatim ≥ 40 chars | AC-3–5 |
| Repudiation: can't tell which run wrote what | run log | `dream_run` in each proposal; JSON run log | AC-6, AC-13 |
| Information disclosure: PII leaves PC | runtime | local scheduled task; no hosted dreaming; repo holds no vault data (.gitignore) | ADR-001; repo review |
| Denial of service: queue flood | queue | cap 25; stalled-queue stop | AC-7, AC-14 |
| Elevation: proposal tries to apply itself | gates/apply | only `flag-only`; governed_apply ignores non-`accepted` | AC-15 |
| Tampering/Elevation: model step writes the vault (forged cards, status flips, bookkeeping, dropped files) | model step | ADR-002: restricted `claude -p`, no shell/web/MCP, `dontAsk`, edits allowed only in an outbox outside the vault, vault edits denied; queue and snapshot checks kept as backup | AC-17–19, AC-21, AC-9 |
| Tampering: model output injects active Markdown into cards | gates | `inert()` escapes all model and transcript text | unit tests (S-1) |
| Denial of wallet: runaway model spend | model step | `--max-budget-usd` = budget left; spend from the CLI's reported cost | AC-14, AC-20 |

## Residual risks accepted by owner
- The model's reading of transcripts can't be unit-tested; only the gates can. The first run is supervised.
- The historical control is weak (A-13).
- `main` is protected by a ruleset since the repo went public (A-12 closed 2026-11-30).
- Write restriction for the model step is enforced by Claude Code's permission system, not by the OS. A Claude Code defect, or a managed-settings mod that approves calls, could weaken it; the snapshot and queue checks remain as detective backup (ADR-002).
