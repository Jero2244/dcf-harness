"""Deterministic FCFF DCF. All valuation math lives here.

    FCFF = EBIT - tax + D&A - capex - delta_nwc

Timing (valuation date inside the first forecast year):
    f      = fraction of the first year left after valuation_date (1.0 if stub="none")
    year 1 = FCF x f (if stub="prorate"); discounted at f/2 (mid-year) or f (end)
    year k = discounted at f + k - 1.5 (mid-year) or f + k - 1 (end)

Tax:
    tax_normal = rate x EBIT (0 on losses unless losses="immediate_credit")
    with losses="carryforward", losses build a NOL that offsets later EBIT.
    The terminal value always uses tax_normal; a NOL left at the end of the
    horizon is valued separately (pv_nol) and added to EV.

Terminal value:
    gordon        value at the last flow's discount point -> same factor as the last year.
                  (With mid-year flows, FCF_{N+1}/(r-g) is the value half a year before
                  the first terminal flow, which is the final year's discount point.)
    exit_multiple value at the END of year N -> discounted at f + N - 1.
"""

from __future__ import annotations

import calendar
import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import yaml

from . import methods
from .schema import Assumptions, BetaRelevered, TerminalBlend, TerminalExit, TerminalGordon


# ---------------------------------------------------------------- outputs

@dataclass
class Year:
    year: int
    revenue: float
    ebit: float
    tax_rate: float
    tax: float                   # tax paid on EBIT (after NOL use)
    tax_normal: float            # tax without NOL effects
    nol_used: float
    nol_closing: float
    nopat: float
    nopat_normal: float
    da: float
    capex: float
    delta_nwc: float
    fcff: float
    fcff_normal: float           # FCFF with tax_normal: the base for the terminal value
    fcff_counted: float          # after stub proration
    period: float
    discount_factor: float
    pv: float
    reinvestment: float          # capex - da + delta_nwc
    sales_to_capital: float | None
    ppe_open: float | None = None
    ppe_close: float | None = None


@dataclass
class TerminalOut:
    method: str
    tv_gordon: float | None = None
    tv_exit: float | None = None
    pv_gordon: float | None = None
    pv_exit: float | None = None
    pv: float = 0.0
    fcff_next: float | None = None
    implied_exit_multiple_ebitda: float | None = None   # from gordon, at end of year N
    implied_growth: float | None = None                 # from exit multiple
    pv_nol: float = 0.0                                 # NOL left after the horizon


@dataclass
class WaccOut:
    cost_of_equity: float
    cost_of_debt_after_tax: float
    debt_weight: float
    wacc_components: float           # computed from the components
    wacc: float                      # rate actually used (override if set)
    override_used: bool = False
    beta: float = 0.0                # levered beta used in the cost of equity
    beta_unlevered: float | None = None   # peer median, when beta is relevered_peers


@dataclass
class Result:
    ticker: str
    currency: str
    units: str
    valuation_date: str
    stub_fraction: float
    wacc: WaccOut
    years: list[Year]
    terminal: TerminalOut
    pv_explicit: float
    enterprise_value: float
    tv_share_of_ev: float
    equity_value: float
    shares_diluted: float
    value_per_share: float
    bridge: dict = field(default_factory=dict)

    def to_json(self, path: str | Path | None = None) -> str:
        s = json.dumps(asdict(self), indent=2)
        if path:
            Path(path).write_text(s, encoding="utf-8")
        return s


# ---------------------------------------------------------------- helpers

def year_fraction(d1: date, d2: date, basis: str) -> float:
    """Fraction of a year from d1 to d2. '30/360' matches Excel YEARFRAC basis 0."""
    if basis == "act/365":
        return (d2 - d1).days / 365.0

    def last_feb(d: date) -> bool:
        return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]

    D1, D2 = d1.day, d2.day
    if last_feb(d1) and last_feb(d2):
        D2 = 30
    if last_feb(d1):
        D1 = 30
    if D2 == 31 and D1 >= 30:
        D2 = 30
    if D1 == 31:
        D1 = 30
    days = (d2.year - d1.year) * 360 + (d2.month - d1.month) * 30 + (D2 - D1)
    return days / 360.0


def levered_beta(a: Assumptions) -> tuple[float, float | None]:
    """(levered beta, unlevered peer median or None if the beta was typed)."""
    w = a.wacc
    if isinstance(w.beta, BetaRelevered):
        bu = w.beta.unlevered
        wd = w.debt_weight.value
        return bu * (1 + (1 - w.tax_rate_marginal.value) * wd / (1 - wd)), bu
    return w.beta.value, None


