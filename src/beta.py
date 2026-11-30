"""compute_betas: peer betas measured one way, from a price export.

Every peer beta in a valuation is measured with the same convention, so the
peer median does not mix 5-year monthly betas with 2-year weekly ones:

    window     2 years ending at as_of (WINDOW_WEEKS weekly returns)
    frequency  weekly, last price of each week (weeks end on Friday)
    returns    simple returns, OLS of peer on benchmark

The benchmark is chosen per peer (a local index for a locally listed peer, a
regional or global index where that fits better) and is recorded with the beta.

Input: a CSV or XLSX price table. A header row whose first cell is "Date",
then one column per series (peers and benchmarks), one row per date. Rows
above the header (export titles) are skipped. Use total return or adjusted
prices when the export has them.

    python -m src.beta companies/MRNO/raw/prices.xlsx --as-of 2026-06-21 \
        --pair HOTELES.MX=.MXX --pair POSADASA.MX=.MXX --pair H=.SPX \
        --out companies/MRNO/betas.json

Look-ahead rule: prices dated after as_of are dropped.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

WINDOW_YEARS = 2
WINDOW_WEEKS = 104
FREQUENCY = "weekly"

# quality flags (validate.py turns each into a warning on the peer)
MIN_OBS_SHARE = 0.8          # short_history: fewer than 80% of the window's weekly returns
MAX_ZERO_SHARE = 0.2         # thin_trading: more than 20% of weekly returns exactly zero
MIN_R2 = 0.10                # low_r2: the benchmark explains under 10% of the variance


def _to_date(x) -> date | None:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    if isinstance(x, str) and x.strip():
        s = x.strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y"):
            try:
                return datetime.strptime(s[:11].strip(), fmt).date()
            except ValueError:
                pass
    return None


def _to_float(x) -> float | None:
    if x is None or x == "":
        return None
    try:
        v = float(str(x).replace(",", "")) if not isinstance(x, (int, float)) else float(x)
    except ValueError:
        return None
    return v if math.isfinite(v) and v > 0 else None


def read_prices(path: str | Path) -> dict[str, dict[date, float]]:
    """{series: {date: price}} from a wide CSV/XLSX table with a "Date" header row."""
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    else:
        with path.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
    for i, row in enumerate(rows):
        if row and isinstance(row[0], str) and row[0].strip().lower() == "date":
            header = [str(c).strip() if c is not None else "" for c in row]
            body = rows[i + 1:]
            break
    else:
        raise ValueError(f"{path}: no header row starting with 'Date'")
    out: dict[str, dict[date, float]] = {h: {} for h in header[1:] if h}
    for row in body:
        d = _to_date(row[0] if row else None)
        if d is None:
            continue
        for j, h in enumerate(header[1:], start=1):
            if h and j < len(row):
                v = _to_float(row[j])
                if v is not None:
                    out[h][d] = v
    return out


def week_end(d: date) -> date:
    """The Friday that closes d's week (Saturday and Sunday go to the next Friday)."""
    return d + timedelta(days=(4 - d.weekday()) % 7)


def weekly_closes(prices: dict[date, float], as_of: date) -> dict[date, float]:
    """Last price on or before as_of in each week, keyed by the week's Friday."""
    out: dict[date, tuple[date, float]] = {}
    for d, p in prices.items():
        if d > as_of:
            continue
        k = week_end(d)
        if k not in out or d > out[k][0]:
            out[k] = (d, p)
    return {k: v[1] for k, v in out.items()}


def window_weeks(as_of: date) -> list[date]:
    """The WINDOW_WEEKS + 1 week-ends whose consecutive pairs give the window's returns."""
    last = week_end(as_of)
    return [last - timedelta(weeks=WINDOW_WEEKS - i) for i in range(WINDOW_WEEKS + 1)]


def regress(y: list[float], x: list[float]) -> dict:
    """OLS of y on x: beta, its standard error, alpha, R²."""
    n = len(y)
    if n < 3:
        raise ValueError(f"{n} paired returns: too few for a regression")
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("benchmark returns have no variance")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    beta = sxy / sxx
    alpha = my - beta * mx
    sse = sum((b - alpha - beta * a) ** 2 for a, b in zip(x, y))
    syy = sum((b - my) ** 2 for b in y)
    return {"beta": beta, "se": math.sqrt(sse / (n - 2) / sxx), "alpha_weekly": alpha,
            "r2": 1 - sse / syy if syy > 0 else 0.0}


def peer_beta(peer: dict[date, float], bench: dict[date, float], as_of: date) -> dict:
    weeks = window_weeks(as_of)
    pw, bw = weekly_closes(peer, as_of), weekly_closes(bench, as_of)
    y, x = [], []
    for w0, w1 in zip(weeks, weeks[1:]):
        if all(w in pw and w in bw for w in (w0, w1)):
            y.append(pw[w1] / pw[w0] - 1)
            x.append(bw[w1] / bw[w0] - 1)
    r = regress(y, x)
    zero = sum(1 for v in y if v == 0) / len(y)
    flags = []
    if len(y) < MIN_OBS_SHARE * WINDOW_WEEKS:
        flags.append("short_history")
    if zero > MAX_ZERO_SHARE:
        flags.append("thin_trading")
    if r["r2"] < MIN_R2:
        flags.append("low_r2")
    return {**{k: round(v, 6) for k, v in r.items()}, "n_obs": len(y),
            "n_expected": WINDOW_WEEKS, "zero_return_share": round(zero, 4), "flags": flags}


def compute(prices: dict[str, dict[date, float]], pairs: list[tuple[str, str]], as_of: date,
            source_file: str = "") -> dict:
    weeks = window_weeks(as_of)
    peers = {}
    for peer, bench in pairs:
        for s in (peer, bench):
            if s not in prices:
                raise ValueError(f"series '{s}' is not in the price file "
                                 f"(columns: {', '.join(sorted(prices))})")
        peers[peer] = {"benchmark": bench, **peer_beta(prices[peer], prices[bench], as_of)}
    return {"meta": {"as_of": as_of.isoformat(), "frequency": FREQUENCY,
                     "window_years": WINDOW_YEARS, "window_start": weeks[0].isoformat(),
                     "window_end": weeks[-1].isoformat(), "returns": "simple",
                     "source_file": source_file},
            "peers": peers}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("prices")
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--pair", action="append", required=True, metavar="PEER=BENCHMARK",
                    help="a peer column and its benchmark column; repeat per peer")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    pairs = []
    for p in args.pair:
        peer, sep, bench = p.partition("=")
        if not sep or not peer or not bench:
            ap.error(f"--pair '{p}' must be PEER=BENCHMARK")
        pairs.append((peer.strip(), bench.strip()))
    out = compute(read_prices(args.prices), pairs, date.fromisoformat(args.as_of),
                  Path(args.prices).name)
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    for t, b in out["peers"].items():
        print(f"{t:<16} vs {b['benchmark']:<10} beta {b['beta']:.3f} (se {b['se']:.3f}) "
              f"R2 {b['r2']:.2f} n={b['n_obs']} {' '.join(b['flags'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
