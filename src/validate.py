"""validate.py: checks on assumptions + model output (+ history.json when available).

Severity
--------
error    blocks the run. Cannot be overridden.
warning  must be justified in assumptions.yaml:
             overrides:
               - check: tv_share_high
                 justification: "High-growth phase ends after 2035; see fade assumptions"
         A warning without a matching override (justification >= 20 chars) fails the run.

    python -m src.validate companies/MRNO/assumptions.yaml \
        --history companies/MRNO/history.json --root companies/MRNO --out validator.json
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel

from src.model.dcf import Result, value
from src.model.schema import (Assumptions, BetaRelevered, NwcNone, Series, Sourced, TerminalBlend,
                              TerminalGordon)

UNITS = {"units": 1.0, "thousands": 1e3, "millions": 1e6, "billions": 1e9}
CURRENCY_NAMES = {"us dollar": "USD", "mexican peso": "MXN", "argentine peso": "ARS",
                  "euro": "EUR", "brazilian real": "BRL", "pound sterling": "GBP"}
LONG_RUN_GROWTH_CAP = {"nominal": 0.04, "real": 0.02}

# thresholds (kept here so the agent and the reviewer can read them)
WACC_OVERRIDE_GAP = 0.00001     # any real gap must be explained
TV_SHARE_MAX = 0.75
IMPLIED_MULTIPLE_RANGE = (3.0, 25.0)
MARGIN_ABOVE_HISTORY = 0.05
NWC_MATERIAL_PCT_REVENUE = 0.01
BASE_REVENUE_TOL = 0.02
BASE_PPE_TOL = 0.05
DEBT_TOL = 0.10
DA_RATE_DRIFT = 0.02
GROWTH_GAP_TO_TERMINAL = 0.03
TAX_BELOW_MARGINAL = 0.05
MIN_BETA_PEERS = 3
BETA_TYPED_TOL = 0.005          # a peer beta may be rounded to 2 decimals from betas.json
AGGREGATE_PEER = re.compile(r"industry|sector|average|median|index|damodaran|\bfirms\b", re.I)


@dataclass
class Finding:
    check: str
    severity: str              # error | warning
    message: str
    path: str = ""             # dotted path in assumptions.yaml
    evidence: list[str] = field(default_factory=list)
    justified: bool = False
    justification: str = ""


@dataclass
class Report:
    passed: bool
    errors: list[Finding]
    warnings: list[Finding]
    summary: dict

    def to_json(self, path: str | Path | None = None) -> str:
        s = json.dumps(asdict(self), indent=2, default=str)
        if path:
            Path(path).write_text(s, encoding="utf-8")
        return s


# ---------------------------------------------------------------- helpers


def _walk_sources(obj, path=""):
    """Yield (path, Sourced|Series) for every sourced input in the assumptions."""
    if isinstance(obj, (Sourced, Series)) or (
            isinstance(obj, BaseModel) and {"source", "rationale"} <= set(type(obj).model_fields)):
        yield path, obj
        return
    if isinstance(obj, BaseModel):
        for name in type(obj).model_fields:
            yield from _walk_sources(getattr(obj, name), f"{path}.{name}" if path else name)
    elif isinstance(obj, list):
        for i, x in enumerate(obj):
            yield from _walk_sources(x, f"{path}[{i}]")


def _history_factor(a: Assumptions, h: dict) -> float | None:
    """Multiply a history value by this to get model units."""
    hs = (h.get("meta", {}).get("scaling") or "").lower()
    if hs not in UNITS:
        return None
    return UNITS[hs] / UNITS[a.meta.units]


def _rel_gap(x: float, y: float) -> float:
    return abs(x - y) / max(abs(y), 1e-12)


# ---------------------------------------------------------------- checks


def check_model(a: Assumptions, r: Result, out: list[Finding]):
    f, t = a.forecast, a.terminal
    last = r.years[-1]
    gordon = t.gordon if isinstance(t, TerminalBlend) else t

    # internal tie-outs
    ev = r.pv_explicit + r.terminal.pv + r.terminal.pv_nol
    if abs(ev - r.enterprise_value) > 1e-6 * max(1.0, abs(ev)):
        out.append(Finding("tie_out_ev", "error", "EV does not equal PV(explicit) + PV(TV) + PV(NOL)"))
    if abs(r.bridge["equity_value"] - r.equity_value) > 1e-6 * max(1.0, abs(r.equity_value)):
        out.append(Finding("tie_out_equity", "error", "bridge does not add up to equity value"))

    # terminal reinvestment
    if (isinstance(gordon, TerminalGordon) and gordon.reinvestment == "carry_forward"
            and gordon.growth.value > 0 and last.capex < last.da):
        out.append(Finding(
            "terminal_capex_below_da", "error",
            f"terminal capex {last.capex:,.0f} < D&A {last.da:,.0f} with g = {gordon.growth.value:.1%}: "
            "the asset base shrinks while revenue grows forever. Raise terminal capex or use "
            "terminal.reinvestment = ronic.",
            "terminal.reinvestment", [f"capex {last.capex:,.0f}", f"da {last.da:,.0f}"]))

    if any(y.ppe_close is not None and y.ppe_close < 0 for y in r.years):
        out.append(Finding("negative_ppe", "error", "net PP&E goes negative in the forecast",
                           "forecast.da"))

    # discount rate
    if r.wacc.override_used and abs(r.wacc.wacc - r.wacc.wacc_components) > WACC_OVERRIDE_GAP:
        out.append(Finding(
            "wacc_override_gap", "warning",
            f"discount rate used {r.wacc.wacc:.4%} differs from WACC built from components "
            f"{r.wacc.wacc_components:.4%}", "wacc.discount_rate_override"))

    # terminal value
    if r.tv_share_of_ev > TV_SHARE_MAX:
        out.append(Finding("tv_share_high", "warning",
                           f"terminal value is {r.tv_share_of_ev:.0%} of EV (> {TV_SHARE_MAX:.0%})",
                           "terminal"))
    if isinstance(gordon, TerminalGordon):
        cap = LONG_RUN_GROWTH_CAP[a.meta.inflation_basis]
        if gordon.growth.value > cap:
            out.append(Finding("terminal_growth_high", "warning",
                               f"terminal growth {gordon.growth.value:.2%} > long-run cap {cap:.0%} "
                               f"({a.meta.inflation_basis})", "terminal.growth"))
        if len(r.years) >= 2:
            g_last = r.years[-1].revenue / r.years[-2].revenue - 1
            if g_last - gordon.growth.value > GROWTH_GAP_TO_TERMINAL:
                out.append(Finding("growth_gap_to_terminal", "warning",
                                   f"final-year growth {g_last:.1%} drops to terminal "
                                   f"{gordon.growth.value:.1%}: extend the horizon or add a fade",
                                   "meta.horizon_years"))
    m = r.terminal.implied_exit_multiple_ebitda
    lo, hi = IMPLIED_MULTIPLE_RANGE
    if m is not None and not lo <= m <= hi:
        out.append(Finding("implied_multiple_out_of_range", "warning",
                           f"implied terminal EV/EBITDA {m:.1f}x is outside {lo:.0f}-{hi:.0f}x",
                           "terminal"))

    # D&A rate drift (needs a PP&E path)
    rates = [y.da / y.ppe_open for y in r.years if y.ppe_open]
    if len(rates) >= 2 and abs(rates[-1] - rates[0]) > DA_RATE_DRIFT:
        out.append(Finding("da_rate_drift", "warning",
                           f"D&A / opening PP&E moves from {rates[0]:.1%} to {rates[-1]:.1%}",
                           "forecast.da"))

    # tax
    marginal = a.wacc.tax_rate_marginal.value
    if f.tax_rate.values[-1] < marginal - TAX_BELOW_MARGINAL:
        out.append(Finding("terminal_tax_below_marginal", "warning",
                           f"terminal-year tax rate {f.tax_rate.values[-1]:.0%} is below the "
                           f"marginal rate {marginal:.0%}", "forecast.tax_rate"))


def check_beta(a: Assumptions, root: Path | None, out: list[Finding]):
    """estimate-wacc skill: unlevered median of named peers, relevered at the target D/E.

    With a company folder, each peer beta must come from betas.json (src.beta):
    one window and return frequency for all peers.
    """
    b = a.wacc.beta
    if not isinstance(b, BetaRelevered):
        out.append(Finding(
            "beta_not_from_peers", "warning",
            "beta is a typed levered value (e.g. an industry beta used as is). Use "
            "method: relevered_peers so the beta is relevered at debt_weight and "
            "the peer set is stated (estimate-wacc skill)", "wacc.beta"))
        return
    if len(b.peers) < MIN_BETA_PEERS:
        out.append(Finding(
            "beta_peer_set_small", "warning",
            f"beta uses {len(b.peers)} peer(s); a median needs at least {MIN_BETA_PEERS}",
            "wacc.beta.peers"))
    aggregates = [p.name for p in b.peers
                  if AGGREGATE_PEER.search(p.name) or AGGREGATE_PEER.search(p.ticker or "")]
    if aggregates:
        out.append(Finding(
            "beta_peer_is_aggregate", "warning",
            "peer list holds an industry or index aggregate, not a comparable company: "
            + ", ".join(aggregates), "wacc.beta.peers"))
    if root is not None:
        check_beta_measured(a, b, Path(root) / "betas.json", out)


def check_beta_measured(a: Assumptions, b: BetaRelevered, path: Path, out: list[Finding]):
    """Peer betas match betas.json, which measured them all the same way."""
    if not path.exists():
        out.append(Finding(
            "beta_not_measured", "warning",
            "no betas.json: peer betas come from sources that measure them differently "
            "(window, frequency). Run python -m src.beta (estimate-wacc skill)", "wacc.beta.peers"))
        return
    bj = json.loads(path.read_text(encoding="utf-8"))
    measured = bj.get("peers", {})
    as_of = str(bj.get("meta", {}).get("as_of", ""))
    if as_of > a.meta.as_of.isoformat():
        out.append(Finding("beta_after_as_of", "error",
                           f"betas.json is measured to {as_of}, after meta.as_of "
                           f"{a.meta.as_of.isoformat()}", "wacc.beta.peers"))
    elif as_of != a.meta.as_of.isoformat():
        out.append(Finding("beta_as_of_mismatch", "warning",
                           f"betas.json is measured to {as_of}, meta.as_of is "
                           f"{a.meta.as_of.isoformat()}; rerun src.beta", "wacc.beta.peers"))
    for i, p in enumerate(b.peers):
        where = f"wacc.beta.peers[{i}]"
        m = measured.get(p.ticker or "")
        if m is None:
            out.append(Finding("beta_peer_not_measured", "warning",
                               f"{p.name}: ticker {p.ticker!r} is not in betas.json", where))
            continue
        if abs(p.levered_beta - m["beta"]) > BETA_TYPED_TOL:
            out.append(Finding(
                "beta_peer_mismatch", "error",
                f"{p.name}: levered_beta {p.levered_beta} but betas.json has {m['beta']:.4f} "
                f"vs {m['benchmark']}", where, [f"betas.json peers.{p.ticker}"]))
        for flag in m.get("flags", []):
            out.append(Finding(
                f"beta_peer_{flag}", "warning",
                f"{p.name}: {flag.replace('_', ' ')} (n={m['n_obs']}/{m['n_expected']}, "
                f"R2 {m['r2']:.2f}, zero weeks {m['zero_return_share']:.0%})", where))


def check_history(a: Assumptions, r: Result, h: dict, out: list[Finding]):
    d = h.get("diagnostics", {})
    k = _history_factor(a, h)

    cur = (h.get("meta", {}).get("currency") or "").strip()
    cur = CURRENCY_NAMES.get(cur.lower(), cur.upper())
    if cur and cur != a.meta.currency:
        out.append(Finding("currency_mismatch", "error",
                           f"history is in {cur}, the model is in {a.meta.currency}: "
                           "convert explicitly and state the FX rate", "meta.currency"))

    if k is not None and d.get("revenue_last"):
        hist = d["revenue_last"] * k
        if _rel_gap(a.base.revenue.value, hist) > BASE_REVENUE_TOL:
            out.append(Finding("base_revenue_vs_history", "error",
                               f"base revenue {a.base.revenue.value:,.0f} vs history "
                               f"{hist:,.0f} ({a.meta.units})", "base.revenue",
                               ["derived:revenue_last"]))
    if k is not None and a.base.ppe_net and d.get("ppe_net_last"):
        hist = d["ppe_net_last"] * k
        if _rel_gap(a.base.ppe_net.value, hist) > BASE_PPE_TOL:
            out.append(Finding("base_ppe_vs_history", "error",
                               f"base PP&E {a.base.ppe_net.value:,.0f} vs history {hist:,.0f}",
                               "base.ppe_net", ["derived:ppe_net_last"]))

    # NWC
    material = (d.get("delta_nwc_abs_pct_revenue_avg") or 0) > NWC_MATERIAL_PCT_REVENUE
    if isinstance(a.forecast.nwc, NwcNone) and material:
        out.append(Finding("nwc_none_material", "error",
                           f"history |dNWC| averages {d['delta_nwc_abs_pct_revenue_avg']:.1%} of "
                           "revenue: NWC is material and cannot be left out", "forecast.nwc",
                           ["derived:delta_nwc_abs_pct_revenue_avg"]))
    share = d.get("delta_nwc_cash_use_share")
    fc = [y.delta_nwc for y in r.years]
    avg_fc = sum(fc) / len(fc)
    if share is not None and material:
        if share >= 2 / 3 and avg_fc < 0:
            out.append(Finding("nwc_direction_vs_history", "warning",
                               f"NWC used cash in {share:.0%} of historical years but the forecast "
                               "releases cash: check the sign convention", "forecast.nwc",
                               ["derived:delta_nwc_cash_use_share"]))
        elif share <= 1 / 3 and avg_fc > 0:
            out.append(Finding("nwc_direction_vs_history", "warning",
                               f"NWC released cash in {1 - share:.0%} of historical years but the "
                               "forecast uses cash: check the sign convention or explain the change",
                               "forecast.nwc", ["derived:delta_nwc_cash_use_share"]))

    # margins
    mx = d.get("ebit_margin_max")
    if mx is not None:
        top = max(y.ebit / y.revenue for y in r.years if y.revenue)
        if top > mx + MARGIN_ABOVE_HISTORY:
            out.append(Finding("margin_above_history", "warning",
                               f"forecast EBIT margin reaches {top:.1%}; the best historical "
                               f"(steady) year was {mx:.1%}", "forecast.ebit",
                               ["derived:ebit_margin_max"]))

    # bridge
    b = a.bridge
    if k is not None:
        if (d.get("cash_last") or 0) > 0 and b.cash.value == 0:
            out.append(Finding("bridge_cash_missing", "warning",
                               f"history shows cash {d['cash_last'] * k:,.0f} but bridge.cash is 0",
                               "bridge.cash", ["derived:cash_last"]))
        if d.get("debt_total_last"):
            hist = d["debt_total_last"] * k
            if _rel_gap(b.debt.value, hist) > DEBT_TOL:
                out.append(Finding("bridge_debt_vs_history", "warning",
                                   f"bridge debt {b.debt.value:,.0f} vs balance sheet {hist:,.0f}",
                                   "bridge.debt", ["derived:debt_total_last"]))
        if (d.get("non_operating_assets_last") or 0) > 0 and b.non_operating_assets is None:
            out.append(Finding("non_operating_assets_missing", "warning",
                               f"history shows non-operating assets "
                               f"{d['non_operating_assets_last'] * k:,.0f} (held for sale, "
                               "investment property) not in the bridge",
                               "bridge.non_operating_assets", ["derived:non_operating_assets_last"]))


def check_sources(a: Assumptions, h: dict | None, root: Path | None, out: list[Finding]):
    keys = set()
    if h:
        keys = set(h.get("diagnostics", {})) | set(h.get("derived", {})) | set(h.get("series", {}))
    for path, obj in _walk_sources(a):
        for src in obj.source.split(" + "):
            src = src.strip()
            if src.startswith("judgment:") and len(obj.rationale) < 20:
                out.append(Finding("judgment_rationale_short", "warning",
                                   f"{path}: a judgment input needs a rationale of 20+ characters",
                                   path))
            if src.startswith("derived:") and h is not None:
                key = src.split(":", 1)[1].split("!")[0]
                if key not in keys:
                    out.append(Finding("unresolved_source", "error",
                                       f"{path}: '{src}' is not in history.json", path))
            if src.startswith("filing:") and root is not None:
                fname = src.split(":", 1)[1].split(" ")[0]
                if not (root / "raw" / fname).exists():
                    out.append(Finding("unresolved_source", "error",
                                       f"{path}: file raw/{fname} not found", path))


# ---------------------------------------------------------------- entry point


def validate(a: Assumptions, history: dict | None = None, root: Path | None = None) -> Report:
    findings: list[Finding] = []
    try:
        r = value(a)
    except Exception as exc:                      # the model refuses: report, do not crash
        findings.append(Finding("model_failed", "error", str(exc)))
        r = None
    if r is not None:
        check_model(a, r, findings)
        if history:
            check_history(a, r, history, findings)
    check_sources(a, history, root, findings)
    check_beta(a, root, findings)

    overrides = {o.get("check"): o.get("justification", "") for o in a.overrides}
    for fd in findings:
        if fd.severity == "warning" and len(overrides.get(fd.check, "")) >= 20:
            fd.justified, fd.justification = True, overrides[fd.check]

    errors = [x for x in findings if x.severity == "error"]
    warnings = [x for x in findings if x.severity == "warning"]
    summary = {}
    if r is not None:
        summary = {"enterprise_value": r.enterprise_value, "equity_value": r.equity_value,
                   "value_per_share": r.value_per_share, "wacc": r.wacc.wacc,
                   "tv_share_of_ev": r.tv_share_of_ev}
    passed = not errors and all(w.justified for w in warnings)
    return Report(passed, errors, warnings, summary)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate a DCF")
    ap.add_argument("assumptions")
    ap.add_argument("--history")
    ap.add_argument("--root")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    raw = yaml.safe_load(Path(args.assumptions).read_text(encoding="utf-8"))
    a = Assumptions.model_validate(raw.get("assumptions", raw))   # accepts eval cases too
    h = json.loads(Path(args.history).read_text(encoding="utf-8")) if args.history else None
    rep = validate(a, h, Path(args.root) if args.root else None)
    text = rep.to_json(args.out)
    if not args.out:
        print(text)
    status = "PASSED" if rep.passed else "FAILED"
    print(f"{status}: {len(rep.errors)} errors, "
          f"{sum(not w.justified for w in rep.warnings)} unjustified warnings")
    return 0 if rep.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
