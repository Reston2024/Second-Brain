# Feasibility scan (step 02)
Date: 2026-11-29  Searches run: 8 (plus 3 page fetches and a read-only survey of the vault on the owner's PC)  Time-box: about 10 searches
Skills used: anthropic-skills:gate-spec-tool (tool vetting, short form)

## Prior art
| Existing option | What it covers | Gap for us | Source (date) |
| --- | --- | --- | --- |
| Karpathy "LLM Wiki" pattern | raw/ (immutable) → LLM-owned wiki/ with index; ingest, query, lint | No provenance or trust grading; lint is the LLM grading itself | [1] gist (Apr 2026), [2] |
| Owner's vault (TEST_Claud Second Brain) | 356 transcripts, 386 traces, ~1,273 derived notes, maturity ladder (0 evergreen / ~33 tended), DuckDB index (38,266 embeddings), vault-ask, promote.py, check_quotes, 70-Connections proposal queue | Cross-conversation synthesis "not attempted"; ingest stops 2026-08-20; no index.md/hot cache; lint not scheduled; measured 40.0% material defect rate (n=50, Wilson 95% 27.6–53.8%) | vault AGENTS.md, _meta/roadmap.md (read 2026-11-29) |
| Anthropic Managed Agents Dreams (hosted) | Reads memory store + 1–100 sessions, writes a NEW store; input never modified | Research preview (waitlist); inputs must be Managed Agents sessions; not ZDR- or HIPAA-eligible | [3] docs (read 2026-11-29) |
| Cookbook "Dreaming with a dynamic workflow" | Analyze (one Haiku analyzer per transcript) → organize (merge, conflicts marked "CONFLICT", index); verify claims against transcripts; coverage check; ~$8 per ~12 MB of transcripts | Runs inside Managed Agents cloud sessions, not locally; nightly mode has no review step and updates the store in place | [4] cookbook (read 2026-11-29) |
| Claude Code Auto-dream | Background consolidation of Claude Code's own memory files | Not in Anthropic's Claude Code memory docs; community reports a gated rollout; touches ~/.claude memory only, not a vault | [5] docs, [6] community (Mar 2026) |

## GATE-SPEC tool dispositions (short form)
| Tool | Verdict | Disposition | Basis |
| --- | --- | --- | --- |
| Hosted Dreams API | YELLOW | Do not run on vault data; synthetic data only | Architecture-level egress of PII transcripts to a non-ZDR service (Gate 1); research preview (Gate 6) |
| Cookbook recipe (as code) | GREEN as a design reference | Port the method, not the runtime | Its verify / conflict / coverage rules match the vault's discipline; runtime is cloud-only |
| Claude Code Auto-dream | UNVERIFIED | Not relied on | No first-party documentation (Gate 5) |

## Hard blockers (license, platform, data access, regulation)
- None for a local build. Hosted dreaming is blocked for vault data by data class (PII) and the owner's local-first rule, not by law.
- Precondition (revised 2026-11-29, owner decision): no second account. The agent uses a restricted fine-grained token on the owner's account; G4 is the owner's merge click.
- Packaging defect found during intake: the installed project-intake skill is missing `assets/repo-kit/.claude/` and `.github/` (the sync drops dot-folders). Workaround used here: kit copied from the v1.1.0 package. Fix: v1.1.1 ships them as `dot-claude/` and `dot-github/`, renamed at scaffold.

## Top 3 risks
1. **Invented connections** (the vault's own named failure mode) amplified by a compile/dream layer. Mitigation: proposals only into 70-Connections; every claim cites a chunk_id; nothing auto-written to notes.
2. **No measurable gain.** Compiled pages could be no more accurate than today's 40% defect seed notes. Mitigation: pre-registered sampled defect measurement; keep the dream pass only if the owner's accept rate on its proposals beats the existing extractors.
3. **Live index damage.** build_index.py deletes its output before rebuilding (vault constraint C-18). Mitigation: all new tools open the DuckDB index read-only; any rebuild is done on a copy.

## Verdict
proceed with conditions: (a) local-only runtime on the owner's PC, no vault data to hosted services; (b) proposals-only writes; (c) agent machine account created before step 10; (d) success measured by sampled defect rate and accept rate, not by volume.

## Sources
[1] Karpathy, "LLM Wiki", GitHub gist, Apr 2026, https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
[2] "Building an LLM Wiki with Claude Code and Obsidian", Medium, 2026, https://medium.com/@manavghosh/building-an-llm-wiki-with-claude-code-and-obsidian-eb6c0990e723
[3] Anthropic, "Dreams", Claude Platform docs, read 2026-11-29, https://platform.claude.com/docs/en/managed-agents/dreams
[4] Anthropic, "Recipe: Dreaming with a dynamic workflow", Claude Cookbook, read 2026-11-29, https://platform.claude.com/cookbook/managed-agents-cma-dreaming-with-a-dynamic-workflow
[5] Anthropic, Claude Code memory docs, read 2026-11-29, https://code.claude.com/docs/en/memory
[6] "Anthropic tests 'auto dream' to clean up Claude Code's memory", Tessl, 26 Mar 2026, https://tessl.io/blog/anthropic-tests-auto-dream-to-clean-up-claudes-memory/
