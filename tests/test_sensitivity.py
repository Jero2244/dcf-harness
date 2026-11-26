"""src.sensitivity: tornado and grid against closed forms, refusals, report placeholders."""

import json

import pytest

from src.model.schema import Assumptions
from src.report import main as report_main
from src.run import run
from src.sensitivity import analyse, grid, main as sens_main, tornado
from tests.test_dcf import base_case, sv
from tests.test_report_run import _company


def by_driver(rows):
    return {r["driver"]: r for r in rows}


def ps(row, side):
    return row[side]["value_per_share"]


def test_closed_forms_zero_growth():
    # base: FCFF 150 forever, r = 10%, 1 share -> 1500 per share
    rows = by_driver(tornado(Assumptions.model_validate(base_case())))
    assert ps(rows["wacc"], "down") == pytest.approx(150 / 0.09)
    assert ps(rows["wacc"], "up") == pytest.approx(150 / 0.11)
    assert ps(rows["margin"], "up") == pytest.approx(1000 * 0.22 * 0.75 / 0.10)
    assert ps(rows["tax_rate"], "up") == pytest.approx(1000 * 0.20 * 0.73 / 0.10)
    assert ps(rows["capex"], "up") == pytest.approx(145 / 0.10)       # capex 50 -> 55
    assert ps(rows["da_pct"], "up") == pytest.approx(160 / 0.10)      # D&A 50 -> 60, EBIT fixed
    assert rows["wacc"]["swing_per_share"] == pytest.approx(150 / 0.09 - 150 / 0.11)
    assert rows["wacc"]["up_change_per_share"] == pytest.approx(150 / 0.11 - 1500)


def test_terminal_growth_closed_form():
    rows = by_driver(tornado(Assumptions.model_validate(base_case())))
    pv5 = sum(150 * 1.1 ** -k for k in range(1, 6))
    for side, g in (("down", -0.005), ("up", 0.005)):
        tv = 150 * (1 + g) / (0.10 - g)
        assert ps(rows["terminal_growth"], side) == pytest.approx(pv5 + tv * 1.1 ** -5)


def test_skips_drivers_the_model_does_not_use_and_sorts():
    rows = tornado(Assumptions.model_validate(base_case()))
    names = {r["driver"] for r in rows}
    assert names.isdisjoint({"exit_multiple", "terminal_ronic", "revenue_level",
                             "da_lives", "nwc_pct"})
    swings = [r["swing_per_share"] for r in rows]
    assert swings == sorted(swings, reverse=True)


def test_refused_case_is_null_with_error():
    # WACC 1.5%, g 1%: WACC - 1pp is below g, so the model refuses that case
    d = base_case(r_equity=0.015, tg=0.01)
    rows = by_driver(tornado(Assumptions.model_validate(d)))
    assert rows["wacc"]["down"]["value_per_share"] is None
    assert "terminal growth" in rows["wacc"]["down"]["error"]
    assert rows["wacc"]["swing_per_share"] is None
    assert rows["wacc"]["up"]["value_per_share"] is not None


def test_grid_centre_is_base_and_axes():
    a = Assumptions.model_validate(base_case(g=0.02, tg=0.02))
    out = analyse(a)
    g = out["grid"]
    assert g["cols"] == "terminal_growth"
    assert g["row_values"][2] == pytest.approx(0.10)
    assert g["col_values"][2] == pytest.approx(0.02)
    assert g["value_per_share"][2][2] == pytest.approx(out["base"]["value_per_share"])
    # lower WACC and higher g both raise value
    assert g["value_per_share"][0][2] > g["value_per_share"][2][2] > g["value_per_share"][4][2]
    assert g["value_per_share"][2][4] > g["value_per_share"][2][2] > g["value_per_share"][2][0]


def test_grid_uses_exit_multiple_without_gordon():
    d = base_case()
    d["terminal"] = {"method": "exit_multiple", "metric": "ebitda", "multiple": sv(8.0)}
    g = grid(Assumptions.model_validate(d))
    assert g["cols"] == "exit_multiple"
    assert g["col_values"] == pytest.approx([6.0, 7.0, 8.0, 9.0, 10.0])
    rows = by_driver(tornado(Assumptions.model_validate(d)))
    assert "exit_multiple" in rows and "terminal_growth" not in rows


def test_command_writes_file_and_report_uses_it(tmp_path):
    root = _company(tmp_path, base_case(g=0.02, tg=0.02))
    assert run(root) == 0
    assert sens_main(str(root)) == 0
    rid = (root / "runs" / "LATEST").read_text().strip()
    data = json.loads((root / "runs" / rid / "sensitivity.json").read_text())
    assert data["run_id"] == rid
    (root / "report.template.md").write_text(
        "Top driver: {{sensitivity.tornado.0.label}}, swing "
        "{{sensitivity.tornado.0.swing_per_share|money}}.", encoding="utf-8")
    assert report_main(str(root)) == 0
    text = (root / "report.md").read_text()
    assert data["tornado"][0]["label"] in text


def test_command_refuses_failed_run(tmp_path):
    d = base_case(g=0.02, tg=0.02)
    d["forecast"]["capex"]["pct"]["values"] = [0.02] * 5     # terminal capex < D&A
    root = _company(tmp_path, d)
    assert run(root) == 1
    assert sens_main(str(root)) == 1
    rid = (root / "runs" / "LATEST").read_text().strip()
    assert not (root / "runs" / rid / "sensitivity.json").exists()


def test_report_renders_null_as_na():
    from src.report import render
    out = {"sensitivity": {"grid": {"value_per_share": [[None, 1.0]]}}}
    assert render("{{sensitivity.grid.value_per_share.0.0}}", out, "R1") == "n/a"
