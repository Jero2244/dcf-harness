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
            "country_risk": s(0.0, "judgment:reference", "US company"),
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
            "country_risk": s(0.0, "judgment:reference", "US company"),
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
        "bridge": {"cash": s(0, "judgment:reference", "segment EV only"),
                   "debt": s(0, "judgment:reference", "segment EV only"),
                   "shares_diluted": s(1, "judgment:reference", "segment EV only")},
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


def main():
    OUT.mkdir(exist_ok=True)
    cases = {"amzn_p1_as_built": p1_case(False, False),
             "amzn_p1_wacc_fixed": p1_case(True, False),
             "amzn_p1_all_fixed": p1_case(True, True),
             "aws_p3_as_built": p3_aws_case()}
    for name, case in cases.items():
        (OUT / f"{name}.yaml").write_text(yaml.safe_dump(case, sort_keys=False), encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