def compute_wacc(a: Assumptions) -> WaccOut:
    w = a.wacc
    beta, bu = levered_beta(a)
    ke = w.risk_free.value + beta * w.erp.value + w.country_risk.value
    kd = w.cost_of_debt_pretax.value * (1 - w.tax_rate_marginal.value)
    wd = w.debt_weight.value
    comp = (1 - wd) * ke + wd * kd
    if w.discount_rate_override is not None:
        return WaccOut(ke, kd, wd, comp, w.discount_rate_override.value, True, beta, bu)
    return WaccOut(ke, kd, wd, comp, comp, False, beta, bu)


def tax_schedule(a: Assumptions, ebit: list[float]) -> list[dict]:
    """Tax by year under the chosen loss treatment."""
    f = a.forecast
    nol = f.nol.opening.value if f.nol else 0.0
    limit = f.nol.usage_limit if f.nol else 1.0
    out = []
    for e, rate in zip(ebit, f.tax_rate.values):
        normal = rate * e if (e > 0 or f.losses == "immediate_credit") else 0.0
        used = 0.0
        if f.losses == "carryforward":
            if e <= 0:
                nol += -e
                tax = 0.0
            else:
                used = min(nol, e * limit)
                nol -= used
                tax = rate * (e - used)
        else:
            tax = normal
        out.append({"tax": tax, "tax_normal": normal, "nol_used": used, "nol_closing": nol})
    return out


def _gordon(t: TerminalGordon, last: Year, r: float) -> tuple[float, float]:
    g = t.growth.value
    if r <= g:
        raise ValueError(f"WACC {r:.4f} <= terminal growth {g:.4f}")
    if t.reinvestment == "carry_forward":
        fcf_next = last.fcff_normal * (1 + g)
    else:
        ronic = t.ronic.value
        if ronic <= g:
            raise ValueError("terminal RONIC must exceed g")
        fcf_next = last.nopat_normal * (1 + g) * (1 - g / ronic)
    return fcf_next / (r - g), fcf_next


def _pv_nol_after_horizon(last: Year, r: float, g: float, limit: float) -> float:
    """PV of tax saved by the NOL left at the end of the horizon.

    EBIT grows at g after year N; each year the NOL offsets up to limit x EBIT.
    Savings are discounted on the same timing as the explicit flows.
    """
    nol, pv, ebit = last.nol_closing, 0.0, last.ebit
    k = 0
    while nol > 1e-9 and ebit > 0 and k < 100:
        k += 1
        ebit *= (1 + g)
        used = min(nol, ebit * limit)
        nol -= used
        pv += last.tax_rate * used * (1 + r) ** -(last.period + k)
    return pv


# ---------------------------------------------------------------- model

