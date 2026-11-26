"""montecarlo: distribution of value for the latest passed run.

    python -m src.montecarlo companies/MRNO

assumptions.yaml:

    uncertainty:
      draws: 5000
      seed: 20261125
      use_scenarios: true          # each draw first picks a scenario by its probability
      variables:
        - name: margin_shift
          path: forecast.ebit.margin.values      # the whole path moves together
          op: add
          dist: {type: triangular, low: -0.04, mode: 0.0, high: 0.03}
          source: "judgment:user"
          rationale: "Margin ramp risk: peers reached 28-34% (research:fact-020)"
        - name: rate
          path: wacc                              # the rate used
          op: add
          dist: {type: normal, mean: 0.0, sd: 0.007, low: -0.02, high: 0.02}
          source: "judgment:user"
          rationale: "Uncertainty in country risk and beta for a single-asset issuer"
      correlations:
        - {a: margin_shift, b: rate, rho: -0.3, source: "judgment:user",
           rationale: "Weak operations and wider spreads tend to come together"}
      market_price: {value: 1.10, source: "data:...", rationale: "..."}   # optional

How a draw works
----------------
1. Draw a scenario (if use_scenarios) and the variables. Variables are joined by a
   Gaussian copula: rho is the correlation of their normal scores.
2. Apply the scenario changes, then each variable (add: shift; scale: factor), to a
   copy of the run snapshot. A "wacc" variable shifts the rate the scenario uses.
3. Check the copy with the schema and value it with dcf.value.

The full validator does not run per draw (too slow, and an upside draw may sit above
history by design). A draw that the schema or the model refuses (WACC <= g, a ratio
out of bounds) is rejected and counted. More than MAX_REJECTED of draws rejected
refuses the command: fix the distributions, do not hide the tail.

No valuation math here: statistics of the per-draw values only. Fixed seed, so a run
is reproducible. Writes runs/<LATEST>/montecarlo.json ({{montecarlo.*}} in the report).
"""

from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import NormalDist

import numpy as np
from pydantic import ValidationError

from src.model import changes
from src.model.dcf import value
from src.model.schema import Assumptions, Distribution, Uncertainty
from src.run import RunRefused, latest_passed
from src.scenarios import rate_used, scenario_dict

MAX_REJECTED = 0.05
PERCENTILES = (5, 10, 25, 50, 75, 90, 95)
HIST_BINS = 20
_N = NormalDist()
_cdf = np.vectorize(_N.cdf, otypes=[float])
_inv = np.vectorize(_N.inv_cdf, otypes=[float])


# ---------------------------------------------------------------- sampling

def inverse_cdf(dist: Distribution, u: np.ndarray) -> np.ndarray:
    """Quantiles of `dist` at probabilities u (0 < u < 1)."""
    if dist.type == "uniform":
        return dist.low + u * (dist.high - dist.low)
    if dist.type == "triangular":
        lo, m, hi = dist.low, dist.mode, dist.high
        fc = (m - lo) / (hi - lo)
        left = lo + np.sqrt(u * (hi - lo) * (m - lo))
        right = hi - np.sqrt((1 - u) * (hi - lo) * (hi - m))
        return np.where(u < fc, left, right)
    a = _N.cdf((dist.low - dist.mean) / dist.sd) if dist.low is not None else 0.0
    b = _N.cdf((dist.high - dist.mean) / dist.sd) if dist.high is not None else 1.0
    q = np.clip(a + u * (b - a), 1e-12, 1 - 1e-12)
    return dist.mean + dist.sd * _inv(q)


def correlation_matrix(u: Uncertainty) -> np.ndarray:
    idx = {v.name: i for i, v in enumerate(u.variables)}
    m = np.eye(len(u.variables))
    for c in u.correlations:
        m[idx[c.a], idx[c.b]] = m[idx[c.b], idx[c.a]] = c.rho
    return m


def sample(u: Uncertainty, rng: np.random.Generator) -> np.ndarray:
    """draws x variables matrix of drawn values."""
    k = len(u.variables)
    z = rng.standard_normal((u.draws, k))
    if u.correlations:
        z = z @ np.linalg.cholesky(correlation_matrix(u)).T
    p = np.clip(_cdf(z), 1e-12, 1 - 1e-12)
    return np.column_stack([inverse_cdf(v.dist, p[:, j]) for j, v in enumerate(u.variables)])


# ---------------------------------------------------------------- simulation

def _stats(x: np.ndarray) -> dict:
    out = {"mean": float(x.mean()), "sd": float(x.std(ddof=1)),
           "se_mean": float(x.std(ddof=1) / np.sqrt(len(x))),
           "min": float(x.min()), "max": float(x.max())}
    for p in PERCENTILES:
        out[f"p{p}"] = float(np.percentile(x, p))
    return out


def _rank(x: np.ndarray) -> np.ndarray:
    r = np.empty(len(x))
    r[np.argsort(x, kind="mergesort")] = np.arange(len(x))
    return r


def _spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return float(np.corrcoef(_rank(x), _rank(y))[0, 1])


