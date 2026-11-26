"""sensitivity: tornado and WACC x terminal grid for the latest passed run.

    python -m src.sensitivity companies/MRNO

Reads runs/<LATEST>/assumptions.yaml (the snapshot, not the working copy), so the
numbers belong to that run. Refuses a failed run. Writes runs/<LATEST>/sensitivity.json,
which src.report exposes as {{sensitivity.*}} placeholders.

No new valuation math: each case is a changed copy of the assumptions, checked again
by the schema, and valued by src.model.dcf.value. A case that the schema or the model
refuses (for example WACC <= g) is recorded with its error and value null.

Tornado: each driver moves down and up by a fixed step (STEPS below). Series move by
the same amount in every year. Drivers that the chosen methods do not use are skipped.
Sorted by the per-share swing, largest first.

Grid: WACC (rows) x terminal growth (columns), or x exit multiple when the terminal
has no Gordon part. The centre cell is the run itself.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Callable

import yaml
from pydantic import ValidationError

from src.model.dcf import compute_wacc, value
from src.model.schema import Assumptions

SRC = "judgment:sensitivity"

# driver -> (step, kind). kind "abs": add +/- step; "rel": multiply by (1 +/- step).
STEPS: dict[str, tuple[float, str]] = {
    "wacc": (0.01, "abs"),
    "terminal_growth": (0.005, "abs"),
    "terminal_ronic": (0.02, "abs"),
    "exit_multiple": (1.0, "abs"),
    "revenue_growth": (0.02, "abs"),
    "revenue_level": (0.05, "rel"),
    "margin": (0.02, "abs"),
    "tax_rate": (0.02, "abs"),
    "capex": (0.10, "rel"),
    "da_pct": (0.01, "abs"),
    "da_lives": (0.20, "rel"),
    "nwc_pct": (0.01, "abs"),
}
GRID_WACC = [-0.01, -0.005, 0.0, 0.005, 0.01]
GRID_GROWTH = [-0.01, -0.005, 0.0, 0.005, 0.01]
GRID_MULTIPLE = [-2.0, -1.0, 0.0, 1.0, 2.0]


# ---------------------------------------------------------------- perturbations
# Each function changes the dumped assumptions dict in place by `sign` x step.
# It returns False when the driver does not apply to this model.

def _shift(sv: dict, delta: float, kind: str) -> None:
    sv["value"] = sv["value"] * (1 + delta) if kind == "rel" else sv["value"] + delta


def _shift_series(s: dict, delta: float, kind: str) -> None:
    s["values"] = [x * (1 + delta) if kind == "rel" else x + delta for x in s["values"]]


def _gordon_part(d: dict) -> dict | None:
    t = d["terminal"]
    return t if t["method"] == "gordon" else t.get("gordon") if t["method"] == "blend" else None


def _exit_part(d: dict) -> dict | None:
    t = d["terminal"]
    return t if t["method"] == "exit_multiple" else t.get("exit") if t["method"] == "blend" else None


def p_wacc(d: dict, delta: float, kind: str, base_rate: float) -> bool:
    # the rate actually used moves by delta, whatever its components are
    w = d["wacc"]
    w["discount_rate_override"] = {"value": base_rate + delta, "source": SRC,
                                   "rationale": f"sensitivity: rate used shifted by {delta:+.4f}"}
    return True


def p_terminal_growth(d, delta, kind, _):
    g = _gordon_part(d)
    if g is None:
        return False
    _shift(g["growth"], delta, kind)
    return True


def p_terminal_ronic(d, delta, kind, _):
    g = _gordon_part(d)
    if g is None or g.get("reinvestment") != "ronic":
        return False
    _shift(g["ronic"], delta, kind)
    return True


def p_exit_multiple(d, delta, kind, _):
    e = _exit_part(d)
    if e is None:
        return False
    _shift(e["multiple"], delta, kind)
    return True


def p_revenue_growth(d, delta, kind, _):
    r = d["forecast"]["revenue"]
    if r["method"] != "growth":
        return False
    _shift_series(r["growth"], delta, kind)
    return True


def p_revenue_level(d, delta, kind, _):
    r = d["forecast"]["revenue"]
    if r["method"] != "explicit":
        return False
    _shift_series(r["revenue"], delta, kind)
    return True


def p_margin(d, delta, kind, _):
    _shift_series(d["forecast"]["ebit"]["margin"], delta, kind)
    return True


def p_tax_rate(d, delta, kind, _):
    _shift_series(d["forecast"]["tax_rate"], delta, kind)
    return True


def p_capex(d, delta, kind, _):
    _shift_series(d["forecast"]["capex"]["pct"], delta, kind)
    return True


def p_da_pct(d, delta, kind, _):
    da = d["forecast"]["da"]
    if "pct" not in da:
        return False
    _shift_series(da["pct"], delta, kind)
    return True


def p_da_lives(d, delta, kind, _):
    da = d["forecast"]["da"]
    if da["method"] != "ppe_rollforward":
        return False
    _shift(da["existing_life"], delta, kind)
    _shift(da["new_life"], delta, kind)
    return True


def p_nwc_pct(d, delta, kind, _):
    nwc = d["forecast"]["nwc"]
    if "pct" not in nwc:
        return False
    _shift_series(nwc["pct"], delta, kind)
    return True


PERTURB: dict[str, Callable[[dict, float, str, float], bool]] = {
    "wacc": p_wacc, "terminal_growth": p_terminal_growth, "terminal_ronic": p_terminal_ronic,
    "exit_multiple": p_exit_multiple, "revenue_growth": p_revenue_growth,
    "revenue_level": p_revenue_level, "margin": p_margin, "tax_rate": p_tax_rate,
    "capex": p_capex, "da_pct": p_da_pct, "da_lives": p_da_lives, "nwc_pct": p_nwc_pct,
}


def _label(name: str, a: Assumptions) -> str:
    step, kind = STEPS[name]
    size = f"{step:.0%}" if kind == "rel" else (f"{step:.1f}x" if name == "exit_multiple"
                                                 else f"{step * 100:.1f}pp")
    what = {
        "wacc": "WACC", "terminal_growth": "terminal growth", "terminal_ronic": "terminal RONIC",
        "exit_multiple": "exit multiple", "revenue_growth": "revenue growth (all years)",
        "revenue_level": "revenue (all years)",
        "margin": ("EBITDA margin" if a.forecast.ebit.method == "ebitda_margin" else "EBIT margin")
                  + " (all years)",
        "tax_rate": "tax rate (all years)", "capex": "capex (all years)",
        "da_pct": f"D&A {a.forecast.da.method} (all years)", "da_lives": "D&A useful lives",
        "nwc_pct": f"NWC {a.forecast.nwc.method} (all years)",
    }[name]
    return f"{what} +/-{size}" + (" relative" if kind == "rel" else "")


# ---------------------------------------------------------------- evaluation

def _evaluate(d: dict) -> dict:
    try:
        res = value(Assumptions.model_validate(d))
    except (ValidationError, ValueError, ZeroDivisionError) as exc:
        msg = str(exc).splitlines()
        return {"enterprise_value": None, "value_per_share": None,
                "error": " ".join(m.strip() for m in msg[:3])[:300]}
    return {"enterprise_value": res.enterprise_value, "value_per_share": res.value_per_share}


def tornado(a: Assumptions) -> list[dict]:
    base = a.model_dump()
    rate = compute_wacc(a).wacc
    base_ps = value(a).value_per_share
    rows = []
    for name, (step, kind) in STEPS.items():
        out = {"driver": name, "label": _label(name, a), "step": step, "kind": kind}
        applies = True
        for side, sign in (("down", -1), ("up", 1)):
            d = copy.deepcopy(base)
            if not PERTURB[name](d, sign * step, kind, rate):
                applies = False
                break
            out[side] = _evaluate(d)
        if not applies:
            continue
        lo, hi = out["down"]["value_per_share"], out["up"]["value_per_share"]
        out["swing_per_share"] = abs(hi - lo) if lo is not None and hi is not None else None
        out["down_change_per_share"] = lo - base_ps if lo is not None else None
        out["up_change_per_share"] = hi - base_ps if hi is not None else None
        rows.append(out)
    rows.sort(key=lambda r: -1.0 if r["swing_per_share"] is None else r["swing_per_share"],
              reverse=True)
    return rows


def grid(a: Assumptions) -> dict:
    base = a.model_dump()
    rate = compute_wacc(a).wacc
    if _gordon_part(base) is not None:
        col_name, cols, perturb = "terminal_growth", GRID_GROWTH, p_terminal_growth
        col_values = [_gordon_part(base)["growth"]["value"] + c for c in cols]
    else:
        col_name, cols, perturb = "exit_multiple", GRID_MULTIPLE, p_exit_multiple
        col_values = [_exit_part(base)["multiple"]["value"] + c for c in cols]
    ev, ps, err = [], [], []
    for dr in GRID_WACC:
        ev_row, ps_row, err_row = [], [], []
        for dc in cols:
            d = copy.deepcopy(base)
            if dr != 0.0:
                p_wacc(d, dr, "abs", rate)
            perturb(d, dc, "abs", rate)
            r = _evaluate(d)
            ev_row.append(r["enterprise_value"])
            ps_row.append(r["value_per_share"])
            err_row.append(r.get("error"))
        ev.append(ev_row)
        ps.append(ps_row)
        err.append(err_row)
    return {"rows": "wacc", "row_values": [rate + x for x in GRID_WACC],
            "cols": col_name, "col_values": col_values,
            "enterprise_value": ev, "value_per_share": ps, "errors": err}


def analyse(a: Assumptions) -> dict:
    res = value(a)
    return {"base": {"enterprise_value": res.enterprise_value,
                     "value_per_share": res.value_per_share, "wacc": res.wacc.wacc},
            "tornado": tornado(a), "grid": grid(a)}


# ---------------------------------------------------------------- command

def _fmt(v: float | None) -> str:
    return "n/a" if v is None else f"{v:,.2f}"


def main(company_dir: str) -> int:
    root = Path(company_dir)
    latest_file = root / "runs" / "LATEST"
    if not latest_file.exists():
        print(f"REFUSED: no run yet. Run `python -m src.run {company_dir}` first")
        return 1
    run_id = latest_file.read_text(encoding="utf-8").strip()
    run = root / "runs" / run_id
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    if not manifest["passed"]:
        print(f"REFUSED: run {run_id} did not pass validation")
        return 1
    a = Assumptions.model_validate(
        yaml.safe_load((run / "assumptions.yaml").read_text(encoding="utf-8")))
    out = analyse(a)

    outputs = json.loads((run / "outputs.json").read_text(encoding="utf-8"))
    if abs(out["base"]["value_per_share"] - outputs["value_per_share"]) > 1e-9:
        print("REFUSED: the run snapshot does not reproduce outputs.json (code changed since "
              f"run {run_id}?). Run `python -m src.run {company_dir}` again")
        return 1

    out["run_id"] = run_id
    (run / "sensitivity.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"sensitivity for run {run_id}: base per share {_fmt(out['base']['value_per_share'])}")
    print(f"  {'driver':<44} {'down':>10} {'up':>10} {'swing':>10}")
    for r in out["tornado"]:
        print(f"  {r['label']:<44} {_fmt(r['down']['value_per_share']):>10} "
              f"{_fmt(r['up']['value_per_share']):>10} {_fmt(r['swing_per_share']):>10}")
    g = out["grid"]
    head = "".join(f"{c:>10.4f}" if g["cols"] != "exit_multiple" else f"{c:>9.1f}x"
                   for c in g["col_values"])
    print(f"  per share: WACC (rows) x {g['cols']} (cols)\n  {'':>8}{head}")
    for rv, row in zip(g["row_values"], g["value_per_share"]):
        print(f"  {rv:>8.4f}" + "".join(f"{_fmt(v):>10}" for v in row))
    print(f"  file: {run / 'sensitivity.json'}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m src.sensitivity companies/<TICKER>")
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
