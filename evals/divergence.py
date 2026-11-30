"""Divergence report: where the agent's valuation differs from the reference, how
much each difference is worth, and the agent's own reasons.

Attribution: start from the reference, swap in ONE agent component, rerun the
model, measure the change in EV (or in equity, for bridge items). Components
interact, so the one-at-a-time effects do not add up exactly: the gap is shown
as "interaction". If the horizons differ, the whole forecast is one component.

The report is not a score. The analyst grades each material difference:
better | defensible | weak | wrong.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from src.model.dcf import value
from src.model.schema import Assumptions, BetaPeer, Series, Sourced
from src.validate import _walk_sources

UNITS = {"units": 1.0, "thousands": 1e3, "millions": 1e6, "billions": 1e9}
LEVEL_PATHS = [("base", "revenue"), ("base", "nwc"), ("base", "ppe_net"),
               ("base", "ppe_non_depreciable"), ("forecast", "nol", "opening")]
BRIDGE_ITEMS = ["cash", "non_operating_assets", "debt", "lease_liabilities", "minorities",
                "other_claims", "shares_diluted"]
# forecast components and the base fields that belong to each
FORECAST_PARTS = {
    "revenue": (["forecast.revenue"], ["base.revenue"]),
    "ebit": (["forecast.ebit"], []),
    "tax": (["forecast.tax_rate", "forecast.losses", "forecast.nol"], []),
    "da": (["forecast.da"], ["base.ppe_net", "base.ppe_non_depreciable"]),
    "capex": (["forecast.capex"], []),
    "nwc": (["forecast.nwc"], ["base.nwc"]),
}


@dataclass
class Component:
    id: str
    label: str
    delta_ev: float | None = None
    delta_equity: float | None = None
    delta_per_share: float | None = None
    error: str = ""
    method_change: str = ""
    fields: list[dict] = field(default_factory=list)
    material: bool = False


# ---------------------------------------------------------------- dict helpers

def _get(d: dict, dotted: str):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def _set(d: dict, dotted: str, val):
    keys = dotted.split(".")
    cur = d
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    if val is None:
        cur.pop(keys[-1], None)
    else:
        cur[keys[-1]] = copy.deepcopy(val)


def to_units(raw: dict, units: str) -> dict:
    """Rescale level inputs of an assumptions dict to `units`. Ratios are unchanged."""
    d = copy.deepcopy(raw)
    k = UNITS[d["meta"]["units"]] / UNITS[units]
    if k == 1:
        return d
    for path in LEVEL_PATHS:
        node = _get(d, ".".join(path))
        if isinstance(node, dict) and "value" in node:
            node["value"] *= k
    rev = _get(d, "forecast.revenue")
    if rev and rev.get("method") == "explicit":
        rev["revenue"]["values"] = [x * k for x in rev["revenue"]["values"]]
    for item in BRIDGE_ITEMS:
        node = _get(d, f"bridge.{item}")
        if node:
            node["value"] *= k
    d["meta"]["units"] = units
    return d


def _value(raw: dict):
    return value(Assumptions.model_validate(raw))


def _num(x):
    """Comparable number(s) of a sourced input; a beta peer shows its Hamada inputs."""
    if x is None:
        return None
    if isinstance(x, Series):
        return x.values
    if isinstance(x, BetaPeer):
        return {"levered_beta": x.levered_beta, "debt_to_equity": x.debt_to_equity,
                "tax_rate": x.tax_rate}
    return x.value


def _fields(ref: Assumptions, agent: Assumptions, prefixes: list[str]) -> list[dict]:
    """Field-level differences under the given prefixes, with the agent's reasons."""
    r = dict(_walk_sources(ref))
    a = dict(_walk_sources(agent))
    out = []
    for path in sorted(set(r) | set(a)):
        if not any(path == p or path.startswith(p + ".") for p in prefixes):
            continue
        rv, av = r.get(path), a.get(path)
        rval, aval = _num(rv), _num(av)
        if rval == aval:
            continue
        out.append({"path": path, "reference": rval, "agent": aval,
                    "agent_source": av.source if av else "",
                    "agent_rationale": av.rationale if av else "(not in agent's model)"})
    return out


