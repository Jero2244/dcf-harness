---
name: build-dcf
description: Step-by-step procedure to build or update a company's DCF in this harness, from raw data to a validated, reviewed run and a rendered report. Use when asked to value a company, update a valuation, or fix a failed run.
---

# Build a DCF

Work in `companies/<T>/`. Each step names its output. Do not skip a step; if a
step cannot be done, record why in `OPEN_QUESTIONS.md`.

## 1. Data (read-only inputs)

1. Check `raw/` for the latest annual filing and a Refinitiv export. The user
   adds files there; you cannot download from EDGAR (it needs the user's
   contact details). If a filing is missing, ask for it.
2. Convert HTML filings: `python -m src.tools.filings to-text raw/<file>.htm`.
3. Build history: `python -m src.history raw/<export>.xlsx --ticker <T> --as-of <as_of> --out companies/<T>/history.json`.
   Note `meta.dropped_after_as_of`, `diagnostics.ramp_up_years` and the anomaly flags.
4. Measure peer betas once the peer set is chosen (after research):
   `python -m src.beta raw/<prices>.xlsx --as-of <as_of> --pair <PEER>=<BENCH> ... --out companies/<T>/betas.json`
   (estimate-wacc skill). If `raw/` has no price export for the peers, ask the user for one.

## 2. Explain and research (delegate, in parallel)

- `accounting-explainer` → `accounting/items.yaml`: one item per anomaly flag.
- `research-agent` → `research/dossier.yaml`: facts, drivers, gaps (opinions kept apart).

Read both outputs. Unexplained items with large amounts go to `OPEN_QUESTIONS.md`.

## 3. Draft `assumptions.yaml`

Start from `companies/<T>/assumptions.yaml` if it exists; otherwise from the
schema (`src/model/schema.py`). For each component, read its method card and
record the choice:

| Component | Card |
|---|---|
| revenue, EBIT | [methods/operating.md](methods/operating.md) |
| D&A, capex | [methods/da_capex.md](methods/da_capex.md) |
| NWC | [methods/nwc.md](methods/nwc.md) |
| tax | [methods/tax.md](methods/tax.md) |
| terminal value | [methods/terminal.md](methods/terminal.md) |
| bridge | [methods/bridge.md](methods/bridge.md) |
| WACC | the `estimate-wacc` skill |

Rules for every input:
- `source` resolves: `filing:<file> p.<page>` (find pages with
  `python -m src.tools.filings find raw/<file>.txt "<pattern>"`),
  `derived:<key in history.json>`, `accounting:acc-NNN`, `research:fact-NNN`,
  `data:<key>`, or `judgment:<who>`.
- `rationale` says why this value, in one or two sentences. A `judgment:` source
  needs the argument in the rationale (20+ characters, checked).
- Convert units and currency explicitly and state the rate and its source.
- Apply the approved lessons in `playbook/lessons/approved/` that match the company.

### Scenarios and uncertainty (optional)

Add them when the value depends on a discrete event (an opening date, a
refinancing, a licence), when equity is thin against claims, or when the user
asks. Formats: `src/scenarios.py` and `src/montecarlo.py` docstrings; paths and
ops: `src/model/changes.py`.

- `scenarios:` discrete outcomes. Each has a probability (they sum to 1),
  `source`, `rationale` and `changes` to inputs that exist. An empty `changes`
  list is the assumptions as they are. Every scenario must pass the validator.
- `uncertainty:` continuous risk around the plan. One variable per input path,
  with a distribution. Centre it on the plan (add: mean or mode 0; scale: 1).
  If evidence says the plan is biased, fix the plan, not the distribution.
  Correlate only where a source or the user gives a reason. Set `use_scenarios`
  to draw the scenarios too.
- Do not count one risk twice: a risk in a scenario does not also go in a
  distribution tail. The spread of values never changes the WACC.
- Probabilities and distributions are judgment. Take them from research facts
  or ask the user (step 7) and cite `judgment:user`. Do not invent them.

## 4. Run and fix

`python -m src.run companies/<T>` → `runs/<id>/` (outputs, validator, manifest).

- Errors: fix the assumptions. Errors cannot be overridden.
- Warnings: fix, or justify under `overrides` with evidence. If only the user
  can decide, ask (step 7). Never justify a warning just to pass.
- To test a choice, edit, run, compare `outputs.json` across runs, and revert.
  Report the value impact of every judgment call you raise with the user.
- With `scenarios:`: `python -m src.scenarios companies/<T>` → `scenarios.json`
  (value per scenario, probability-weighted value). It refuses if a scenario
  fails the validator.
- With `uncertainty:`: `python -m src.montecarlo companies/<T>` →
  `montecarlo.json` (percentiles, P(value > 0), drivers). It refuses if more
  than 5% of draws are rejected: narrow or truncate the distributions.

## 5. Review

Ask `dcf-reviewer` to review the latest passed run (it writes
`runs/<id>/review.yaml`). For each finding: fix and rerun, or set
`status: rejected` with a `response` of 20+ characters. A new run needs a new
review. Repeat until no high finding is open (maximum 3 rounds; then ask the user).

## 6. Report

Write `report.template.md`: thesis, value bridge, key drivers and sensitivities,
risks, open questions, then the analyst cross-check (now you may read
`opinions`). Every number is a placeholder, e.g. `{{value_per_share|money}}`,
`{{wacc.wacc|pct2}}`, `{{years.4.ebit|money0}}`, `{{terminal.pv_nol|money0}}`.
Run `python -m src.sensitivity companies/<T>` on the reviewed run before you
write the sensitivities. It writes `runs/<id>/sensitivity.json`: a tornado
(each driver down/up by a fixed step, sorted by swing) and a WACC x terminal
growth grid (x exit multiple if there is no Gordon part). Use its placeholders,
e.g. `{{sensitivity.tornado.0.label}}`,
`{{sensitivity.tornado.0.swing_per_share|money}}`,
`{{sensitivity.grid.value_per_share.0.4|money}}`. A case the model refused
renders as "n/a"; say why in the prose.
With scenarios or Monte Carlo, report the range and the method together:
`{{scenarios.weighted_value_per_share|money}}` next to the base value, P10 / P50 /
P90 (`{{montecarlo.value_per_share.p10|money}}`), the mean minus the base
(`{{montecarlo.mean_minus_base_per_share|money}}`), the rejected draws and the
largest drivers. The base value stays the headline; the range describes it.
Render: `python -m src.report companies/<T>`. It refuses a failed run and
typed-in numbers.

## 7. Hand-off and lessons

- Questions for the user → `OPEN_QUESTIONS.md`: numbered, each with options and
  value impact (from runs, not estimates).
- Something you learned that applies beyond this company → propose a lesson in
  `playbook/lessons/proposed/les-<ticker>-NNN.yaml` (format in
  `playbook/lessons/README.md`). The user approves lessons; you do not.
