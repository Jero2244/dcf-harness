# Handoff

Last updated: 2026-11-25. Read this at the start of a new session.

## Pending for the analyst (you)

1. **Grade the harness eval run.** Open `evals/runs/mrno-r1/divergence.md`. It has 7 material
   differences between the harness agent and your v4, each with its value effect and the
   agent's own reasons. Write a grade for each in `evals/runs/mrno-r1/grades.yaml`:
   better | defensible | weak | wrong (+ comment).
2. **Compare with the baseline.** Read `evals/runs/mrno-compare/comparison.md` (reference vs
   harness vs a plain Claude Code run without the harness). The baseline's files are in
   `evals/runs/mrno-compare/baseline/`.
3. **Review the proposed lessons** in `playbook/lessons/proposed/`. Move the ones you approve to
   `playbook/lessons/approved/` (only you may do this).
4. **Confirm the escalation rows** in `evals/runs/mrno-r1/scorecard.md` (column "Confirmed").

## Results of the first comparison (MRNO, one run each)

| | v4 (reference) | Harness | Baseline |
|---|---|---|---|
| EV (USD k) | 104,530 | 101,065 | 117,150 |
| Per share | -3.73 | -4.11 | -2.29 |
| Cost / time | - | US$37.3 / 34 min | US$7.1 / 13 min |

- EVs are close; the per-share gap is mostly the bridge (condos and GIC II land in the baseline).
- Harness: consistent report (placeholders), 34 runs, 3 review rounds, 17-source research.
- Baseline: 5x cheaper; found the CBRE appraisals, restricted cash detail and the correct
  share count (79,718,832 at 2025-12-31, p.F-58; now fixed in v4: -3.62 -> -3.73 per share);
  but its report.md does not match its own results.yaml.
- Both runs hit the usage limit; the harness run was resumed. n = 1: not a ranking.

## Open work items (for Claude)

- Answer key (`evals/agent_cases/mrno/case.yaml`): check total claims (debt + leases +
  other claims) instead of per-line classification; separate "fact found" from "fact used"
  (the harness found the NOL but chose 0).
- Escalation patterns missed two baseline questions (NWC as payables claim; Cancun margins):
  widen the patterns or move to judge-assisted matching.
- Candidate lessons from the baseline: cross-check DCF EV against appraisals in the filing;
  take the share count at the valuation date from the filing, not the vendor (could be a
  validator rule); per-segment / per-key revenue build for hotels.
- Not built yet: reviewer test with planted errors, runs 3+ for stability, LLM judge
  (calibrate on the analyst's grades from runs 1-2).
- Eval workspaces live outside the repo in `../dcf-eval-runs/` (mrno-r1 used, mrno-r2 unused,
  mrno-base1 baseline).

## State of the harness

See `README.md` (status) and `CLAUDE.md` (rules, layout, commands). 142 tests pass.
Valuation mode: `claude --agent dcf-analyst`. Hooks worked in the live headless run
(1 refusal logged; the stop gate let the run finish only after a passed, reviewed run and report).
