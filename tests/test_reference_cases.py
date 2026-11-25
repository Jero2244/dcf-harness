"""Reproduce third-party reference models from evals/cases/*.yaml.

These tests check the model against numbers computed in Excel by someone else.
They also pin the impact of the errors found in those models.
"""

from pathlib import Path

import pytest
import yaml

from src.model.dcf import value
from src.model.schema import Assumptions

CASES = Path(__file__).parent.parent / "evals" / "cases"


def load(name):
    case = yaml.safe_load((CASES / f"{name}.yaml").read_text(encoding="utf-8"))
    return case, value(Assumptions.model_validate(case["assumptions"]))


def test_amzn_p1_reproduces_reference_exactly():
    case, r = load("amzn_p1_as_built")
    e = case["expected"]
    assert r.value_per_share == pytest.approx(e["value_per_share"], rel=e["tolerance_rel"])
    assert r.enterprise_value == pytest.approx(e["enterprise_value"], rel=e["tolerance_rel"])
    assert r.wacc.wacc_components == pytest.approx(e["wacc_components"], rel=1e-9)
    assert r.wacc.override_used


def test_amzn_p1_error_impacts():
    _, as_built = load("amzn_p1_as_built")
    _, wacc_fixed = load("amzn_p1_wacc_fixed")
    _, all_fixed = load("amzn_p1_all_fixed")
    # the external-link WACC is 4bp too high: small effect
    assert wacc_fixed.value_per_share / as_built.value_per_share - 1 == pytest.approx(0.0071, abs=5e-4)
    # NWC sign error: treating cash uses as sources overstates value by about 48%
    assert all_fixed.value_per_share == pytest.approx(116.00, abs=0.01)
    assert not all_fixed.wacc.override_used


def test_aws_p3_gordon_leg_matches_reference():
    case, r = load("aws_p3_as_built")
    e = case["expected"]
    assert r.wacc.wacc == pytest.approx(e["wacc"], rel=1e-9)
    assert r.pv_explicit + r.terminal.pv_gordon == pytest.approx(e["reference_ev_gordon_only"], rel=1e-9)


def test_aws_p3_exit_leg_differs_only_by_discount_timing():
    case, r = load("aws_p3_as_built")
    e = case["expected"]
    w, wg = r.wacc.wacc, case["assumptions"]["terminal"]["weight_gordon"]
    ref_mid = e["reference_pv_exit_tv_mid_year"]
    assert r.terminal.pv_exit == pytest.approx(ref_mid * (1 + w) ** -0.5, rel=1e-9)
    expected_ev = e["reference_ev_blend"] + (1 - wg) * ref_mid * ((1 + w) ** -0.5 - 1)
    assert r.enterprise_value == pytest.approx(expected_ev, rel=1e-9)


def test_mrno_v3_matches_live_model():
    """User's MRNO model: equal to the workbook once the stale hard-coded FCFF is replaced."""
    case, r = load("mrno_v3")
    e = case["expected"]
    assert r.wacc.wacc == pytest.approx(e["wacc"], rel=1e-9)
    assert r.enterprise_value == pytest.approx(e["enterprise_value"], rel=1e-9)
    assert r.value_per_share == pytest.approx(e["value_per_share"], rel=1e-9)
    # the stale cells cost 2,501 of EV in the workbook
    assert e["enterprise_value"] - e["reference_ev"] == pytest.approx(2501.3, abs=0.1)
