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
- [ ] `schema.py` + `dcf.py` + tests
- [ ] `compute_history` with anomaly flags
- [ ] `validate.py`
- [ ] `data.py` with cached snapshots
- [ ] Main agent loop, evals
