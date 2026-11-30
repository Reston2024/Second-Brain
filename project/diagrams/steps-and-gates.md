<!-- Generated from workflow/workflow.yaml - do not edit by hand -->
# Steps and gates (workflow v1.1.0)

| Step | Phase | Owner | What happens | Outputs | Skills invoked |
| --- | --- | --- | --- | --- | --- |
| 01 Intake | frame | You | Goal, users, risk tier, data class, regulatory flags, deadline, budget cap | project.yaml | mattpocock-skills:to-questionnaire |
| 02 Feasibility scan | frame | Claude | Dated scan of prior art, blockers and obvious risks; vet any tool or dependency | feasibility-scan.md | anthropic-skills:gate-spec-tool, anthropic-skills:gate-spec-repo |
| 03 Brainstorm | frame | Claude | 3-5 options with cost, risk and the strongest objection to each; steelman discarded ideas | brainstorm.md | superpowers:brainstorming, product-management:product-brainstorming |
| 04 Pick | frame | You | Choose, merge, or stop and archive the brief | F1-idea-brief.md | - |
| 05 Verified research | design | Claude | Dated sources, claim-level citations, conflicts, null results, steelman; if it overturns the idea, reopen G0 | research-memo.md | anthropic-skills:deep-research, anthropic-skills:gate-spec-claim |
| 06 Clarify | design | You | Resolve every high-severity assumption before the spec is drafted | assumption-risk-register.md | mattpocock-skills:grill-me |
| 07 Spec and design | design | Claude | EARS requirements with AC IDs (F2), acceptance tests, ADR (F3), threat model | F2-spec.md, F3-adr.md, threat-model.md, tests/acceptance/ | mattpocock-skills:to-spec, documentation-generation:architecture-decision-records, claude-security:threat-model, security-scanning:stride-analysis-patterns |
| 07b Regulatory artifacts (only if regulatory_flags) | design | Claude | Only when intake flags FDA, HIPAA or EU AI Act; classification decision is yours | regulatory/ | ai-governance-legal:use-case-triage, ai-governance-legal:reg-gap-analysis, privacy-legal:pia-generation |
| 08 Production plan | design | Claude | Risk-tiered tests, rollout, recovery, budget caps, and the canary policy (metrics, window, sample, limits) frozen here | production-plan.md, canary-policy.yaml | superpowers:writing-plans, observability-monitoring:slo-implementation |
| 09 Build forms | build | Claude | Task brief F4, agent permissions F5 (mirrored in .claude/settings.json and the agent's fine-grained token), change record F6 | F4-agent-task-brief.md, F5-agent-permissions.md, F6-change-record.md | mattpocock-skills:to-tickets, anthropic-skills:coding-agent-security-baseline |
| 10 Build and verify | build | Claude | Isolated worktree, tests first, repo verify skill, evidence pack; escalate after 3 failed rounds or at the budget cap | evidence-pack/ | superpowers:using-git-worktrees, superpowers:test-driven-development, superpowers:verification-before-completion, anthropic-skills:agent-verification-gate |
| 11 Independent review | build | Reviewer agent | Fresh reviewer context, severity-tagged findings, diff-triggered checklist, clean CI on the head SHA | review-report.md | review-council:review-council, claude-security:ci-review |
| 12 Pull request form | build | You | F9 confirms intent, scope, evidence and risk acceptance (directions in every field) | F9-pr-form.md | git-pr-workflows:git-workflow |
| 13 Prepare release | release | CI | On merge to main: build once in trusted CI, attest provenance, publish the digest (F7) | F7-release-checklist.md | engineering:deploy-checklist |
| 14 Learn | release | Claude | Postmortem F8 every project (short) or incident (full); misses become checklist rules; skill edits go through review | F8-postmortem.md | incident-response:postmortem-writing |
| R Recover (only if canary_breach) | release | CI | Execute the rollback from the plan, verify recovery, record the incident | rollback-record.md | incident-response:incident-runbook-templates |

| Gate | After | Approver | Mechanism | Hold if | On hold go to |
| --- | --- | --- | --- | --- | --- |
| G0 Approve F1 for discovery | 04 | You | record (chat approval allowed) | feasibility gaps; unmitigated high risk; no kill criteria in F1 | 03 |
| G1 Accept spec | 07b | You | record (chat approval allowed) | missing EARS acceptance criteria; acceptance test missing for an AC; open high-severity assumption; threat model incomplete | 07 |
| G2 Approve design and production plan | 08 | You | record (chat approval allowed) | no rollback path; canary limits not set; budget cap not set; regulatory artifact missing; residual risk not accepted | 08 |
| G3 CI passes on the head commit | 11 | CI | required checks gatecheck, acceptance and policy (policy runs from the base branch) | failed acceptance check; stale evidence SHA; unresolved must-fix finding; protected path changed without tier 3; gatecheck failure | 10 |
| G4 You approve the merge | 12 | You | you click Merge after the required checks pass (one account: GitHub cannot tell you from the agent, so the agent's merge block is a guardrail, not a boundary; release still needs you) | evidence gaps; scope breach; stale checks; PR form incomplete | 10 |
| G5 Authorize and canary the approved digest | 13 | You | you run the authorize-canary workflow; it refuses any actor but B2P_OWNER and verifies attestation and digest | provenance verification fails; digest mismatch; actor is not the owner | 13 |
| G6 Promote after a healthy canary | G5 | You | you run the promote workflow; canary_check fails closed and the digest must equal G5 | missing telemetry (hold); limit breach (stop and recover); digest differs from G5 | R |

## Rework routes
- 05 -> G0: research overturns the idea
- G6 -> R: canary breach
- R -> 14: recovery verified
- any_gate -> affected_step: material input changes after approval

## Tiers
- Tier 1 Low: docs, tests-only, scripts, non-production tooling; fast lane skips steps 02, 03, 05, 06, 11
- Tier 2 Standard: runtime behavior of product code
- Tier 3 High: auth, payments, PII/PHI, infrastructure, CI, dependencies, agent configuration, migrations; Second independent review pass and a security review recorded in review-report.md; rollback rehearsed before G5; owner accepts residual risk at G2
