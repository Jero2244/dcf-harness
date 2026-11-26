"""scenarios: value each named scenario of the latest passed run and weight by probability.

    python -m src.scenarios companies/MRNO

assumptions.yaml:

    scenarios:
      - name: base
        probability: 0.6
        source: "judgment:user"
        rationale: "GIC I opens Q4 2026 as planned (20-F p.F-8)"
        changes: []                                  # the assumptions as they are
      - name: opening_delay
        probability: 0.4
        source: "research:fact-012"
        rationale: "Opening one year late: revenue ramp shifts by a year"
        changes:
          - {path: forecast.revenue.growth.values, op: set, value: [0.05, 0.35, 0.25, 0.025, 0.025]}
          - {path: forecast.ebit.margin.values, op: add, value: -0.02}
          - {path: wacc, op: add, value: 0.01}       # the rate used

Paths and ops: see src/model/changes.py. Probabilities sum to 1 (the schema checks).

Each scenario is a changed copy of the run snapshot. The schema and the full
validator (validate.py) check it again. A validator error or a model refusal in
any scenario refuses the command: a scenario must be a valid model. Validator
warnings are listed per scenario, but do not block (an upside case may well sit
above history). Writes runs/<LATEST>/scenarios.json ({{scenarios.*}} in the report).

The probability-weighted value is a weighted mean of per-share values. It is not
the value at weighted inputs; the difference shows how non-linear the model is.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from src.model import changes
from src.model.dcf import compute_wacc, value
from src.model.schema import Assumptions
from src.run import RunRefused, latest_passed
from src.validate import validate


def rate_used(d: dict) -> float:
    return compute_wacc(Assumptions.model_validate(d)).wacc


def scenario_dict(a: Assumptions, name: str) -> dict:
    """Run-snapshot inputs with the changes of scenario `name` applied in order."""
    sc = next(x for x in a.scenarios if x.name == name)
    d = copy.deepcopy(a.core())
    for c in sc.changes:
        changes.apply(d, c.path, c.op, c.value, rate_used, label=f"scenario {name}")
    return d


def analyse(a: Assumptions, history: dict | None = None, root: Path | None = None) -> dict:
    if not a.scenarios:
        raise ValueError("assumptions.yaml has no scenarios")
    base = value(a)
    rows, problems = [], []
    for sc in a.scenarios:
        row = {"name": sc.name, "probability": sc.probability, "source": sc.source,
               "rationale": sc.rationale, "changes": [c.model_dump() for c in sc.changes]}
        try:
            sa = Assumptions.model_validate(scenario_dict(a, sc.name))
        except (ValidationError, ValueError) as exc:
            problems.append(f"{sc.name}: schema: " + " ".join(str(exc).splitlines()[:3]))
            rows.append(row)
            continue
        rep = validate(sa, history, root)
        row["validator_errors"] = [f"{e.check}: {e.message}" for e in rep.errors]
        row["validator_warnings"] = [f"{w.check}: {w.message}" for w in rep.warnings
                                     if not w.justified]
        if rep.errors:
            problems.append(f"{sc.name}: " + "; ".join(row["validator_errors"]))
        else:
            r = value(sa)
            row.update(enterprise_value=r.enterprise_value, equity_value=r.equity_value,
                       value_per_share=r.value_per_share, wacc=r.wacc.wacc,
                       tv_share_of_ev=r.tv_share_of_ev)
        rows.append(row)
    out = {"base": {"enterprise_value": base.enterprise_value,
                    "equity_value": base.equity_value,
                    "value_per_share": base.value_per_share},
           "scenarios": rows, "problems": problems}
    if problems:
        return out
    for k in ("enterprise_value", "equity_value", "value_per_share"):
        out[f"weighted_{k}"] = sum(r["probability"] * r[k] for r in rows)
    out["weighted_minus_base_per_share"] = (out["weighted_value_per_share"]
                                            - base.value_per_share)
    out["per_share_min"] = min(r["value_per_share"] for r in rows)
    out["per_share_max"] = max(r["value_per_share"] for r in rows)
    out["prob_per_share_positive"] = sum(r["probability"] for r in rows
                                         if r["value_per_share"] > 0)
    return out


def main(company_dir: str) -> int:
    root = Path(company_dir)
    try:
        run_id, folder, a, _ = latest_passed(root)
    except RunRefused as exc:
        print(f"REFUSED: {exc}")
        return 1
    if not a.scenarios:
        print("REFUSED: assumptions.yaml has no scenarios section")
        return 1
    hpath = root / "history.json"
    history = json.loads(hpath.read_text(encoding="utf-8")) if hpath.exists() else None
    out = analyse(a, history, root)
    if out["problems"]:
        print(f"REFUSED: a scenario is not a valid model (run {run_id}):")
        for p in out["problems"]:
            print(f"  {p}")
        return 1
    out["run_id"] = run_id
    (folder / "scenarios.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"scenarios for run {run_id}: base per share {out['base']['value_per_share']:,.2f}")
    print(f"  {'scenario':<24} {'prob':>6} {'EV':>14} {'per share':>10}  unjustified warnings")
    for r in out["scenarios"]:
        print(f"  {r['name']:<24} {r['probability']:>6.1%} {r['enterprise_value']:>14,.1f} "
              f"{r['value_per_share']:>10,.2f}  {len(r['validator_warnings'])}")
    print(f"  {'weighted':<24} {1:>6.0%} {out['weighted_enterprise_value']:>14,.1f} "
          f"{out['weighted_value_per_share']:>10,.2f}")
    print(f"  file: {folder / 'scenarios.json'}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m src.scenarios companies/<TICKER>")
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