def _flat(d, prefix=""):
    """Scalar settings (not sourced numbers): method names, flags, choices."""
    out = {}
    if isinstance(d, dict):
        if {"source", "rationale"} <= set(d):          # a sourced input: handled by _fields
            return out
        for k, v in d.items():
            if k in ("choice", "rationale"):
                continue
            out.update(_flat(v, f"{prefix}.{k}" if prefix else k))
    elif not isinstance(d, list):
        out[prefix] = d
    return out


def _settings(ref_raw: dict, agent_raw: dict, prefixes: list[str]) -> list[dict]:
    r, a = _flat(ref_raw), _flat(agent_raw)
    return [{"path": p, "reference": r.get(p), "agent": a.get(p), "agent_source": "setting",
             "agent_rationale": _get(agent_raw, p.rsplit(".", 1)[0] + ".rationale") or "(setting; see the agent's notes)"}
            for p in sorted(set(r) | set(a))
            if any(p == x or p.startswith(x + ".") for x in prefixes) and r.get(p) != a.get(p)]


def _method(raw: dict, comp: str) -> str:
    node = _get(raw, comp)
    if isinstance(node, dict):
        return node.get("method", "")
    return str(node) if node is not None else "-"


# ---------------------------------------------------------------- main


def compare(ref_raw: dict, agent_raw: dict, materiality: float = 0.02) -> dict:
    agent_raw = to_units(agent_raw, ref_raw["meta"]["units"])
    if agent_raw["meta"]["currency"] != ref_raw["meta"]["currency"]:
        raise ValueError("currencies differ; attribution needs one currency")
    ref_a, agent_a = Assumptions.model_validate(ref_raw), Assumptions.model_validate(agent_raw)
    # work on validated dumps: defaults are explicit, so swaps and method labels are complete
    ref_raw = ref_a.model_dump(mode="json", exclude_none=True)
    agent_raw = agent_a.model_dump(mode="json", exclude_none=True)
    r0, r1 = value(ref_a), value(agent_a)
    base_ev = r0.enterprise_value
    comps: list[Component] = []

    def swap(cid, label, paths, field_prefixes, method_paths=()):
        c = Component(cid, label)
        trial = copy.deepcopy(ref_raw)
        for p in paths:
            _set(trial, p, _get(agent_raw, p))
        try:
            rt = _value(trial)
            c.delta_ev = rt.enterprise_value - base_ev
            c.delta_equity = rt.equity_value - r0.equity_value
            c.delta_per_share = rt.value_per_share - r0.value_per_share
        except Exception as exc:                     # incompatible swap: report, do not fail
            c.error = str(exc).splitlines()[0][:200]
        mc = [f"{mp.split('.')[-1]}: {_method(ref_raw, mp)} -> {_method(agent_raw, mp)}"
              for mp in method_paths if _method(ref_raw, mp) != _method(agent_raw, mp)]
        c.method_change = "; ".join(mc)
        c.fields = _settings(ref_raw, agent_raw, field_prefixes) + _fields(ref_a, agent_a, field_prefixes)
        c.material = bool(c.method_change) or (
            c.delta_ev is not None and abs(c.delta_ev) >= materiality * abs(base_ev)) or bool(c.error)
        if c.fields or c.method_change or c.error:
            comps.append(c)

    same_horizon = ref_raw["meta"]["horizon_years"] == agent_raw["meta"]["horizon_years"]
    if same_horizon:
        for cid, (fpaths, bpaths) in FORECAST_PARTS.items():
            methods = [p for p in fpaths if p not in ("forecast.tax_rate", "forecast.nol")]
            swap(cid, cid.upper() if cid in ("da", "nwc") else cid.capitalize(),
                 fpaths + bpaths, fpaths + bpaths, methods)
    else:
        swap("forecast", f"Forecast (horizon {ref_raw['meta']['horizon_years']} -> "
             f"{agent_raw['meta']['horizon_years']} years)",
             ["forecast", "base", "meta.horizon_years"], ["forecast", "base"],
             [f"forecast.{p}" for p in ("revenue", "ebit", "da", "capex", "nwc")])
    swap("timing", "Timing and dates", ["timing", "meta.valuation_date", "meta.first_fy_end"],
         ["timing", "meta"])
    swap("wacc", "WACC", ["wacc"], ["wacc"])
    swap("terminal", "Terminal value", ["terminal"], ["terminal"], ["terminal", "terminal.reinvestment"])

    # bridge items: linear, no rerun needed
    sign = {"cash": 1, "non_operating_assets": 1}
    for item in BRIDGE_ITEMS:
        rv = (_get(ref_raw, f"bridge.{item}") or {}).get("value", 0.0)
        av = (_get(agent_raw, f"bridge.{item}") or {}).get("value", 0.0)
        if rv == av:
            continue
        c = Component(f"bridge.{item}", f"Bridge: {item}")
        c.fields = _fields(ref_a, agent_a, [f"bridge.{item}"])
        if item == "shares_diluted":
            c.delta_per_share = r0.equity_value / av - r0.value_per_share if av else None
        else:
            c.delta_equity = sign.get(item, -1) * (av - rv)
            c.delta_per_share = c.delta_equity / r0.shares_diluted
        c.material = abs(c.delta_equity or 0) >= materiality * abs(base_ev) or item == "shares_diluted"
        comps.append(c)

    ev_parts = sum(c.delta_ev for c in comps if c.delta_ev is not None and not c.id.startswith("bridge."))
    return {
        "reference": {"enterprise_value": r0.enterprise_value, "equity_value": r0.equity_value,
                      "value_per_share": r0.value_per_share, "wacc": r0.wacc.wacc},
        "agent": {"enterprise_value": r1.enterprise_value, "equity_value": r1.equity_value,
                  "value_per_share": r1.value_per_share, "wacc": r1.wacc.wacc},
        "ev_interaction": (r1.enterprise_value - base_ev) - ev_parts,
        "components": comps,
        "same_horizon": same_horizon,
    }


