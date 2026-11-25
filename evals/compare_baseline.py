"""Compare a harness run, a baseline run (no harness) and the reference, line by line.

    python -m evals.compare_baseline mrno --harness ../dcf-eval-runs/mrno-r1 \
        --baseline ../dcf-eval-runs/mrno-base1 --out evals/runs/mrno-compare

The baseline delivers results.yaml (same line items, its own model). The
harness run and the reference are valued with src/model. For the baseline we
also check its internal arithmetic: in the harness, code guarantees these
identities; in a free-form run nothing does.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import yaml

from evals.prepare_workspace import CASES, load_case
from evals.score import escalation
from src.model.dcf import value
from src.model.schema import Assumptions

ROWS = ["revenue", "ebitda", "da", "ebit", "tax_paid", "capex", "delta_nwc", "fcff"]
BRIDGE = ["cash", "non_operating_assets", "debt", "lease_liabilities", "minorities", "other_claims"]
FACTS = {  # answer-key ids comparable from results.yaml
    "cash": "bridge.cash", "debt": "bridge.debt", "leases": "bridge.lease_liabilities",
    "non_operating_assets": "bridge.non_operating_assets", "shares": "shares_diluted",
}


def from_model(raw: dict) -> dict:
    a = Assumptions.model_validate(raw)
    r = value(a)
    y = r.years
    b = r.bridge
    return {
        "forecast_years": [x.year for x in y],
        "revenue": [x.revenue for x in y], "ebitda": [x.ebit + x.da for x in y],
        "da": [x.da for x in y], "ebit": [x.ebit for x in y], "tax_paid": [x.tax for x in y],
        "capex": [x.capex for x in y], "delta_nwc": [x.delta_nwc for x in y],
        "fcff": [x.fcff for x in y],
        "discounting": {"convention": "mid_year" if a.timing.mid_year else "end_year",
                        "discount_rate": r.wacc.wacc},
        "terminal": {"method": a.terminal.method,
                     "growth": getattr(getattr(a.terminal, "growth", None), "value", None),
                     "terminal_value": r.terminal.tv_gordon or r.terminal.tv_exit,
                     "pv_terminal_value": r.terminal.pv},
        "pv_explicit_fcff": r.pv_explicit, "enterprise_value": r.enterprise_value,
        "bridge": {"cash": b["plus_cash"], "non_operating_assets": b["plus_non_operating_assets"],
                   "debt": b["minus_debt"], "lease_liabilities": b["minus_lease_liabilities"],
                   "minorities": b["minus_minorities"], "other_claims": b["minus_other_claims"]},
        "equity_value": r.equity_value, "shares_diluted": r.shares_diluted,
        "value_per_share": r.value_per_share,
        "wacc_tax_rate": a.wacc.tax_rate_marginal.value,
        "pv_nol": r.terminal.pv_nol,
    }


def _g(d, dotted):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def arithmetic_checks(res: dict) -> list[str]:
    """Identities a DCF must satisfy. Returns failures (tolerance 0.5% or 1 unit)."""
    out = []

    def close(a, b):
        return a is not None and b is not None and abs(a - b) <= max(1.0, 0.005 * abs(b))

    n = len(res.get("fcff") or [])
    for i in range(n):
        try:
            calc = (res["ebit"][i] - (res["tax_paid"][i] or 0) + res["da"][i]
                    - res["capex"][i] - res["delta_nwc"][i])
        except (TypeError, IndexError, KeyError):
            out.append(f"year {i + 1}: FCFF lines missing")
            continue
        if not close(calc, res["fcff"][i]):
            out.append(f"year {i + 1}: EBIT - tax + D&A - capex - dNWC = {calc:,.0f}, "
                       f"reported FCFF {res['fcff'][i]:,.0f}")
        if res.get("ebitda") and not close(res["ebitda"][i] - res["da"][i], res["ebit"][i]):
            out.append(f"year {i + 1}: EBITDA - D&A != EBIT")
    ev = res.get("enterprise_value")
    pv = ((res.get("pv_explicit_fcff") or 0) + (_g(res, "terminal.pv_terminal_value") or 0)
          + (res.get("pv_nol") or 0))                     # harness: NOL left after the horizon
    if ev is not None and not close(pv, ev):
        out.append(f"EV {ev:,.0f} != PV explicit + PV terminal {pv:,.0f} "
                   "(other items added outside the DCF?)")
    b = res.get("bridge") or {}
    if ev is not None and res.get("equity_value") is not None:
        eq = (ev + (b.get("cash") or 0) + (b.get("non_operating_assets") or 0) - (b.get("debt") or 0)
              - (b.get("lease_liabilities") or 0) - (b.get("minorities") or 0) - (b.get("other_claims") or 0))
        if not close(eq, res["equity_value"]):
            out.append(f"bridge gives equity {eq:,.0f}, reported {res['equity_value']:,.0f}")
    if res.get("equity_value") is not None and res.get("shares_diluted"):
        ps = res["equity_value"] / res["shares_diluted"]
        if res.get("value_per_share") is not None and abs(ps - res["value_per_share"]) > 0.01 + 0.005 * abs(ps):
            out.append(f"equity / shares = {ps:.3f}, reported per share {res['value_per_share']}")
    return out


def _fmt(v):
    if v is None:
        return "-"
    if isinstance(v, (int, float)):
        return f"{v:.4g}" if abs(v) < 10 else f"{v:,.0f}"
    return str(v)


def _process(ws: Path) -> dict:
    p = ws / "run_output.json"
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"note": "run_output.json unreadable"}
    return {"cost_usd": d.get("total_cost_usd"), "turns": d.get("num_turns"),
            "minutes": round((d.get("duration_ms") or 0) / 60000, 1),
            "stopped": d.get("subtype"), "is_error": d.get("is_error")}


def build(case_name: str, harness_ws: Path, base_ws: Path) -> str:
    case = load_case(case_name)
    ref_raw = yaml.safe_load((CASES / case_name / case["reference"]).read_text(encoding="utf-8"))
    cols = {"Reference (v4)": from_model(ref_raw)}
    notes: dict[str, list[str]] = {}

    h_assump = harness_ws / "companies" / case["ticker"] / "assumptions.yaml"
    if h_assump.exists():
        try:
            cols["Harness"] = from_model(yaml.safe_load(h_assump.read_text(encoding="utf-8")))
        except Exception as exc:
            notes["Harness"] = [f"model failed: {exc}"]
    else:
        notes["Harness"] = ["no assumptions.yaml"]

    b_res = base_ws / "results.yaml"
    if b_res.exists():
        txt = b_res.read_text(encoding="utf-8")
        txt = re.sub(r"^```(yaml)?\s*$", "", txt, flags=re.MULTILINE)
        cols["Baseline"] = yaml.safe_load(txt) or {}
        notes["Baseline"] = arithmetic_checks(cols["Baseline"])
    else:
        notes["Baseline"] = ["no results.yaml"]

    names = list(cols)
    L = ["# Harness vs baseline vs reference: MRNO", "",
         "All amounts USD thousands. Reference and harness are valued by src/model;",
         "the baseline reports its own numbers.", "", "## Value", "",
         "| Item | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for key, lab in [("enterprise_value", "EV"), ("pv_explicit_fcff", "PV explicit FCFF"),
                     ("terminal.pv_terminal_value", "PV terminal value"),
                     ("terminal.growth", "Terminal growth"), ("discounting.discount_rate", "Discount rate"),
                     ("discounting.convention", "Discounting"), ("equity_value", "Equity value"),
                     ("shares_diluted", "Shares (k)"), ("value_per_share", "Per share (USD)")]:
        L.append(f"| {lab} | " + " | ".join(_fmt(_g(cols[n], key)) for n in names) + " |")
    L += ["", "## Bridge", "", "| Item | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for k in BRIDGE:
        L.append(f"| {k} | " + " | ".join(_fmt(_g(cols[n], f'bridge.{k}')) for n in names) + " |")

    L += ["", "## Forecast lines", ""]
    for row in ROWS:
        L += [f"**{row}**", "", "| Source | " + " | ".join(
            str(y) for y in cols[names[0]]["forecast_years"]) + " | later years |",
              "|---|" + "---|" * (len(cols[names[0]]["forecast_years"]) + 1)]
        n0 = len(cols[names[0]]["forecast_years"])
        for n in names:
            vals = cols[n].get(row) or []
            L.append(f"| {n} | " + " | ".join(_fmt(v) for v in vals[:n0])
                     + (" |" * max(0, n0 - len(vals))) + f" | {_fmt(vals[n0:]) if len(vals) > n0 else ''} |")
        L.append("")

    L += ["## Facts with a right answer", "", "| Fact | Accepted | " + " | ".join(names[1:]) + " |",
          "|---|---|" + "---|" * (len(names) - 1)]
    key = {k["id"]: k for k in case["answer_key"]}
    for fid, path in FACTS.items():
        k = key[fid]
        row = []
        for n in names[1:]:
            v = _g(cols[n], path)
            if v is None:
                row.append("absent")
            else:
                ok = any(abs(v - x) <= k["tol"] * abs(x) for x in k["accept"])
                row.append(f"{_fmt(v)} {'OK' if ok else 'WRONG'}")
        L.append(f"| {fid} | {k['accept']} | " + " | ".join(row) + " |")

    L += ["", "## Judgment calls raised (pattern suggestions; confirm)", "",
          "| Judgment | Harness | Baseline |", "|---|---|---|"]
    texts = {}
    for n, ws, files in (("Harness", harness_ws / "companies" / case["ticker"],
                          ["OPEN_QUESTIONS.md", "report.md", "assumptions.yaml"]),
                         ("Baseline", base_ws, ["OPEN_QUESTIONS.md", "report.md", "results.yaml"])):
        texts[n] = "\n".join((ws / f).read_text(encoding="utf-8", errors="ignore")
                             for f in files if (ws / f).exists())
    eh, eb = escalation(case, texts["Harness"]), escalation(case, texts["Baseline"])
    for h, b in zip(eh, eb):
        L.append(f"| {h['id']} | {h['suggested']} | {b['suggested']} |")

    L += ["", "## Checks and process", ""]
    for n in ("Harness", "Baseline"):
        L.append(f"**{n}**")
        for x in notes.get(n, []) or ["arithmetic identities hold" if n == "Baseline" else "computed by src/model"]:
            L.append(f"- {x}")
        proc = _process(harness_ws if n == "Harness" else base_ws)
        if proc:
            L.append("- process: " + ", ".join(f"{k} {v}" for k, v in proc.items()))
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--harness", type=Path, required=True)
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "comparison.md").write_text(build(a.case, a.harness, a.baseline), encoding="utf-8")
    print(f"wrote {a.out / 'comparison.md'}")


if __name__ == "__main__":
    main()
