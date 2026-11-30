"""validate.py: each check fires on the case it is meant for, and stays quiet otherwise."""

import copy
from pathlib import Path

import pytest
import yaml

from src.model.schema import Assumptions
from src.validate import validate
from tests.test_dcf import base_case, ser, sv

CASES = Path(__file__).parent.parent / "evals" / "cases"


def case(name):
    return yaml.safe_load((CASES / f"{name}.yaml").read_text(encoding="utf-8"))["assumptions"]


def checks(rep):
    return {f.check for f in rep.errors} | {f.check for f in rep.warnings}


def history(**diag):
    base = {"revenue_last": 1000.0, "steady_years": [2023, 2024, 2025]}
    base.update(diag)
    return {"meta": {"scaling": "millions", "currency": "US Dollar"}, "diagnostics": base,
            "derived": {}, "series": {}}


def run(d, h=None, root=None):
    return validate(Assumptions.model_validate(d), h, root)


# ---------------------------------------------------------------- clean case


def test_clean_case_passes():
    rep = run(base_case(g=0.02, tg=0.02))
    assert rep.passed, [f.message for f in rep.errors + rep.warnings]


# ---------------------------------------------------------------- errors


def test_terminal_capex_below_da_is_error():
    d = base_case(g=0.02, tg=0.02)
    d["forecast"]["capex"]["pct"] = ser([0.02] * 5)          # capex 2% < D&A 5%
    rep = run(d)
    assert "terminal_capex_below_da" in {f.check for f in rep.errors}
    d["terminal"] = {"method": "gordon", "growth": sv(0.02), "reinvestment": "ronic",
                     "ronic": sv(0.10)}
    assert "terminal_capex_below_da" not in checks(run(d))


def test_model_failure_is_reported_not_raised():
    rep = run(base_case(g=0.06, r_equity=0.05))
    assert [f.check for f in rep.errors] == ["model_failed"]


def test_nwc_none_when_material_is_error():
    rep = run(base_case(), history(delta_nwc_abs_pct_revenue_avg=0.03))
    assert "nwc_none_material" in {f.check for f in rep.errors}
    assert "nwc_none_material" not in checks(run(base_case(), history(delta_nwc_abs_pct_revenue_avg=0.002)))


def test_base_revenue_must_match_history():
    rep = run(base_case(), history(revenue_last=900.0))
    assert "base_revenue_vs_history" in {f.check for f in rep.errors}


def test_history_units_are_converted():
    d = base_case()
    d["meta"]["units"] = "thousands"
    d["base"]["revenue"] = sv(1_000_000.0)                   # 1,000 millions in thousands
    assert "base_revenue_vs_history" not in checks(run(d, history()))


def test_currency_mismatch_is_error():
    h = history()
    h["meta"]["currency"] = "Mexican Peso"
    assert "currency_mismatch" in {f.check for f in run(base_case(), h).errors}


def test_unresolved_derived_source_is_error():
    d = base_case()
    d["forecast"]["tax_rate"]["source"] = "derived:tax_rate_3y_avg"
    rep = run(d, history())
    assert "unresolved_source" in {f.check for f in rep.errors}


def test_filing_source_must_exist(tmp_path):
    d = base_case()
    d["wacc"]["erp"]["source"] = "filing:10-K_2025.pdf p.12"
    assert "unresolved_source" in checks(run(d, root=tmp_path))
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "10-K_2025.pdf").write_bytes(b"%PDF")
    assert "unresolved_source" not in checks(run(d, root=tmp_path))


# ---------------------------------------------------------------- warnings and overrides


def test_reference_external_link_wacc_is_flagged():
    assert "wacc_override_gap" in checks(validate(Assumptions.model_validate(case("amzn_p1_as_built"))))
    assert "wacc_override_gap" not in checks(validate(Assumptions.model_validate(case("amzn_p1_wacc_fixed"))))


def test_reference_nwc_sign_error_is_flagged():
    # rareliquid CFS: NWC used cash in 7 of 10 years (2015-2024), about 2% of sales
    h = history(revenue_last=574785.0, delta_nwc_cash_use_share=0.7,
                delta_nwc_abs_pct_revenue_avg=0.02)
    as_built = validate(Assumptions.model_validate(case("amzn_p1_as_built")), h)
    fixed = validate(Assumptions.model_validate(case("amzn_p1_all_fixed")), h)
    assert "nwc_direction_vs_history" in checks(as_built)
    assert "nwc_direction_vs_history" not in checks(fixed)


