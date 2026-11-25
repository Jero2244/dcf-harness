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
- [x] `schema.py` + `dcf.py` + method registry + tests (reproduces rareliquid AMZN models)
- [ ] `compute_history` with anomaly flags
- [ ] `validate.py`
- [ ] `data.py` with cached snapshots
- [ ] Main agent loop, evals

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
