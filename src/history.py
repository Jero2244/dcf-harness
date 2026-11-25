"""compute_history: historical series, ratios, diagnostics and anomaly flags.

Input: a Refinitiv "Company Fundamentals" export (Income Statement, Balance
Sheet, optional Cash Flow sheets). Output: history.json, which the agents
cite as `derived:<key>` and which validate.py uses for its checks.

    python -m src.history <export.xlsx> --ticker MRNO --as-of 2026-06-21 \
        --out companies/MRNO/history.json

Look-ahead rule: a fiscal year is dropped if its "Source Date" (the date the
filing was published) is after as_of.

Sign convention: delta_nwc > 0 means NWC went up (cash outflow), as in the model.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from datetime import date, datetime
from pathlib import Path

import openpyxl

# canonical name -> Refinitiv labels, first match wins
FIELDS: dict[str, list[str]] = {
    # income statement
    "revenue": ["Revenue from Business Activities - Total", "Revenue from Goods & Services",
                "Total Revenue"],
    "ebit": ["Earnings before Interest & Taxes (EBIT)",
             "Operating Profit before Non-Recurring Income/Expense"],
    "ebit_normalized": ["Earnings before Interest & Taxes (EBIT) - Normalized"],
    "ebitda": ["Earnings before Interest, Taxes, Depreciation & Amortization (EBITDA)"],
    "da": ["Depreciation, Depletion & Amortization - Total", "Depreciation - Total"],
    "interest_expense": ["Interest Expense - Net of Capitalized Interest", "Interest Expense"],
    "fx_gain": ["Foreign Exchange Gain/(Loss) - Non-Business"],
    "asset_sale_gain": ["Sale of Tangible & Intangible Fixed Assets - Gain/(Loss)"],
    "pretax_income": ["Income before Taxes"],
    "income_tax": ["Income Taxes"],
    "net_income": ["Net Income after Tax"],
    # balance sheet
    "cash": ["Cash & Short-Term Investments", "Cash & Cash Equivalents"],
    "receivables_trade": ["Trade Accounts & Trade Notes Receivable - Net"],
    "receivables_tax": ["Income Tax - Receivables - Short-Term"],
    "receivables_other": ["Receivables - Other - Total"],
    "inventories": ["Inventories - Total"],
    "prepaid": ["Prepaid Expenses - Short-Term"],
    "assets_held_for_sale": ["Assets Held for Sale/Discontinued Operations - Short-Term"],
    "investment_property": ["Investment Property - Net"],
    "ppe_net": ["Property, Plant & Equipment - Net - Total"],
    "ppe_gross": ["Property, Plant & Equipment - Gross - Total"],
    "land_net": ["Land/Improvements - Net"],
    "cip_net": ["Construction in Progress - Net"],
    "accumulated_depreciation": [
        "Property, Plant & Equipment - Accumulated Depreciation & Impairment - Total"],
    "total_assets": ["Total Assets"],
    "payables": ["Trade Accounts & Trade Notes Payable - Short-Term"],
    "accrued": ["Accrued Expenses - Short-Term"],
    "customer_advances": ["Customer Advances - Short-Term"],
    "other_current_liabilities": ["Other Current Liabilities"],
    "tax_payable": ["Income Taxes - Payable - Short-Term"],
    "debt_total": ["Debt - Total", "Debt including Finance and Operating Lease Liabilities"],
    "lease_liabilities": ["Finance and Operating Lease Liabilities - Total"],
    "deferred_tax_liability": ["Deferred Tax - Liability - Long-Term"],
    "equity": ["Total Shareholders' Equity - including Minority Interest & Hybrid Debt"],
    "total_liabilities_equity": ["Total Liabilities & Equity"],
    "shares_outstanding": ["Common Shares - Outstanding - Total"],
    # cash flow (if the export has it)
    "capex": ["Capital Expenditures - Total", "Capital Expenditures"],
    "cfo": ["Net Cash Flow from Operating Activities", "Net Operating Cash Flow"],
}

NWC_ASSETS = ["receivables_trade", "receivables_tax", "receivables_other", "inventories", "prepaid"]
NWC_LIABILITIES = ["payables", "accrued", "customer_advances", "other_current_liabilities",
                   "tax_payable"]
UNIT_WORDS = {"units": 1, "thousands": 1e3, "millions": 1e6, "billions": 1e9}


# ---------------------------------------------------------------- reading


def _to_date(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def read_sheet(ws) -> dict:
    """Return {'years': [...], 'source_dates': {...}, 'scaling': str, 'currency': str, 'rows': {label: {year: value}}}."""
    years: list[int] = []
    source_dates: dict[int, date] = {}
    scaling, currency = None, None
    rows: dict[str, dict[int, float]] = {}
    for row in ws.iter_rows(values_only=True):
        if not row or row[0] is None:
            continue
        label = str(row[0]).strip()
        vals = list(row[1:])
        if label == "Statement Data":
            years = [int(str(v)[:4]) for v in vals if v is not None]
            continue
        if label == "Scaling":
            scaling = str(vals[0]).strip().lower()
            continue
        if label == "Source Date" and years:
            for y, v in zip(years, vals):
                d = _to_date(v)
                if d:
                    source_dates[y] = d
            continue
        m = re.search(r"\(Currency: ([^)]+)\)", label)
        if m:
            currency = m.group(1).strip()
        if not years or label in rows:
            continue
        nums = {y: float(v) for y, v in zip(years, vals) if isinstance(v, (int, float))}
        if nums:
            rows[label] = nums
    return {"years": years, "source_dates": source_dates, "scaling": scaling,
            "currency": currency, "rows": rows}


def read_export(path: str | Path) -> dict:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    merged = {"years": [], "source_dates": {}, "scaling": None, "currency": None, "rows": {}}
    for name in wb.sheetnames:
        if not any(k in name.lower() for k in ("income", "balance", "cash flow")):
            continue
        s = read_sheet(wb[name])
        if not s["years"]:
            continue
        merged["years"] = sorted(set(merged["years"]) | set(s["years"]))
        merged["source_dates"].update(s["source_dates"])
        merged["scaling"] = merged["scaling"] or s["scaling"]
        merged["currency"] = merged["currency"] or s["currency"]
        for k, v in s["rows"].items():
            merged["rows"].setdefault(k, v)
    return merged


# ---------------------------------------------------------------- computing


def _ratio(a, b):
    return a / b if (a is not None and b not in (None, 0)) else None


def _cv(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2 or statistics.mean(xs) == 0:
        return None
    return abs(statistics.pstdev(xs) / statistics.mean(xs))


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def compute(export: dict, ticker: str, as_of: date, source: str = "") -> dict:
    dropped = [y for y in export["years"]
               if y in export["source_dates"] and export["source_dates"][y] > as_of]
    # a year with no source date is kept only if its fiscal year ended before as_of
    years = [y for y in export["years"] if y not in dropped
             and (y in export["source_dates"] or date(y, 12, 31) <= as_of)]

    series: dict[str, dict[int, float]] = {}
    labels: dict[str, str] = {}
    for key, candidates in FIELDS.items():
        for lab in candidates:
            if lab in export["rows"]:
                series[key] = {y: v for y, v in export["rows"][lab].items() if y in years}
                labels[key] = lab
                break

    def get(key, y):
        return series.get(key, {}).get(y)

    # operating NWC: non-cash, non-debt, excludes assets held for sale
    nwc = {}
    for y in years:
        a = sum(get(k, y) or 0.0 for k in NWC_ASSETS)
        l_ = sum(get(k, y) or 0.0 for k in NWC_LIABILITIES)
        if any(get(k, y) is not None for k in NWC_ASSETS + NWC_LIABILITIES):
            nwc[y] = a - l_
    series["nwc_operating"] = nwc

    derived: dict[str, dict[int, float | None]] = {k: {} for k in (
        "revenue_growth", "ebit_margin", "ebitda_margin", "da_pct_revenue", "da_over_opening_ppe",
        "nwc_pct_revenue", "delta_nwc", "delta_nwc_pct_revenue", "capex_proxy",
        "capex_pct_revenue", "capex_to_da", "effective_tax_rate", "ppe_age",
        "invested_capital", "roic_pretax")}
    prev = None
    for y in years:
        rev = get("revenue", y)
        d = derived
        d["ebit_margin"][y] = _ratio(get("ebit", y), rev)
        d["ebitda_margin"][y] = _ratio(get("ebitda", y), rev)
        d["da_pct_revenue"][y] = _ratio(get("da", y), rev)
        d["nwc_pct_revenue"][y] = _ratio(nwc.get(y), rev)
        pt = get("pretax_income", y)
        d["effective_tax_rate"][y] = _ratio(get("income_tax", y), pt) if pt and pt > 0 else None
        d["ppe_age"][y] = _ratio(get("accumulated_depreciation", y), get("ppe_gross", y))
        ic = None
        if get("ppe_net", y) is not None and y in nwc:
            ic = get("ppe_net", y) + nwc[y]
        d["invested_capital"][y] = ic
        if prev is not None:
            d["revenue_growth"][y] = _ratio(rev, get("revenue", prev))
            if d["revenue_growth"][y] is not None:
                d["revenue_growth"][y] -= 1
            d["da_over_opening_ppe"][y] = _ratio(get("da", y), get("ppe_net", prev))
            if y in nwc and prev in nwc:
                d["delta_nwc"][y] = nwc[y] - nwc[prev]
                d["delta_nwc_pct_revenue"][y] = _ratio(d["delta_nwc"][y], rev)
            capex = get("capex", y)
            if capex is not None:
                capex = abs(capex)
            elif get("ppe_net", y) is not None and get("ppe_net", prev) is not None:
                # proxy from the PP&E roll; wrong when assets are reclassified or impaired
                capex = get("ppe_net", y) - get("ppe_net", prev) + (get("da", y) or 0.0)
            d["capex_proxy"][y] = capex
            d["capex_pct_revenue"][y] = _ratio(capex, rev)
            d["capex_to_da"][y] = _ratio(capex, get("da", y))
            d["roic_pretax"][y] = _ratio(get("ebit", y), derived["invested_capital"].get(prev))
        prev = y

    # ramp-up: revenue below 20% of the peak year. Ratios to revenue are not meaningful there.
    revs = [get("revenue", y) for y in years if get("revenue", y) is not None]
    peak = max(revs) if revs else 0.0
    ramp = [y for y in years if (get("revenue", y) or 0.0) < 0.2 * peak]
    steady = [y for y in years if y not in ramp]
    last3 = steady[-3:]
    dn = [derived["delta_nwc"].get(y) for y in steady if derived["delta_nwc"].get(y) is not None]
    dn_known = [x for x in dn if x is not None]
    inv = [get("inventories", y) for y in years]
    diag = {
        "years": years,
        "ramp_up_years": ramp,
        "steady_years": steady,
        "revenue_last": get("revenue", years[-1]) if years else None,
        "ebit_margin_3y_avg": _avg([derived["ebit_margin"][y] for y in last3]),
        "ebit_margin_min": min((derived["ebit_margin"][y] for y in steady
                                if derived["ebit_margin"][y] is not None), default=None),
        "ebit_margin_max": max((derived["ebit_margin"][y] for y in steady
                                if derived["ebit_margin"][y] is not None), default=None),
        "da_pct_revenue_3y_avg": _avg([derived["da_pct_revenue"][y] for y in last3]),
        "nwc_pct_revenue_last": derived["nwc_pct_revenue"].get(years[-1]) if years else None,
        "nwc_pct_rev_cv": _cv([derived["nwc_pct_revenue"][y] for y in steady]),
        "nwc_sign": (None if not nwc else ("negative" if nwc[years[-1]] < 0 else "positive")),
        "delta_nwc_cash_use_share": (sum(1 for x in dn_known if x > 0) / len(dn_known)
                                     if dn_known else None),
        "delta_nwc_abs_pct_revenue_avg": _avg([abs(derived["delta_nwc_pct_revenue"][y])
                                               for y in steady
                                               if derived["delta_nwc_pct_revenue"].get(y) is not None]),
        "inventory_share_of_nwc_assets": _ratio(
            _avg(inv), _avg([sum(get(k, y) or 0 for k in NWC_ASSETS) for y in years])),
        "capex_to_da_3y_avg": _avg([derived["capex_to_da"].get(y) for y in last3]),
        "ppe_age_last": derived["ppe_age"].get(years[-1]) if years else None,
        "ppe_net_last": get("ppe_net", years[-1]) if years else None,
        "land_and_cip_last": ((get("land_net", years[-1]) or 0) + (get("cip_net", years[-1]) or 0)
                              if years else None),
        "cash_last": get("cash", years[-1]) if years else None,
        "debt_total_last": get("debt_total", years[-1]) if years else None,
        "non_operating_assets_last": ((get("assets_held_for_sale", years[-1]) or 0)
                                      + (get("investment_property", years[-1]) or 0)
                                      if years else None),
        "capex_is_proxy": "capex" not in series,
    }

    return {
        "meta": {"ticker": ticker, "as_of": as_of.isoformat(), "source": source,
                 "currency": export["currency"], "scaling": export["scaling"],
                 "years": years, "dropped_after_as_of": dropped,
                 "source_dates": {y: d.isoformat() for y, d in export["source_dates"].items()
                                  if y in years}},
        "labels": labels,
        "series": series,
        "derived": derived,
        "diagnostics": diag,
        "anomaly_flags": anomaly_flags(series, derived, years, ramp),
    }


# ---------------------------------------------------------------- anomaly flags


def anomaly_flags(series: dict, derived: dict, years: list[int],
                  ramp: list[int] | None = None) -> list[dict]:
    """Flag items the accounting-explainer must explain.

    Thresholds are relative to `scale` = max(|revenue|, 2% of total assets), so a
    company in ramp-up (tiny revenue, large assets) does not flag every line.
    Year-on-year changes are not flagged when the prior year is a ramp-up year.
    """
    ramp = ramp or []
    flags: list[dict] = []

    def add(line, year, amount, rule, detail):
        flags.append({"id": f"flag-{len(flags) + 1:03d}", "line": line, "year": year,
                      "amount": amount, "rule": rule, "detail": detail})

    def get(key, y):
        return series.get(key, {}).get(y)

    for i, y in enumerate(years):
        rev = get("revenue", y) or 0.0
        scale = max(abs(rev), 0.02 * abs(get("total_assets", y) or 0.0), 1e-9)

        # 1. reported vs normalized EBIT
        e, en = get("ebit", y), get("ebit_normalized", y)
        if e is not None and en is not None and abs(en - e) > 0.25 * scale:
            add("ebit_normalized", y, en - e, "normalized_vs_reported_gap",
                f"normalized EBIT {en:.2f} vs reported {e:.2f}; check what the data vendor added back")

        # 2. large non-operating items
        for key in ("fx_gain", "asset_sale_gain"):
            v = get(key, y)
            if v is not None and abs(v) > 0.10 * scale:
                add(key, y, v, "large_non_operating_item",
                    f"{key} {v:.2f} vs revenue {rev:.2f} (threshold: 10% of revenue or 0.2% of assets)")

        # 3. tax anomalies
        pt, tax = get("pretax_income", y), get("income_tax", y)
        if pt is not None and tax is not None:
            if pt <= 0 and tax > 0.05 * scale:
                add("income_tax", y, tax, "tax_expense_with_pretax_loss",
                    "tax expense although pre-tax income is negative (deferred tax, valuation allowance?)")
            elif pt > 0.05 * scale and not 0 <= tax / pt <= 0.5:
                add("income_tax", y, tax, "effective_tax_rate_out_of_range",
                    f"effective tax rate {tax / pt:.0%}")

        # 4. new non-operating assets
        ahs = get("assets_held_for_sale", y)
        ahs_prev = get("assets_held_for_sale", years[i - 1]) if i else None
        if ahs and ahs > 0 and not ahs_prev:
            add("assets_held_for_sale", y, ahs, "assets_held_for_sale_appear",
                "non-operating asset: value in the bridge, exclude from PP&E and capex history")

        # 5. balance sheet tie-out
        ta, tle = get("total_assets", y), get("total_liabilities_equity", y)
        if ta is not None and tle is not None and abs(ta - tle) > 0.005 * max(abs(ta), 1):
            add("total_assets", y, ta - tle, "balance_sheet_does_not_balance",
                f"assets {ta:.2f} vs liabilities + equity {tle:.2f}")

        if i == 0:
            continue
        p = years[i - 1]

        # 6. PP&E falls more than D&A explains (impairment, disposal, reclassification)
        pn, pp, da = get("ppe_net", y), get("ppe_net", p), get("da", y)
        if pn is not None and pp is not None and da is not None and pp - pn > da + 0.05 * pp:
            add("ppe_net", y, pn - pp, "ppe_drop_exceeds_da",
                f"PP&E fell {pp - pn:.2f}, D&A was {da:.2f}: impairment, sale or reclassification")

        # 7. big year-on-year moves in operating lines (not out of a ramp-up year)
        if p in ramp:
            continue
        for key in ("revenue", "ebit", "da", "interest_expense"):
            a, b = get(key, y), get(key, p)
            if a is None or b is None or b == 0:
                continue
            if abs(a / b - 1) > 0.5 and abs(a - b) > 0.05 * scale:
                add(key, y, a - b, "large_yoy_change", f"{key} changed {a / b - 1:+.0%}")

    return flags


# ---------------------------------------------------------------- CLI


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("export")
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--as-of", required=True, type=date.fromisoformat)
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    h = compute(read_export(args.export), args.ticker, args.as_of, source=Path(args.export).name)
    text = json.dumps(h, indent=2, default=str)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}: {len(h['meta']['years'])} years, "
              f"{len(h['anomaly_flags'])} anomaly flags")
    else:
        print(text)


if __name__ == "__main__":
    main()