def test_mrno_flags():
    h = history(revenue_last=59.55, cash_last=15.2, debt_total_last=605.47,
                non_operating_assets_last=204.32, ebit_margin_max=-0.36,
                delta_nwc_cash_use_share=0.0, delta_nwc_abs_pct_revenue_avg=0.28)
    rep = validate(Assumptions.model_validate(case("mrno_v3")), h)
    assert {f.check for f in rep.errors} == {"terminal_capex_below_da"}
    assert {"tv_share_high", "nwc_direction_vs_history", "margin_above_history",
            "bridge_cash_missing", "bridge_debt_vs_history",
            "non_operating_assets_missing"} <= {f.check for f in rep.warnings}


def test_override_justifies_warning():
    d = base_case(g=0.02, tg=0.02)
    d["timing"]["mid_year"] = True
    d["terminal"]["growth"] = sv(0.045)
    d["forecast"]["revenue"]["growth"] = ser([0.045] * 5)
    rep = run(d)
    assert not rep.passed and "terminal_growth_high" in checks(rep)
    d["overrides"] = [{"check": "terminal_growth_high", "justification": "short"}]
    assert not run(d).passed                                   # too short to count
    d["overrides"] = [{"check": "terminal_growth_high",
                       "justification": "Nominal USD; inflation target 2% + real growth 2.5% (research:fact-004)"},
                      {"check": "tv_share_high",
                       "justification": "Steady business from year 1; the TV share follows from 4.5% growth"}]
    rep = run(d)
    assert rep.passed
    assert all(w.justified for w in rep.warnings)


def test_errors_cannot_be_overridden():
    d = base_case(g=0.02, tg=0.02)
    d["forecast"]["capex"]["pct"] = ser([0.02] * 5)
    d["overrides"] = [{"check": "terminal_capex_below_da",
                       "justification": "We believe the hotel needs no capex for ever and ever."}]
    assert not run(d).passed


def test_da_rate_drift():
    d = base_case(g=0.02, tg=0.02)
    d["base"]["ppe_net"] = sv(1000.0)
    d["forecast"]["da"]["pct"] = ser([0.05, 0.06, 0.07, 0.08, 0.09])
    d["forecast"]["capex"]["pct"] = ser([0.09] * 5)
    assert "da_rate_drift" in checks(run(d))


# ---------------------------------------------------------------- beta (estimate-wacc skill)

from tests.test_dcf import peer, peers_beta  # noqa: E402


def test_typed_beta_warns():
    # an industry levered beta used as is (MRNO r1: Damodaran US Hotel/Gaming 1.08)
    d = base_case(g=0.02, tg=0.02)
    d["wacc"]["beta"] = sv(1.08)
    rep = run(d)
    assert "beta_not_from_peers" in {f.check for f in rep.warnings}
    assert not rep.passed
    d["overrides"] = [{"check": "beta_not_from_peers",
                       "justification": "reference model reproduces the v3 workbook beta"}]
    assert run(d).passed


def test_small_peer_set_warns():
    d = base_case(g=0.02, tg=0.02)
    d["wacc"]["beta"] = peers_beta(peer("Playa Hotels", 1.1), peer("Hyatt", 1.0))
    assert "beta_peer_set_small" in checks(run(d))


def test_industry_aggregate_as_peer_warns():
    d = base_case(g=0.02, tg=0.02)
    d["wacc"]["beta"] = peers_beta(peer("Playa Hotels", 1.1), peer("Hyatt", 1.0),
                                   peer("Damodaran US Hotel/Gaming (63 firms)", 1.08))
    rep = run(d)
    assert "beta_peer_is_aggregate" in checks(rep)
    assert "beta_peer_set_small" not in checks(rep)


def test_named_peer_set_is_quiet():
    d = base_case(g=0.02, tg=0.02)
    d["wacc"]["beta"] = peers_beta(peer("Playa Hotels", 1.1, 0.9), peer("Hyatt", 1.0, 0.4),
                                   peer("Grupo Posadas", 0.9, 1.2))
    assert not checks(run(d)) & {"beta_not_from_peers", "beta_peer_set_small",
                                 "beta_peer_is_aggregate"}


def test_peer_sources_are_resolved(tmp_path):
    d = base_case(g=0.02, tg=0.02)
    p = peer("Playa Hotels", 1.1)
    p["source"] = "filing:missing.htm p.10"
    d["wacc"]["beta"] = peers_beta(p, peer("Hyatt", 1.0), peer("Grupo Posadas", 0.9))
    rep = run(d, root=tmp_path)
    assert any(f.check == "unresolved_source" and "peers[0]" in f.path for f in rep.errors)
