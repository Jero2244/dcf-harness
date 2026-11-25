"""Method registry: every way to forecast a component, as a tested function.

Each function receives the component's assumptions and a context dict with
the series computed so far, and returns a list with one value per year.
Order of evaluation: revenue -> capex -> da -> ebit -> nwc.

To add a method:
1. Add a pydantic class with a new `method` literal in schema.py.
2. Add a function here with @register(component, method).
3. Add a test in tests/test_methods.py.
"""

from __future__ import annotations

from typing import Callable

REGISTRY: dict[tuple[str, str], Callable] = {}


def register(component: str, method: str):
    def deco(fn):
        REGISTRY[(component, method)] = fn
        return fn
    return deco


def run(component: str, spec, ctx: dict) -> list[float]:
    key = (component, spec.method)
    if key not in REGISTRY:
        raise KeyError(f"no method registered for {component}.{spec.method}")
    return REGISTRY[key](spec, ctx)


def methods_for(component: str) -> list[str]:
    return sorted(m for c, m in REGISTRY if c == component)


# ---------------------------------------------------------------- revenue

@register("revenue", "growth")
def revenue_growth(spec, ctx):
    out, prev = [], ctx["base_revenue"]
    for g in spec.growth.values:
        prev = prev * (1 + g)
        out.append(prev)
    return out


@register("revenue", "explicit")
def revenue_explicit(spec, ctx):
    return list(spec.revenue.values)


# ---------------------------------------------------------------- ebit

@register("ebit", "margin")
def ebit_margin(spec, ctx):
    return [m * r for m, r in zip(spec.margin.values, ctx["revenue"])]


@register("ebit", "ebitda_margin")
def ebit_ebitda_margin(spec, ctx):
    return [m * r - d for m, r, d in zip(spec.margin.values, ctx["revenue"], ctx["da"])]


# ---------------------------------------------------------------- capex

@register("capex", "pct_revenue")
def capex_pct_revenue(spec, ctx):
    return [p * r for p, r in zip(spec.pct.values, ctx["revenue"])]


# ---------------------------------------------------------------- D&A

@register("da", "pct_revenue")
def da_pct_revenue(spec, ctx):
    return [p * r for p, r in zip(spec.pct.values, ctx["revenue"])]


@register("da", "pct_capex")
def da_pct_capex(spec, ctx):
    return [p * c for p, c in zip(spec.pct.values, ctx["capex"])]


@register("da", "ppe_rollforward")
def da_ppe_rollforward(spec, ctx):
    base = ctx["base_ppe_net"] - (ctx["base_ppe_non_depreciable"] or 0.0)
    existing_annual = base / spec.existing_life.value
    first = {"half": 0.5, "full": 1.0, "none": 0.0}[spec.first_year]
    remaining_existing = base
    vintages: list[list[float]] = []      # [annual charge, remaining book value]
    out = []
    for capex in ctx["capex"]:
        da = min(existing_annual, remaining_existing)
        remaining_existing -= da
        for v in vintages:                 # older vintages: full-year charge
            charge = min(v[0], v[1])
            v[1] -= charge
            da += charge
        annual = capex / spec.new_life.value
        charge = min(annual * first, capex)
        vintages.append([annual, capex - charge])
        da += charge
        out.append(da)
    return out


# ---------------------------------------------------------------- NWC (delta; > 0 = cash outflow)

@register("nwc", "level_pct_revenue")
def nwc_level_pct_revenue(spec, ctx):
    prev = ctx["base_nwc"]
    out = []
    for p, r in zip(spec.pct.values, ctx["revenue"]):
        level = p * r
        out.append(level - prev)
        prev = level
    return out


@register("nwc", "change_pct_revenue")
def nwc_change_pct_revenue(spec, ctx):
    return [p * r for p, r in zip(spec.pct.values, ctx["revenue"])]


@register("nwc", "change_pct_revenue_change")
def nwc_change_pct_revenue_change(spec, ctx):
    prev = ctx["base_revenue"]
    out = []
    for p, r in zip(spec.pct.values, ctx["revenue"]):
        out.append(p * (r - prev))
        prev = r
    return out


@register("nwc", "none")
def nwc_none(spec, ctx):
    return [0.0] * len(ctx["revenue"])
