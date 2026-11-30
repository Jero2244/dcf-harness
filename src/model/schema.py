"""Assumptions schema: the only input to the DCF model.

Design rules
------------
* Every input carries `source` and `rationale`.
* Each forecast component (revenue, ebit, da, capex, nwc) is a discriminated
  union on `method`. A method is a tested function in `src/model/methods.py`.
  The agent picks a method; it cannot write new math in YAML.
* Every per-year series has exactly `meta.horizon_years` values.
* Sign convention: `delta_nwc > 0` means NWC went UP, which is a cash OUTFLOW.
  (The cash flow statement uses the opposite sign. Convert before input.)
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Optional, Union

from pydantic import Field, field_validator, model_validator

from src.schemas.common import SOURCE_PATTERN, Framework, Strict

# ---------------------------------------------------------------- building blocks


def _check_source(v: str) -> str:
    if not SOURCE_PATTERN.match(v):
        raise ValueError(
            f"source '{v}' has no known prefix "
            "(filing:, data:, accounting:, research:, derived:, judgment:)"
        )
    return v


class Sourced(Strict):
    value: float
    source: str
    rationale: str = Field(min_length=3)

    @field_validator("source")
    @classmethod
    def _src(cls, v: str) -> str:
        return _check_source(v)


class Series(Strict):
    """One value per forecast year."""

    values: list[float] = Field(min_length=1)
    source: str
    rationale: str = Field(min_length=3)

    @field_validator("source")
    @classmethod
    def _src(cls, v: str) -> str:
        return _check_source(v)


class MethodChoice(Strict):
    """Why this method and not another. Filled by the agent; impact by compare_methods."""

    diagnostics: list[str] = Field(default_factory=list)  # e.g. "derived:nwc_pct_rev_cv"
    rejected: list[dict] = Field(default_factory=list)    # [{method, reason}]
    value_impact_vs_simplest: Optional[float] = None


def _ratio_bounds(name: str, s: Series, lo: float, hi: float) -> None:
    """Unit guard: catches 18 entered instead of 0.18."""
    for i, x in enumerate(s.values):
        if not lo <= x <= hi:
            raise ValueError(f"{name}[{i}]={x} is outside [{lo}, {hi}]; use decimals (0.18, not 18)")


# ---------------------------------------------------------------- meta and timing


class Meta(Strict):
    ticker: str
    as_of: date                      # data cutoff; data tools refuse anything later
    valuation_date: date
    first_fy_end: date               # end of the first forecast fiscal year
    horizon_years: int = Field(ge=1, le=20)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    units: Literal["units", "thousands", "millions", "billions"]
    inflation_basis: Literal["nominal", "real"]
    reporting_framework: Optional[Framework] = None

    @model_validator(mode="after")
    def _dates(self) -> "Meta":
        if self.valuation_date > self.as_of:
            raise ValueError("valuation_date is after as_of: the model would use data it cannot have")
        days = (self.first_fy_end - self.valuation_date).days
        if not 0 < days <= 366:
            raise ValueError("first_fy_end must fall within one year after valuation_date")
        return self


class Timing(Strict):
    mid_year: bool = True
    # prorate: first-year FCF x fraction of the year left after valuation_date
    stub: Literal["prorate", "none"] = "prorate"
    day_count: Literal["30/360", "act/365"] = "act/365"


class Base(Strict):
    """Last actual values, needed by level-based methods."""

    revenue: Sourced
    nwc: Optional[Sourced] = None    # NWC level at last FYE (for nwc.level_pct_revenue)
    ppe_net: Optional[Sourced] = None              # net PP&E at last FYE (da.ppe_rollforward)
    ppe_non_depreciable: Optional[Sourced] = None  # land, CIP not yet in use: part of ppe_net


# ---------------------------------------------------------------- forecast components

class RevenueGrowth(Strict):
    method: Literal["growth"]
    growth: Series
    choice: Optional[MethodChoice] = None


class RevenueExplicit(Strict):
    method: Literal["explicit"]
    revenue: Series
    choice: Optional[MethodChoice] = None


Revenue = Annotated[Union[RevenueGrowth, RevenueExplicit], Field(discriminator="method")]


class EbitMargin(Strict):
    method: Literal["margin"]
    margin: Series
    choice: Optional[MethodChoice] = None


class EbitEbitdaMargin(Strict):
    """EBIT = EBITDA margin x revenue - D&A. D&A comes from the da method, so a
    change in D&A changes EBIT (and tax). Use when D&A is modelled from PP&E."""

    method: Literal["ebitda_margin"]
    margin: Series                   # EBITDA margin
    choice: Optional[MethodChoice] = None


Ebit = Annotated[Union[EbitMargin, EbitEbitdaMargin], Field(discriminator="method")]


class DaPctRevenue(Strict):
    method: Literal["pct_revenue"]
    pct: Series
    choice: Optional[MethodChoice] = None


class DaPctCapex(Strict):
    method: Literal["pct_capex"]
    pct: Series                      # D&A / capex; should approach 1/(1+g)-ish in steady state
    choice: Optional[MethodChoice] = None


class DaPpeRollforward(Strict):
    """Straight-line D&A by vintage.

    Existing assets: (base.ppe_net - base.ppe_non_depreciable) / existing_life per year.
    New capex: capex_v / new_life per year, from year v (first_year rule) until used up.
    Use for asset-heavy companies (hotels, telecom, utilities, airlines).
    """

    method: Literal["ppe_rollforward"]
    existing_life: Sourced           # remaining useful life of existing assets, years
    new_life: Sourced                # useful life of new capex, years
    first_year: Literal["half", "full", "none"] = "half"
    choice: Optional[MethodChoice] = None

    @model_validator(mode="after")
    def _lives(self) -> "DaPpeRollforward":
        for name in ("existing_life", "new_life"):
            if not 1 <= getattr(self, name).value <= 100:
                raise ValueError(f"da.{name} must be between 1 and 100 years")
        return self


Da = Annotated[Union[DaPctRevenue, DaPctCapex, DaPpeRollforward], Field(discriminator="method")]


class CapexPctRevenue(Strict):
    method: Literal["pct_revenue"]
    pct: Series
    choice: Optional[MethodChoice] = None


Capex = Annotated[Union[CapexPctRevenue], Field(discriminator="method")]


class NwcLevelPctRevenue(Strict):
    """NWC level = pct x revenue; delta = level_t - level_{t-1}. Needs base.nwc."""

    method: Literal["level_pct_revenue"]
    pct: Series
    choice: Optional[MethodChoice] = None


class NwcChangePctRevenue(Strict):
    """delta_nwc = pct x revenue_t. Common in banker models; drifts if growth changes."""

    method: Literal["change_pct_revenue"]
    pct: Series
    choice: Optional[MethodChoice] = None


class NwcChangePctRevenueChange(Strict):
    """delta_nwc = pct x (revenue_t - revenue_{t-1}). Ties NWC to growth."""

    method: Literal["change_pct_revenue_change"]
    pct: Series
    choice: Optional[MethodChoice] = None


class NwcNone(Strict):
    """No NWC. validate.py permits this only if history shows NWC is immaterial."""

    method: Literal["none"]
    rationale: str = Field(min_length=20)
    choice: Optional[MethodChoice] = None


Nwc = Annotated[
    Union[NwcLevelPctRevenue, NwcChangePctRevenue, NwcChangePctRevenueChange, NwcNone],
    Field(discriminator="method"),
]


class Nol(Strict):
    """Tax loss carryforward on operating income."""

    opening: Sourced                 # NOL balance at last FYE (from the tax note)
    usage_limit: float = Field(1.0, gt=0, le=1)  # share of taxable income a NOL can offset (US: 0.8)


class Forecast(Strict):
    revenue: Revenue
    ebit: Ebit
    tax_rate: Series                 # operating (cash) tax rate on EBIT
    da: Da
    capex: Capex
    nwc: Nwc
    # How negative EBIT is taxed:
    #   no_shield        tax = 0 on losses, nothing carried forward (conservative)
    #   immediate_credit tax = rate x EBIT even if negative (losses offset other group profit)
    #   carryforward     losses build a NOL that offsets later profits (needs `nol`)
    losses: Literal["no_shield", "immediate_credit", "carryforward"] = "no_shield"
    nol: Optional[Nol] = None


# ---------------------------------------------------------------- WACC, terminal, bridge


class BetaPeer(Strict):
    """One comparable company. The model unlevers its beta (Hamada)."""

    name: str = Field(min_length=2)
    ticker: Optional[str] = None
    levered_beta: float
    debt_to_equity: float            # market D/E, same debt definition as debt_weight (gross)
    tax_rate: float                  # marginal rate of the peer's country
    source: str
    rationale: str = Field(min_length=3)   # why it is comparable to the company

    @field_validator("source")
    @classmethod
    def _src(cls, v: str) -> str:
        return _check_source(v)

    @model_validator(mode="after")
    def _bounds(self) -> "BetaPeer":
        if not -0.5 <= self.levered_beta <= 5:
            raise ValueError(f"peer {self.name}: levered_beta {self.levered_beta} is out of range")
        if not 0 <= self.debt_to_equity <= 20:
            raise ValueError(f"peer {self.name}: debt_to_equity must be in [0, 20] (a ratio)")
        if not 0 <= self.tax_rate <= 0.6:
            raise ValueError(f"peer {self.name}: tax_rate {self.tax_rate} looks like a percent")
        return self

    @property
    def unlevered_beta(self) -> float:
        return self.levered_beta / (1 + (1 - self.tax_rate) * self.debt_to_equity)


class BetaRelevered(Strict):
    """Unlevered peer median, relevered at wacc.debt_weight with wacc.tax_rate_marginal.

    The levered beta is computed, never typed, so it moves with the target structure.
    `rationale` explains the peer set: why these companies and not others.
    """

    method: Literal["relevered_peers"]
    peers: list[BetaPeer] = Field(min_length=1)
    rationale: str = Field(min_length=3)

    @property
    def unlevered(self) -> float:
        bus = sorted(p.unlevered_beta for p in self.peers)
        n = len(bus)
        return bus[n // 2] if n % 2 else (bus[n // 2 - 1] + bus[n // 2]) / 2


Beta = Union[Sourced, BetaRelevered]   # Sourced: a typed levered beta (validator warns)


class Wacc(Strict):
    risk_free: Sourced
    erp: Sourced
    beta: Beta                       # relevered_peers: computed at the target weights
    country_risk: Sourced
    cost_of_debt_pretax: Sourced
    tax_rate_marginal: Sourced       # for the debt tax shield
    debt_weight: Sourced             # D / (D + E), target
    # A rate used instead of the computed WACC. validate.py warns when it differs
    # from the component WACC. Exists to reproduce reference models; avoid it.
    discount_rate_override: Optional[Sourced] = None

    @model_validator(mode="after")
    def _bounds(self) -> "Wacc":
        if not 0 <= self.debt_weight.value < 1:
            raise ValueError("debt_weight must be in [0, 1)")
        for name in ("risk_free", "erp", "country_risk", "cost_of_debt_pretax", "tax_rate_marginal"):
            v = getattr(self, name).value
            if not -0.05 <= v <= 0.6:
                raise ValueError(f"wacc.{name}={v} looks like a percent, not a decimal")
        return self


class TerminalGordon(Strict):
    method: Literal["gordon"]
    growth: Sourced
    # carry_forward: FCF_{N+1} = FCF_N x (1+g)
    # ronic:         FCF_{N+1} = NOPAT_N x (1+g) x (1 - g / RONIC)
    reinvestment: Literal["carry_forward", "ronic"] = "ronic"
    ronic: Optional[Sourced] = None

    @model_validator(mode="after")
    def _ronic(self) -> "TerminalGordon":
        if self.reinvestment == "ronic" and self.ronic is None:
            raise ValueError("reinvestment=ronic needs terminal.ronic (use WACC if no moat)")
        if not -0.02 <= self.growth.value <= 0.08:
            raise ValueError(f"terminal growth {self.growth.value} is outside [-0.02, 0.08]")
        return self


class TerminalExit(Strict):
    method: Literal["exit_multiple"]
    metric: Literal["ebitda", "ebit"]
    multiple: Sourced


class TerminalBlend(Strict):
    method: Literal["blend"]
    gordon: TerminalGordon
    exit: TerminalExit
    weight_gordon: float = Field(ge=0, le=1)


Terminal = Annotated[Union[TerminalGordon, TerminalExit, TerminalBlend], Field(discriminator="method")]


class Bridge(Strict):
    cash: Sourced
    debt: Sourced
    lease_liabilities: Optional[Sourced] = None
    minorities: Optional[Sourced] = None
    non_operating_assets: Optional[Sourced] = None   # associates, investments
    other_claims: Optional[Sourced] = None           # pensions, provisions (positive = claim)
    shares_diluted: Sourced


# ---------------------------------------------------------------- scenarios and uncertainty
# Optional. dcf.value ignores them; src.scenarios and src.montecarlo read them.
# A change moves an input that exists (see src/model/changes.py for paths and ops).

NAME = r"^[a-z][a-z0-9_]*$"


class _SourcedItem(Strict):
    source: str
    rationale: str = Field(min_length=20)

    @field_validator("source")
    @classmethod
    def _src(cls, v: str) -> str:
        return _check_source(v)


class Change(Strict):
    path: str                         # "wacc" or e.g. "forecast.ebit.margin.values"
    op: Literal["set", "add", "scale"]
    value: Union[float, list[float]]


class Scenario(_SourcedItem):
    """A discrete outcome (a delay, a refinancing, a lost licence) with its probability."""

    name: str = Field(pattern=NAME)
    probability: float = Field(gt=0, le=1)
    changes: list[Change] = Field(default_factory=list)   # empty = the assumptions as they are


class Distribution(Strict):
    """normal: mean, sd (optional low/high truncate it). triangular: low, mode, high.
    uniform: low, high."""

    type: Literal["normal", "triangular", "uniform"]
    mean: Optional[float] = None
    sd: Optional[float] = None
    low: Optional[float] = None
    mode: Optional[float] = None
    high: Optional[float] = None

    @model_validator(mode="after")
    def _params(self) -> "Distribution":
        need = {"normal": {"mean", "sd"}, "triangular": {"low", "mode", "high"},
                "uniform": {"low", "high"}}[self.type]
        allowed = need | ({"low", "high"} if self.type == "normal" else set())
        given = {k for k in ("mean", "sd", "low", "mode", "high") if getattr(self, k) is not None}
        if not need <= given:
            raise ValueError(f"{self.type} needs {sorted(need)}")
        if given - allowed:
            raise ValueError(f"{self.type} does not take {sorted(given - allowed)}")
        if self.type == "normal":
            if self.sd <= 0:
                raise ValueError("normal sd must be > 0")
            lo = self.low if self.low is not None else float("-inf")
            hi = self.high if self.high is not None else float("inf")
            if not lo < self.mean < hi:
                raise ValueError("normal mean must lie inside (low, high)")
        elif self.type == "triangular":
            if not (self.low <= self.mode <= self.high and self.low < self.high):
                raise ValueError("triangular needs low <= mode <= high and low < high")
        elif not self.low < self.high:
            raise ValueError("uniform needs low < high")
        return self


class UncertainVar(_SourcedItem):
    """One input drawn from a distribution. op add: the draw is a shift (centre it on 0
    for no bias); op scale: the draw is a factor (centre it on 1)."""

    name: str = Field(pattern=NAME)
    path: str
    op: Literal["add", "scale"]
    dist: Distribution


class Correlation(_SourcedItem):
    """Correlation of the normal scores of two variables (Gaussian copula)."""

    a: str
    b: str
    rho: float = Field(gt=-1, lt=1)


class Uncertainty(Strict):
    draws: int = Field(5000, ge=1000, le=100000)
    seed: int
    use_scenarios: bool = False       # each draw first picks a scenario by its probability
    variables: list[UncertainVar] = Field(min_length=1)
    correlations: list[Correlation] = Field(default_factory=list)
    market_price: Optional[Sourced] = None    # per share, for P(value > price)

    @model_validator(mode="after")
    def _names(self) -> "Uncertainty":
        names = [v.name for v in self.variables]
        if len(set(names)) != len(names):
            raise ValueError("uncertainty variable names must be unique")
        paths = [v.path for v in self.variables]
        if len(set(paths)) != len(paths):
            raise ValueError("two uncertainty variables change the same path")
        if "wacc" in paths and any(p.startswith("wacc.") for p in paths):
            raise ValueError("do not draw both 'wacc' (rate used) and a WACC component")
        pairs = set()
        for c in self.correlations:
            if c.a not in names or c.b not in names or c.a == c.b:
                raise ValueError(f"correlation {c.a}-{c.b}: names must be two different variables")
            key = frozenset((c.a, c.b))
            if key in pairs:
                raise ValueError(f"correlation {c.a}-{c.b} is given twice")
            pairs.add(key)
        if self.correlations:
            import numpy as np
            idx = {n: i for i, n in enumerate(names)}
            m = np.eye(len(names))
            for c in self.correlations:
                m[idx[c.a], idx[c.b]] = m[idx[c.b], idx[c.a]] = c.rho
            if np.linalg.eigvalsh(m).min() <= 1e-10:
                raise ValueError("the correlation matrix is not positive definite")
        return self


# ---------------------------------------------------------------- root


class Assumptions(Strict):
    meta: Meta
    timing: Timing = Timing()
    base: Base
    forecast: Forecast
    wacc: Wacc
    terminal: Terminal
    bridge: Bridge
    overrides: list[dict] = Field(default_factory=list)   # validator warning justifications
    scenarios: list[Scenario] = Field(default_factory=list)
    uncertainty: Optional[Uncertainty] = None

    def core(self) -> dict:
        """The inputs as a dict, without scenarios and uncertainty (for changed copies)."""
        return self.model_dump(exclude={"scenarios", "uncertainty"})

    @model_validator(mode="after")
    def _series(self) -> "Assumptions":
        n = self.meta.horizon_years
        f = self.forecast
        named: dict[str, Series] = {"forecast.tax_rate": f.tax_rate}
        for comp in ("revenue", "ebit", "da", "capex", "nwc"):
            obj = getattr(f, comp)
            for field_name, val in obj:
                if isinstance(val, Series):
                    named[f"forecast.{comp}.{field_name}"] = val
        for name, s in named.items():
            if len(s.values) != n:
                raise ValueError(f"{name} has {len(s.values)} values; horizon_years is {n}")

        if isinstance(f.revenue, RevenueGrowth):
            _ratio_bounds("forecast.revenue.growth", f.revenue.growth, -0.9, 2.0)
        _ratio_bounds(f"forecast.ebit.margin ({f.ebit.method})", f.ebit.margin, -2.0, 0.95)
        _ratio_bounds("forecast.tax_rate", f.tax_rate, 0.0, 0.6)
        _ratio_bounds("forecast.capex.pct", f.capex.pct, 0.0, 1.5)
        if isinstance(f.da, DaPctRevenue):
            _ratio_bounds("forecast.da.pct", f.da.pct, 0.0, 1.0)
        if isinstance(f.nwc, (NwcLevelPctRevenue, NwcChangePctRevenue)):
            _ratio_bounds("forecast.nwc.pct", f.nwc.pct, -1.0, 1.0)

        if isinstance(f.nwc, NwcLevelPctRevenue) and self.base.nwc is None:
            raise ValueError("nwc.level_pct_revenue needs base.nwc (last actual NWC level)")
        if isinstance(f.da, DaPpeRollforward) and self.base.ppe_net is None:
            raise ValueError("da.ppe_rollforward needs base.ppe_net")
        if self.base.ppe_non_depreciable and self.base.ppe_net is None:
            raise ValueError("base.ppe_non_depreciable needs base.ppe_net")
        if (self.base.ppe_non_depreciable and self.base.ppe_net
                and self.base.ppe_non_depreciable.value > self.base.ppe_net.value):
            raise ValueError("base.ppe_non_depreciable exceeds base.ppe_net")
        if f.losses == "carryforward" and f.nol is None:
            raise ValueError("forecast.losses=carryforward needs forecast.nol (opening balance)")
        if f.nol is not None and f.losses != "carryforward":
            raise ValueError("forecast.nol is set but forecast.losses is not carryforward")
        return self

    @model_validator(mode="after")
    def _scenarios_and_uncertainty(self) -> "Assumptions":
        from src.model.changes import check
        if not self.scenarios and self.uncertainty is None:
            return self
        d = self.core()
        if self.scenarios:
            names = [x.name for x in self.scenarios]
            if len(set(names)) != len(names):
                raise ValueError("scenario names must be unique")
            total = sum(x.probability for x in self.scenarios)
            if abs(total - 1.0) > 1e-6:
                raise ValueError(f"scenario probabilities sum to {total:.6f}, not 1")
            for x in self.scenarios:
                for c in x.changes:
                    msg = check(d, c.path, c.op, c.value)
                    if msg:
                        raise ValueError(f"scenario {x.name}: {msg}")
        u = self.uncertainty
        if u is not None:
            if u.use_scenarios and not self.scenarios:
                raise ValueError("uncertainty.use_scenarios needs scenarios")
            for v in u.variables:
                msg = check(d, v.path, v.op, 0.0)
                if msg:
                    raise ValueError(f"uncertainty variable {v.name}: {msg}")
        return self
