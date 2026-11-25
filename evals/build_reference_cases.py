"""Build eval cases from the rareliquid reference workbooks.

The workbooks stay local (evals/reference/, ignored by git). The generated
YAML cases are committed, so the tests run without the workbooks.

    python evals/build_reference_cases.py

Cases
-----
amzn_p1_as_built   reproduces part 1 exactly, with both of its errors:
                   - NWC: cash-flow-statement sign used as increase-in-NWC
                   - discount rate: named range `wacc` links to an external
                     Chipotle DCF workbook (8.4806%), not the AMZN WACC sheet
amzn_p1_wacc_fixed discount rate from the AMZN WACC sheet; NWC error kept
amzn_p1_all_fixed  both errors corrected
aws_p3_as_built    the AWS segment of part 3 (perpetuity + exit-multiple blend)
mrno_v3            the user's MRNO valuation, latest version (FCF_EVA_MRNO_v3.xlsx)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import openpyxl
import yaml

ROOT = Path(__file__).parent
REF = ROOT / "reference"
OUT = ROOT / "cases"
COLS6 = "LMNOPQ"   # 2024..2029 in part 1 / operating model
COLS6_P3 = "FGHIJK"  # 2024..2029 in part 3 segment sheets


def wb(name):
    return openpyxl.load_workbook(REF / name, data_only=True)


def cells(ws, cols, row):
    return [float(ws[f"{c}{row}"].value) for c in cols]


def s(value, src, why="as in reference model"):
    return {"value": float(value), "source": src, "rationale": why}


def series(values, src, why="as in reference model"):
    return {"values": values, "source": src, "rationale": why}


CHIPOTLE_WACC = 0.084806  # cached external-link value, [Chipotle DCF]DCF!E18


def p1_case(fix_wacc: bool, fix_nwc: bool) -> dict:
    w = wb("rareliquid-advanced-dcf-part-1.xlsx")
    d, k = w["DCF"], w["WACC"]
    tag = "data:rareliquid_p1!DCF"
    nwc = cells(d, COLS6, 64)
    if fix_nwc:
        nwc = [-x for x in nwc]
    a = {
        "meta": {
            "ticker": "AMZN", "as_of": date(2024, 8, 30), "valuation_date": date(2024, 8, 30),
            "first_fy_end": date(2024, 12, 31), "horizon_years": 6, "currency": "USD",
            "units": "millions", "inflation_basis": "nominal", "reporting_framework": "US_GAAP",
        },
        "timing": {"mid_year": True, "stub": "prorate", "day_count": "30/360"},
        "base": {"revenue": s(d["K29"].value, f"{tag}!K29")},
        "forecast": {
            "revenue": {"method": "explicit",
                        "revenue": series(cells(d, COLS6, 29), f"{tag}!L29:Q29")},
            "ebit": {"method": "margin", "margin": series(cells(d, COLS6, 47), f"{tag}!L47:Q47")},
            "tax_rate": series(cells(d, COLS6, 52), f"{tag}!L52:Q52"),
            "da": {"method": "pct_revenue", "pct": series(cells(d, COLS6, 57), f"{tag}!L57:Q57")},
            "capex": {"method": "pct_revenue", "pct": series(cells(d, COLS6, 61), f"{tag}!L61:Q61")},
            "nwc": {"method": "change_pct_revenue", "pct": series(
                nwc, f"{tag}!L64:Q64",
                "sign flipped: CFS sign converted to increase-in-NWC" if fix_nwc
                else "as built: CFS sign used as increase-in-NWC (reference error)")},
        },
        "wacc": {
            "risk_free": s(k["F11"].value, "data:rareliquid_p1!WACC!F11"),
            "erp": s(k["F13"].value, "data:rareliquid_p1!WACC!F13"),
            "beta": s(k["F12"].value, "data:rareliquid_p1!WACC!F12"),
            "country_risk": s(0.0, "judgment:reference", "US company: no country risk premium"),
            "cost_of_debt_pretax": s(k["F17"].value, "data:rareliquid_p1!WACC!F17"),
            "tax_rate_marginal": s(k["F18"].value, "data:rareliquid_p1!WACC!F18"),
            "debt_weight": s(k["F16"].value, "data:rareliquid_p1!WACC!F16"),
        },
        "terminal": {"method": "gordon", "growth": s(d["L11"].value, f"{tag}!L11"),
                     "reinvestment": "carry_forward"},
        "bridge": {
            "cash": s(d["Q101"].value, f"{tag}!Q101"),
            "debt": s(d["Q102"].value, f"{tag}!Q102"),
            "shares_diluted": s(d["Q105"].value, f"{tag}!Q105"),
        },
    }
    if not fix_wacc:
        a["wacc"]["discount_rate_override"] = s(
            CHIPOTLE_WACC, "data:rareliquid_p1!names:wacc",
            "as built: named range links to an external Chipotle DCF workbook (reference error)")
    errors = ([] if fix_nwc else ["nwc_sign_cfs_convention"]) +              ([] if fix_wacc else ["discount_rate_external_link"])
    expected = {"tolerance_rel": 1e-6, "wacc_components": float(k["F22"].value)}
    if not fix_wacc and not fix_nwc:
        expected.update(value_per_share=float(d["Q106"].value),
                        enterprise_value=float(d["Q100"].value))
    label = {(False, False): "reproduced as built", (True, False): "WACC link fixed",
             (True, True): "WACC link and NWC sign fixed"}[(fix_wacc, fix_nwc)]
    return {"description": f"rareliquid AMZN part 1, {label}",
            "planted_errors": errors, "assumptions": a, "expected": expected}


def p3_aws_case() -> dict:
    w = wb("rareliquid-advanced-dcf-part-3.xlsx")
    aws, k, om = w["AWS"], w["WACC"], w["Operating Model"]
    tag = "data:rareliquid_p3!AWS"
    rev = cells(aws, COLS6_P3, 12)
    ebit = cells(aws, COLS6_P3, 15)
    a = {
        "meta": {
            "ticker": "AMZN", "as_of": date(2024, 10, 31), "valuation_date": date(2024, 10, 31),
            "first_fy_end": date(2024, 12, 31), "horizon_years": 6, "currency": "USD",
            "units": "millions", "inflation_basis": "nominal", "reporting_framework": "US_GAAP",
        },
        "timing": {"mid_year": True, "stub": "prorate", "day_count": "30/360"},
        "base": {"revenue": s(aws["E12"].value, f"{tag}!E12")},
        "forecast": {
            "revenue": {"method": "explicit", "revenue": series(rev, f"{tag}!F12:K12")},
            "ebit": {"method": "margin",
                     "margin": series([e / r for e, r in zip(ebit, rev)], f"{tag}!F16:K16")},
            "tax_rate": series(cells(aws, COLS6_P3, 19), f"{tag}!F19:K19"),
            "da": {"method": "pct_revenue", "pct": series(cells(aws, COLS6_P3, 24), f"{tag}!F24:K24")},
            "capex": {"method": "pct_revenue", "pct": series(cells(aws, COLS6_P3, 27), f"{tag}!F27:K27")},
            "nwc": {"method": "change_pct_revenue",
                    "pct": series(cells(aws, COLS6_P3, 30), f"{tag}!F30:K30",
                                  "as built: CFS sign used as increase-in-NWC (reference error)")},
        },
        "wacc": {
            "risk_free": s(k["F11"].value, "data:rareliquid_p3!WACC!F11"),
            "erp": s(k["F13"].value, "data:rareliquid_p3!WACC!F13"),
            "beta": s(k["F12"].value, "data:rareliquid_p3!WACC!F12",
                      "relevered peer beta; reference relevers with net debt but weights use gross debt"),
            "country_risk": s(0.0, "judgment:reference", "US company: no country risk premium"),
            "cost_of_debt_pretax": s(k["F17"].value, "data:rareliquid_p3!WACC!F17"),
            "tax_rate_marginal": s(k["F18"].value, "data:rareliquid_p3!WACC!F18"),
            "debt_weight": s(k["F16"].value, "data:rareliquid_p3!WACC!F16"),
        },
        "terminal": {
            "method": "blend", "weight_gordon": float(aws["C46"].value),
            "gordon": {"method": "gordon", "growth": s(aws["G46"].value, f"{tag}!G46"),
                       "reinvestment": "carry_forward"},
            "exit": {"method": "exit_multiple", "metric": "ebitda",
                     "multiple": s(aws["K47"].value, "data:rareliquid_p3!Comps!AC22")},
        },
        # segment only: no bridge. shares = 1 so value_per_share = EV.
        "bridge": {"cash": s(0, "judgment:reference", "segment EV only: no bridge items"),
                   "debt": s(0, "judgment:reference", "segment EV only: no bridge items"),
                   "shares_diluted": s(1, "judgment:reference",
                                       "segment EV only: one share so per-share value = EV")},
    }
    return {
        "description": "rareliquid AMZN part 3, AWS segment (blend 80% gordon / 20% exit)",
        "planted_errors": ["nwc_sign_cfs_convention", "exit_tv_discounted_mid_year",
                           "beta_relevered_net_debt_vs_gross_weights"],
        "assumptions": a,
        "expected": {
            "tolerance_rel": 1e-6,
            "wacc": float(om["L10"].value),
            "reference_ev_gordon_only": float(aws["G49"].value),
            "reference_ev_blend": float(aws["K41"].value),
            "reference_pv_exit_tv_mid_year": float(aws["K49"].value),
            "note": ("the reference discounts the exit-multiple TV at the mid-year point; "
                     "the harness discounts it at year end, so the blend differs by "
                     "(1-w) * pv_exit_ref * ((1+wacc)^-0.5 - 1)"),
        },
    }


def mrno_v3_case() -> dict:
    """User's own MRNO valuation (FCF_EVA_MRNO_v3.xlsx, saved 2026-06-21), thousands of USD.

    The reference discounts the explicit years with FCF!row 20, which holds
    hard-coded FCFF values. Two of them (2028, 2029) are stale and differ from
    the live FCFF in row 14. The harness computes FCFF from components, so it
    matches the live row 14. `expected` carries the exact adjustment.
    """
    w = wb("FCF_EVA_MRNO_v3.xlsx")
    f, e = w["FCF"], w["EVA"]
    tag = "data:mrno_v3!FCF"
    cols = "DEFGH"  # 2026p..2030p
    rev = cells(f, cols, 3)
    ebit = cells(f, cols, 8)
    tax = [(-t / b if b > 0 else 0.0) for t, b in zip(cells(f, cols, 9), ebit)]
    a = {
        "meta": {
            "ticker": "MRNO", "as_of": date(2026, 6, 21), "valuation_date": date(2025, 12, 31),
            "first_fy_end": date(2026, 12, 31), "horizon_years": 5, "currency": "USD",
            "units": "thousands", "inflation_basis": "nominal", "reporting_framework": "IFRS",
        },
        "timing": {"mid_year": False, "stub": "none", "day_count": "act/365"},
        "base": {"revenue": s(f["C3"].value, f"{tag}!C3", "2025e revenue")},
        "forecast": {
            "revenue": {"method": "growth", "growth": series(
                cells(f, cols, 4), f"{tag}!D4:H4", "ramp-up of Grand Island II, then 2.5%")},
            "ebit": {"method": "margin", "margin": series(
                [x / r for x, r in zip(ebit, rev)], f"{tag}!D8:H8",
                "EBITDA margin (D6:H6) less projected D&A")},
            "tax_rate": series(tax, f"{tag}!D9:H9", "30% when EBIT > 0, else 0; no loss carryforward"),
            "da": {"method": "pct_revenue", "pct": series(
                [x / r for x, r in zip(cells(f, cols, 7), rev)], f"{tag}!D7:H7",
                "as built: D&A grows at the prior-year D&A/PP&E ratio")},
            "capex": {"method": "pct_revenue", "pct": series(
                [x / r for x, r in zip(cells(f, cols, 12), rev)], f"{tag}!D12:H12",
                "maintenance 3.5% of sales + Grand Island II expansion 20,000 in 2026")},
            "nwc": {"method": "change_pct_revenue", "pct": series(
                [x / r for x, r in zip(cells(f, cols, 13), rev)], f"{tag}!D13:H13",
                "as built: NOWC block, totals grown at the NOWC/sales ratio")},
        },
        "wacc": {
            "risk_free": s(e["U6"].value, "data:mrno_v3!EVA!U6", "US 10Y"),
            "erp": s(e["U10"].value, "data:mrno_v3!EVA!U10"),
            "beta": s(e["U9"].value, "data:mrno_v3!EVA!U9",
                      "Hamada relevered: unlevered 0.80 at D/E 0.71 (comps average)"),
            "country_risk": s(e["U11"].value, "data:mrno_v3!EVA!U11", "Mexico, EMBI"),
            "cost_of_debt_pretax": s(e["U13"].value, "data:mrno_v3!EVA!U13", "contractual rate"),
            "tax_rate_marginal": s(e["U8"].value, "data:mrno_v3!EVA!U8"),
            "debt_weight": s(e["U5"].value, "data:mrno_v3!EVA!U5", "D/(D+E) from D/E 0.71"),
        },
        "terminal": {"method": "gordon", "growth": s(f["C26"].value, f"{tag}!C26"),
                     "reinvestment": "carry_forward"},
        "bridge": {
            "cash": s(0.0, "judgment:reference", "as built: cash not added in the bridge"),
            "debt": s(f["C36"].value, f"{tag}!C34:C36",
                      "total debt 552,000 at 43% of face (market value of distressed debt)"),
            "shares_diluted": s(f["C39"].value, f"{tag}!C39", "thousands of shares"),
        },
    }
    df = cells(f, cols, 21)
    stale = sum((live - used) * d for live, used, d in
                zip(cells(f, cols, 14), cells(f, cols, 20), df))
    ref_ev = float(f["C31"].value)
    shares = float(f["C39"].value)
    return {
        "description": "MRNO (user's model v3, 2026-06-21): FCFF DCF, thousands of USD",
        "planted_errors": [
            "hardcoded_stale_fcff", "terminal_capex_below_da", "da_rate_used_as_growth",
            "nwc_total_not_sum_of_items", "ratio_used_as_growth_rate", "bridge_missing_cash",
            "cost_of_debt_inconsistent_with_debt_price", "external_link_comparables",
            "eva_terminal_ref_errors", "tax_no_loss_carryforward",
        ],
        "assumptions": a,
        "expected": {
            "tolerance_rel": 1e-6,
            "wacc": float(e["U15"].value),
            "reference_ev": ref_ev,
            "reference_value_per_share": float(f["C40"].value),
            "stale_fcff_pv_adjustment": stale,
            "enterprise_value": ref_ev + stale,
            "value_per_share": (ref_ev + stale - float(f["C36"].value)) / shares,
            "note": "reference EV uses stale hard-coded FCFF for 2028-2029 (FCF!F20:G20)",
        },
    }


def main():
    OUT.mkdir(exist_ok=True)
    cases = {"amzn_p1_as_built": p1_case(False, False),
             "amzn_p1_wacc_fixed": p1_case(True, False),
             "amzn_p1_all_fixed": p1_case(True, True),
             "aws_p3_as_built": p3_aws_case(),
             "mrno_v3": mrno_v3_case()}
    for name, case in cases.items():
        (OUT / f"{name}.yaml").write_text(yaml.safe_dump(case, sort_keys=False), encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