def simulate(a: Assumptions) -> dict:
    u = a.uncertainty
    if u is None:
        raise ValueError("assumptions.yaml has no uncertainty section")
    rng = np.random.default_rng(u.seed)
    draws = sample(u, rng)

    if u.use_scenarios:
        names = [s.name for s in a.scenarios]
        probs = np.array([s.probability for s in a.scenarios])
        pick = rng.choice(len(names), size=u.draws, p=probs / probs.sum())
        bases = [scenario_dict(a, n) for n in names]
    else:
        names, pick, bases = ["as_is"], np.zeros(u.draws, dtype=int), [a.core()]
    needs_rate = any(v.path == changes.RATE for v in u.variables)
    rates = [rate_used(b) if needs_rate else None for b in bases]

    ev = np.full(u.draws, np.nan)
    eq = np.full(u.draws, np.nan)
    ps = np.full(u.draws, np.nan)
    reasons: Counter = Counter()
    for i in range(u.draws):
        s = int(pick[i])
        d = copy.deepcopy(bases[s])
        for j, v in enumerate(u.variables):
            changes.apply(d, v.path, v.op, float(draws[i, j]), lambda _, r=rates[s]: r,
                          label=f"draw {i}")
        try:
            r = value(Assumptions.model_validate(d))
        except (ValidationError, ValueError, ZeroDivisionError) as exc:
            msg = str(exc).splitlines()
            reasons[(msg[2] if isinstance(exc, ValidationError) and len(msg) > 2
                     else msg[0]).strip()[:160]] += 1
            continue
        ev[i], eq[i], ps[i] = r.enterprise_value, r.equity_value, r.value_per_share

    ok = ~np.isnan(ps)
    n_ok = int(ok.sum())
    base = value(a)
    out = {
        "draws": u.draws, "seed": u.seed, "accepted": n_ok, "rejected": u.draws - n_ok,
        "rejected_share": (u.draws - n_ok) / u.draws, "max_rejected_share": MAX_REJECTED,
        "rejected_reasons": [{"reason": k, "count": c} for k, c in reasons.most_common(10)],
        "base": {"enterprise_value": base.enterprise_value, "equity_value": base.equity_value,
                 "value_per_share": base.value_per_share},
        "variables": [{"name": v.name, "path": v.path, "op": v.op, "dist": v.dist.model_dump(),
                       "drawn_mean": float(draws[:, j].mean())}
                      for j, v in enumerate(u.variables)],
    }
    if n_ok < 2:
        return out
    x = ps[ok]
    out["enterprise_value"] = _stats(ev[ok])
    out["equity_value"] = _stats(eq[ok])
    out["value_per_share"] = _stats(x)
    out["mean_minus_base_per_share"] = out["value_per_share"]["mean"] - base.value_per_share
    out["prob_per_share_positive"] = float((x > 0).mean())
    out["prob_above_base"] = float((x > base.value_per_share).mean())
    if u.market_price is not None:
        out["market_price"] = u.market_price.value
        out["prob_above_market_price"] = float((x > u.market_price.value).mean())
    counts, edges = np.histogram(x, bins=HIST_BINS)
    out["histogram_per_share"] = {"edges": edges.tolist(), "counts": counts.tolist()}
    drivers = [{"name": v.name, "spearman_per_share": _spearman(draws[ok, j], x)}
               for j, v in enumerate(u.variables)]
    drivers.sort(key=lambda r: -abs(r["spearman_per_share"] or 0.0))
    out["drivers"] = drivers
    if u.use_scenarios:
        out["by_scenario"] = [
            {"name": n, "draws": int(((pick == s) & ok).sum()),
             "mean_per_share": float(ps[(pick == s) & ok].mean())
             if ((pick == s) & ok).any() else None}
            for s, n in enumerate(names)]
    return out


# ---------------------------------------------------------------- command

def main(company_dir: str) -> int:
    try:
        run_id, folder, a, _ = latest_passed(company_dir)
    except RunRefused as exc:
        print(f"REFUSED: {exc}")
        return 1
    if a.uncertainty is None:
        print("REFUSED: assumptions.yaml has no uncertainty section")
        return 1
    out = simulate(a)
    if out["rejected_share"] > MAX_REJECTED:
        print(f"REFUSED: {out['rejected']} of {out['draws']} draws "
              f"({out['rejected_share']:.1%}) were rejected; the limit is {MAX_REJECTED:.0%}. "
              "Narrow or truncate the distributions. Reasons:")
        for r in out["rejected_reasons"]:
            print(f"  {r['count']:>6}  {r['reason']}")
        return 1
    out["run_id"] = run_id
    (folder / "montecarlo.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    s = out["value_per_share"]
    print(f"monte carlo for run {run_id}: {out['accepted']} of {out['draws']} draws "
          f"(seed {out['seed']}, {out['rejected']} rejected)")
    print(f"  base per share {out['base']['value_per_share']:,.2f} | mean {s['mean']:,.2f} "
          f"(se {s['se_mean']:,.3f}) | sd {s['sd']:,.2f}")
    print("  " + " | ".join(f"P{p} {s[f'p{p}']:,.2f}" for p in PERCENTILES))
    print(f"  P(per share > 0) {out['prob_per_share_positive']:.1%} | "
          f"P(> base) {out['prob_above_base']:.1%}"
          + (f" | P(> market {out['market_price']:,.2f}) {out['prob_above_market_price']:.1%}"
             if "market_price" in out else ""))
    print("  drivers (Spearman with per share): " + ", ".join(
        f"{d['name']} {d['spearman_per_share']:+.2f}" if d["spearman_per_share"] is not None
        else f"{d['name']} n/a" for d in out["drivers"]))
    print(f"  file: {folder / 'montecarlo.json'}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m src.montecarlo companies/<TICKER>")
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
