"""compute_history on a small synthetic Refinitiv-style export."""

from datetime import date, datetime

import openpyxl
import pytest

from src.history import compute, read_export

YEARS = [2022, 2023, 2024]
SOURCE_DATES = [datetime(2023, 3, 1), datetime(2024, 3, 1), datetime(2025, 3, 1)]

IS_ROWS = {
    "Revenue from Business Activities - Total": [100.0, 110.0, 121.0],
    "Earnings before Interest & Taxes (EBIT)": [10.0, 12.0, 14.0],
    "Earnings before Interest & Taxes (EBIT) - Normalized": [10.0, 12.0, 60.0],
    "Earnings before Interest, Taxes, Depreciation & Amortization (EBITDA)": [15.0, 17.5, 20.0],
    "Depreciation, Depletion & Amortization - Total": [5.0, 5.5, 6.0],
    "Income before Taxes": [8.0, 10.0, 12.0],
    "Income Taxes": [2.0, 2.5, 3.0],
    "Foreign Exchange Gain/(Loss) - Non-Business": [0.0, 0.0, 20.0],
}
BS_ROWS = {
    "Cash & Short-Term Investments": [5.0, 6.0, 7.0],
    "Trade Accounts & Trade Notes Receivable - Net": [10.0, 11.0, 12.1],
    "Inventories - Total": [20.0, 22.0, 24.2],
    "Trade Accounts & Trade Notes Payable - Short-Term": [15.0, 16.5, 18.15],
    "Property, Plant & Equipment - Net - Total": [50.0, 55.0, 30.0],
    "Total Assets": [100.0, 110.0, 120.0],
    "Total Liabilities & Equity": [100.0, 110.0, 120.0],
    "Debt - Total": [40.0, 40.0, 40.0],
}


def _sheet(wb, title, rows):
    ws = wb.create_sheet(title)
    ws.append([f"Company Fundamentals - {title}"])
    ws.append(["Scaling", "Millions"])
    ws.append(["Statement Data"] + [str(y) for y in YEARS])
    ws.append(["Source Date"] + SOURCE_DATES)
    ws.append([f"{title} - Standardized (Currency: US Dollar)"])
    for label, vals in rows.items():
        ws.append([label] + vals)


@pytest.fixture
def export(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Income Statement", IS_ROWS)
    _sheet(wb, "Balance Sheet", BS_ROWS)
    p = tmp_path / "export.xlsx"
    wb.save(p)
    return read_export(p)


def test_reads_meta(export):
    assert export["years"] == YEARS
    assert export["scaling"] == "millions"
    assert export["currency"] == "US Dollar"


def test_as_of_drops_unpublished_years(export):
    h = compute(export, "TST", date(2025, 1, 1))
    assert h["meta"]["years"] == [2022, 2023]
    assert h["meta"]["dropped_after_as_of"] == [2024]
    assert 2024 not in h["series"]["revenue"]


def test_nwc_and_ratios(export):
    h = compute(export, "TST", date(2025, 12, 31))
    nwc = h["series"]["nwc_operating"]
    assert nwc[2022] == pytest.approx(10 + 20 - 15)
    assert h["derived"]["delta_nwc"][2023] == pytest.approx((11 + 22 - 16.5) - 15)
    assert h["derived"]["ebit_margin"][2024] == pytest.approx(14 / 121)
    assert h["derived"]["revenue_growth"][2023] == pytest.approx(0.10)
    d = h["diagnostics"]
    assert d["delta_nwc_cash_use_share"] == 1.0          # NWC grows with sales: uses cash
    assert d["nwc_sign"] == "positive"
    assert d["capex_is_proxy"] is True
    # capex proxy from the PP&E roll: 55 - 50 + 5.5
    assert h["derived"]["capex_proxy"][2023] == pytest.approx(10.5)


def test_anomaly_flags(export):
    h = compute(export, "TST", date(2025, 12, 31))
    rules = {(f["rule"], f["year"]) for f in h["anomaly_flags"]}
    assert ("normalized_vs_reported_gap", 2024) in rules
    assert ("large_non_operating_item", 2024) in rules        # FX gain 20 on revenue 121
    assert ("ppe_drop_exceeds_da", 2024) in rules             # 55 -> 30 with D&A 6
    assert not any(y == 2023 for _, y in rules)
    ids = [f["id"] for f in h["anomaly_flags"]]
    assert ids == [f"flag-{i:03d}" for i in range(1, len(ids) + 1)]
