# dcf-harness

An agent harness for discounted cash flow valuations.

The agent never does math in prose. It reads data, writes `assumptions.yaml`,
runs the deterministic model in `src/model/`, and interprets the output.
Checker agents write structured, sourced files. The validator resolves every source.

## Agents

| Agent | Input | Output | Web access |
|---|---|---|---|
| `accounting-explainer` | filings, `history.json` anomaly flags | `accounting/items.yaml` | no |
| `research-agent` | ticker, `as_of` | `research/dossier.yaml` | yes |
| `dcf-reviewer` | assumptions, outputs, history, accounting items, research facts | `runs/<ts>/review.yaml` | no |

Definitions are in `.claude/agents/`. Schemas are in `src/schemas/`.

## Status

- [x] Agent definitions and schemas for checker outputs
- [x] `schema.py` + `dcf.py` + method registry + tests (reproduces rareliquid AMZN and MRNO models)
- [x] Methods: D&A by PP&E roll-forward; tax losses (no shield, credit, NOL carryforward)
- [x] `compute_history` with diagnostics and anomaly flags (Refinitiv exports)
- [x] `validate.py`: errors, warnings, overrides
- [ ] `data.py` with cached snapshots
- [x] Agent layer: dcf-analyst, role hooks, skills, run/report
- [x] Agent evals: clean workspaces, scorecard, divergence report graded by the analyst
- [x] Sensitivity: tornado + WACC x g grid per run (`python -m src.sensitivity`)
- [x] Scenarios with probabilities (`python -m src.scenarios`)
- [x] Monte Carlo with copula correlations and scenario mixing (`python -m src.montecarlo`)

## Model

`src/model/schema.py` defines `assumptions.yaml`. Each component (revenue, EBIT,
D&A, capex, NWC) has a `method` that maps to a tested function in
`src/model/methods.py`. Run a valuation:

    python -m src.model.dcf companies/<TICKER>/assumptions.yaml out.json

Sign convention: `delta_nwc > 0` means NWC increased, which is a cash outflow.

## Evals

`evals/cases/*.yaml` holds reference valuations; `evals/planted_errors.yaml`
lists the errors the harness must catch. Rebuild the cases from the local
workbooks in `evals/reference/` (not committed) with
`python evals/build_reference_cases.py`.

## Pipeline (current)

    python -m src.history raw/export.xlsx --ticker MRNO --as-of 2026-06-21         --out companies/MRNO/history.json
    python -m src.validate companies/MRNO/assumptions.yaml         --history companies/MRNO/history.json --root companies/MRNO --out validator.json

`history.py` drops any fiscal year whose filing was published after `as_of`.
`validate.py` exits with code 1 on any error or unjustified warning. Justify a
warning in `assumptions.yaml` under `overrides` (`check` + `justification`).
Errors cannot be overridden.

## Agent evals

The reference valuation is one defensible answer, not the truth. Each eval
run produces a divergence report: every material difference, its value
effect (one-at-a-time attribution), and the agent's own source and rationale.
The analyst grades each difference: better | defensible | weak | wrong.

    python -m evals.prepare_workspace mrno r1      # clean copy, leakage scan
    # in ../dcf-eval-runs/mrno-r1: claude --agent dcf-analyst, paste PROMPT.md
    python -m evals.score mrno r1                  # evals/runs/mrno-r1/

Also scored: an answer key for facts with a right answer, whether the agent
raised the judgment calls that belong to the analyst, rules, and process cost.