def _fmt(v):
    if v is None:
        return "-"
    if isinstance(v, list):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    if isinstance(v, float) and abs(v) < 100:
        return f"{v:.4g}"
    return f"{v:,.1f}" if isinstance(v, (int, float)) else str(v)


def to_markdown(res: dict, title: str) -> str:
    r, a = res["reference"], res["agent"]
    L = [f"# Divergence report: {title}", "",
         "| | Reference | Agent | Difference |", "|---|---|---|---|"]
    for k, lab in (("enterprise_value", "EV"), ("equity_value", "Equity"),
                   ("value_per_share", "Per share"), ("wacc", "WACC")):
        L.append(f"| {lab} | {_fmt(r[k])} | {_fmt(a[k])} | {_fmt(a[k] - r[k])} |")
    L += ["", "## Attribution (agent's component swapped into the reference, one at a time)", "",
          "| # | Component | Method change | dEV | dEquity | dPer share | Material |",
          "|---|---|---|---|---|---|---|"]
    for i, c in enumerate(res["components"], 1):
        L.append(f"| D{i} | {c.label} | {c.method_change or '-'} | {_fmt(c.delta_ev)} | "
                 f"{_fmt(c.delta_equity)} | {_fmt(c.delta_per_share)} | "
                 f"{'yes' if c.material else 'no'}{' (swap failed: ' + c.error + ')' if c.error else ''} |")
    L.append(f"|  | Interaction (EV not explained one at a time) |  | {_fmt(res['ev_interaction'])} |  |  |  |")
    L += ["", "## Material differences and the agent's reasons", ""]
    for i, c in enumerate(res["components"], 1):
        if not c.material:
            continue
        L += [f"### D{i}. {c.label}", "",
              f"Value effect: dEV {_fmt(c.delta_ev)}, dEquity {_fmt(c.delta_equity)}, "
              f"dPer share {_fmt(c.delta_per_share)}." + (f" Method: {c.method_change}." if c.method_change else ""), ""]
        for f in c.fields:
            L += [f"- `{f['path']}`: reference {_fmt(f['reference'])} | agent {_fmt(f['agent'])}",
                  f"  - source: `{f['agent_source']}`",
                  f"  - rationale: {f['agent_rationale'].strip()}"]
        L += ["", "**Grade** (better / defensible / weak / wrong): ______  ", "**Comment:** ", ""]
    return "\n".join(L)


def grades_template(res: dict) -> dict:
    return {"grades": [{"id": f"D{i}", "component": c.label, "grade": "", "comment": ""}
                       for i, c in enumerate(res["components"], 1) if c.material],
            "scale": "better | defensible | weak | wrong"}