def value(a: Assumptions) -> Result:
    m, f = a.meta, a.forecast
    n = m.horizon_years
    wacc = compute_wacc(a)
    r = wacc.wacc

    # forecast lines, in dependency order
    ctx: dict = {
        "base_revenue": a.base.revenue.value,
        "base_nwc": a.base.nwc.value if a.base.nwc else None,
        "base_ppe_net": a.base.ppe_net.value if a.base.ppe_net else None,
        "base_ppe_non_depreciable": (a.base.ppe_non_depreciable.value
                                     if a.base.ppe_non_depreciable else None),
    }
    ctx["revenue"] = methods.run("revenue", f.revenue, ctx)
    ctx["capex"] = methods.run("capex", f.capex, ctx)
    ctx["da"] = methods.run("da", f.da, ctx)
    ctx["ebit"] = methods.run("ebit", f.ebit, ctx)
    ctx["delta_nwc"] = methods.run("nwc", f.nwc, ctx)
    taxes = tax_schedule(a, ctx["ebit"])

    # timing
    stub = 1.0
    if a.timing.stub == "prorate":
        stub = year_fraction(m.valuation_date, m.first_fy_end, a.timing.day_count)
    off = 0.5 if a.timing.mid_year else 0.0

    years: list[Year] = []
    prev_rev = a.base.revenue.value
    ppe = ctx["base_ppe_net"]
    for i in range(n):
        rev, ebit = ctx["revenue"][i], ctx["ebit"][i]
        tx = taxes[i]
        da, capex, dnwc = ctx["da"][i], ctx["capex"][i], ctx["delta_nwc"][i]
        nopat = ebit - tx["tax"]
        fcff = nopat + da - capex - dnwc
        fcff_normal = fcff + tx["tax"] - tx["tax_normal"]
        if i == 0:
            counted = fcff * stub if a.timing.stub == "prorate" else fcff
            period = stub / 2 if a.timing.mid_year else stub
        else:
            counted = fcff
            period = stub + i - off
        dfac = (1 + r) ** -period
        reinv = capex - da + dnwc
        ppe_open = ppe
        ppe_close = None if ppe is None else ppe + capex - da
        ppe = ppe_close
        years.append(Year(
            year=m.first_fy_end.year + i, revenue=rev, ebit=ebit, tax_rate=f.tax_rate.values[i],
            tax=tx["tax"], tax_normal=tx["tax_normal"], nol_used=tx["nol_used"],
            nol_closing=tx["nol_closing"], nopat=nopat, nopat_normal=ebit - tx["tax_normal"],
            da=da, capex=capex, delta_nwc=dnwc, fcff=fcff, fcff_normal=fcff_normal,
            fcff_counted=counted, period=period, discount_factor=dfac, pv=counted * dfac,
            reinvestment=reinv, sales_to_capital=(rev - prev_rev) / reinv if reinv else None,
            ppe_open=ppe_open, ppe_close=ppe_close,
        ))
        prev_rev = rev

    last = years[-1]
    pv_explicit = sum(y.pv for y in years)
    end_period = stub + n - 1
    end_factor = (1 + r) ** -end_period
    ebitda_n = last.ebit + last.da
    mid_to_end = (1 + r) ** off          # moves a value from the last mid-point to year end

    term = a.terminal
    tout = TerminalOut(method=term.method)
    gordon = term.gordon if isinstance(term, TerminalBlend) else term
    exit_ = term.exit if isinstance(term, TerminalBlend) else term
    g_after = 0.0

    if isinstance(gordon, TerminalGordon):
        g_after = gordon.growth.value
        tv, fcf_next = _gordon(gordon, last, r)
        tout.tv_gordon, tout.fcff_next = tv, fcf_next
        tout.pv_gordon = tv * last.discount_factor
        tout.implied_exit_multiple_ebitda = tv * mid_to_end / ebitda_n if ebitda_n else None

    if isinstance(exit_, TerminalExit):
        metric = ebitda_n if exit_.metric == "ebitda" else last.ebit
        tv = exit_.multiple.value * metric
        tout.tv_exit = tv
        tout.pv_exit = tv * end_factor
        # growth that makes a gordon TV (carry_forward) equal this exit TV at year end
        k = last.fcff_normal * mid_to_end
        tout.implied_growth = (tv * r - k) / (tv + k)

    if isinstance(term, TerminalGordon):
        tout.pv = tout.pv_gordon
    elif isinstance(term, TerminalExit):
        tout.pv = tout.pv_exit
    else:
        w = term.weight_gordon
        tout.pv = w * tout.pv_gordon + (1 - w) * tout.pv_exit

    if f.losses == "carryforward" and last.nol_closing > 0:
        tout.pv_nol = _pv_nol_after_horizon(last, r, g_after, f.nol.usage_limit)

    ev = pv_explicit + tout.pv + tout.pv_nol

    b = a.bridge
    def v(x): return x.value if x is not None else 0.0
    bridge = {
        "enterprise_value": ev,
        "plus_cash": v(b.cash),
        "plus_non_operating_assets": v(b.non_operating_assets),
        "minus_debt": v(b.debt),
        "minus_lease_liabilities": v(b.lease_liabilities),
        "minus_minorities": v(b.minorities),
        "minus_other_claims": v(b.other_claims),
    }
    equity = (ev + v(b.cash) + v(b.non_operating_assets) - v(b.debt)
              - v(b.lease_liabilities) - v(b.minorities) - v(b.other_claims))
    bridge["equity_value"] = equity

    return Result(
        ticker=m.ticker, currency=m.currency, units=m.units,
        valuation_date=m.valuation_date.isoformat(), stub_fraction=stub,
        wacc=wacc, years=years, terminal=tout, pv_explicit=pv_explicit,
        enterprise_value=ev, tv_share_of_ev=tout.pv / ev if ev else float("nan"),
        equity_value=equity, shares_diluted=b.shares_diluted.value,
        value_per_share=equity / b.shares_diluted.value, bridge=bridge,
    )


def load(path: str | Path) -> Assumptions:
    return Assumptions.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


if __name__ == "__main__":
    import sys
    res = value(load(sys.argv[1]))
    print(res.to_json(sys.argv[2] if len(sys.argv) > 2 else None))
