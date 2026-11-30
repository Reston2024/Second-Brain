# project/

This folder holds every record for one project. The skill fills it from the templates in
`references/forms/`.

| File | Written at | Who |
| --- | --- | --- |
| project.yaml | 01 Intake | Claude, from your pop-up answers |
| record.jsonl | every gate | tools/record.py only (append-only, hash-chained) |
| feasibility-scan.md, brainstorm.md | 02-03 | Claude |
| F1-idea-brief.md | 04 | Claude, from your pick; you approve at G0 |
| research-memo.md | 05 | Claude |
| assumption-risk-register.md | 05-06 | Claude, resolved with you |
| F2-spec.md, F3-adr.md, threat-model.md | 07 | Claude; you accept at G1 |
| regulatory/ | 07b | Claude drafts, you decide (only if flagged) |
| production-plan.md, canary-policy.yaml | 08 | Claude; you approve at G2 |
| F4, F5, F6 | 09 | Claude |
| evidence-pack/, review-report.md | 10-11 | builder, independent reviewer |
| F9-pr-form.md | 12 | **you** |
| F7-release-checklist.md, rollback-record.md | 13, R | CI + Claude |
| F8-postmortem.md | 14 | Claude, reviewed by you |
| diagrams/ | any time | tools/render_diagrams.py |

The acceptance tests live in `tests/acceptance/` at the repository root. They are frozen after G1.
