"""src.run and src.report: run folder contents and the no-typed-numbers rule."""

import json
import shutil
from pathlib import Path

import pytest
import yaml

from src.report import literal_numbers, main as report_main, render
from src.run import run
from tests.test_dcf import base_case

OUT = {"enterprise_value": 1500.0, "value_per_share": 12.3456, "wacc": {"wacc": 0.0912},
       "years": [{"year": 2026, "revenue": 1000.0}], "tv_share_of_ev": 0.8}


def test_render_placeholders():
    t = ("EV is {{enterprise_value|money0}}; WACC {{wacc.wacc|pct2}}; "
         "first year {{years.0.year|year}} revenue {{years.0.revenue}}; run {{run_id}}.")
    assert render(t, OUT, "R1") == "EV is 1,500; WACC 9.12%; first year 2026 revenue 1,000.0; run R1."


@pytest.mark.parametrize("text", [
    "The value is 12.35 per share.", "WACC of 9.1% is high.", "EV of $1,500 million.",
    "Terminal value is 80% of EV.", "An 8.2x multiple."])
def test_typed_numbers_rejected(text):
    assert literal_numbers(text)
    with pytest.raises(ValueError, match="typed into the template"):
        render(text, OUT, "R1")


@pytest.mark.parametrize("text", [
    "In 2026 the hotel opens 166 more keys.",            # 166 is a typed number -> must fail
])
def test_counts_are_numbers_too(text):
    assert literal_numbers(text) == ["166"]


@pytest.mark.parametrize("text", [
    "The 2031 Notes defaulted in 2025 (20-F p.F-12, note 10).",
    "See the 20-F and Q3 results; v3 used a different method.",
    "1. Revenue\n2. Margins",
    "The P10 and P90 values bound the range.",
])
def test_allowed_literals(text):
    assert literal_numbers(text) == []


def test_unknown_key_fails():
    with pytest.raises(KeyError):
        render("{{equity_valu}}", OUT, "R1")


def _company(tmp_path, d):
    root = tmp_path / "TEST"
    root.mkdir()
    (root / "assumptions.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    write_betas(root, d)
    return root


def write_betas(root, d):
    """betas.json that measured each peer beta as typed (src.beta output shape)."""
    peers = d["wacc"]["beta"].get("peers", []) if isinstance(d["wacc"]["beta"], dict) else []
    (root / "betas.json").write_text(json.dumps({
        "meta": {"as_of": str(d["meta"]["as_of"])},
        "peers": {p["ticker"]: {"benchmark": "IDX", "beta": p["levered_beta"], "se": 0.1,
                                "r2": 0.5, "n_obs": 104, "n_expected": 104,
                                "zero_return_share": 0.0, "flags": []}
                  for p in peers if p.get("ticker")}}), encoding="utf-8")


def test_run_writes_folder_and_report(tmp_path):
    root = _company(tmp_path, base_case(g=0.02, tg=0.02))
    assert run(root) == 0
    rid = (root / "runs" / "LATEST").read_text().strip()
    folder = root / "runs" / rid
    assert {p.name for p in folder.iterdir()} == {"assumptions.yaml", "outputs.json",
                                                  "validator.json", "manifest.json"}
    assert json.loads((folder / "manifest.json").read_text())["passed"] is True
    (root / "report.template.md").write_text("Value per share: {{value_per_share|money}}.",
                                             encoding="utf-8")
    assert report_main(str(root)) == 0
    assert (root / "report.md").read_text().startswith("Value per share: ")


def test_report_refuses_failed_run(tmp_path):
    d = base_case(g=0.02, tg=0.02)
    d["forecast"]["capex"]["pct"]["values"] = [0.02] * 5     # terminal capex < D&A
    root = _company(tmp_path, d)
    assert run(root) == 1
    (root / "report.template.md").write_text("EV {{enterprise_value}}", encoding="utf-8")
    assert report_main(str(root)) == 1
    assert not (root / "report.md").exists()


def test_invalid_input_exit_code(tmp_path):
    d = base_case()
    d["forecast"]["tax_rate"]["values"] = [0.25]
    assert run(_company(tmp_path, d)) == 2
