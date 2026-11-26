"""changes: edit numeric inputs of a dumped assumptions dict by path.

Used by scenarios and Monte Carlo. No valuation math here: a change only moves an
input that already exists; the schema checks the result again and dcf.value values it.

Paths
-----
* "wacc": the discount rate actually used. A change sets discount_rate_override.
* "<root>.<...>.value" or "<root>.<...>.values", root in ROOTS: a Sourced value or a
  Series. Methods, dates and flags cannot be changed (no new math through YAML).

Ops
---
* set    replace (a list for .values must have one value per forecast year)
* add    add a number (to every year for .values: the whole path moves together)
* scale  multiply by a factor (1.10 = +10%)
"""

from __future__ import annotations

from typing import Callable

ROOTS = ("base", "forecast", "wacc", "terminal", "bridge")
RATE = "wacc"
OPS = ("set", "add", "scale")


def resolve(d: dict, path: str) -> tuple[dict, str]:
    """Parent dict and key for a leaf path. Raises KeyError with the reason."""
    parts = path.split(".")
    if parts[0] not in ROOTS or parts[-1] not in ("value", "values") or len(parts) < 3:
        raise KeyError(f"'{path}': a path is 'wacc' or <{'|'.join(ROOTS)}>...value(s)")
    cur = d
    for p in parts[:-1]:
        if not isinstance(cur, dict) or cur.get(p) is None:
            raise KeyError(f"'{path}': '{p}' is not in the assumptions")
        cur = cur[p]
    if parts[-1] not in cur:
        raise KeyError(f"'{path}': '{parts[-1]}' is not in the assumptions")
    return cur, parts[-1]


def check(d: dict, path: str, op: str, v) -> str | None:
    """Error message if the change cannot apply to d, else None."""
    if op not in OPS:
        return f"op '{op}' is not one of {OPS}"
    if path == RATE:
        return None if isinstance(v, (int, float)) else f"'{path}' takes a number"
    try:
        parent, key = resolve(d, path)
    except KeyError as exc:
        return str(exc.args[0])
    cur = parent[key]
    if isinstance(v, list):
        if op != "set" or key != "values":
            return f"'{path}': a list is allowed only with op 'set' on a .values path"
        if len(v) != len(cur):
            return f"'{path}': {len(v)} values given, the series has {len(cur)}"
    elif not isinstance(v, (int, float)):
        return f"'{path}': value must be a number or a list of numbers"
    return None


def _op(x: float, op: str, v: float) -> float:
    return v if op == "set" else x + v if op == "add" else x * v


def apply(d: dict, path: str, op: str, v, rate: Callable[[dict], float],
          label: str = "change") -> None:
    """Apply one change to d in place. `rate(d)` returns the rate used now."""
    if path == RATE:
        new = _op(rate(d), op, v)
        d["wacc"]["discount_rate_override"] = {
            "value": new, "source": "judgment:scenario",
            "rationale": f"{label}: rate used set to {new:.6f}"}
        return
    parent, key = resolve(d, path)
    if key == "values":
        parent[key] = list(v) if isinstance(v, list) else [_op(x, op, v) for x in parent[key]]
    else:
        parent[key] = _op(parent[key], op, v)
