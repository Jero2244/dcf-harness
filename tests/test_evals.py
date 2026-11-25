"""Eval tooling: divergence attribution, answer key, escalation, leakage scan."""

import copy
from pathlib import Path

import pytest
import yaml

from evals.divergence import compare, grades_template, to_markdown, to_units
from evals.prepare_workspace import leak_tokens, scan
from evals.score import answer_key, escalation
from tests.test_dcf import base_case, ser, sv


def by_id(res):
    return {c.id: c for c in res["components"]}


def test_identical_models_have_no_differences():
    d = base_case(g=0.02, tg=0.02)
    res = compare(d, copy.deepcopy(d))
    assert res["components"] == []
    assert res["ev_interaction"] == pytest.approx(0.0, abs=1e-6)


def test_single_component_explains_whole_gap():
    ref = base_case(g=0.02, tg=0.02)
    agent = copy.deepcopy(ref)
    agent["wacc"]["risk_free"] = sv(0.12)
    res = compare(ref, agent)
    c = by_id(res)["wacc"]
    assert c.material
    assert c.delta_ev == pytest.approx(res["agent"]["enterprise_value"] - res["reference"]["enterprise_value"])
    assert res["ev_interaction"] == pytest.approx(0.0, abs=1e-6)
    assert c.fields[0]["path"] == "wacc.risk_free"


def test_method_change_and_reason_are_reported():
    ref = base_case(g=0.02, tg=0.02)
    agent = copy.deepcopy(ref)
    agent["forecast"]["nwc"] = {"method": "change_pct_revenue", "pct": {
        "values": [0.01] * 5, "source": "judgment:agent",
        "rationale": "NWC grows with sales as in peers"}}
    c = by_id(compare(ref, agent))["nwc"]
    assert c.method_change == "nwc: none -> change_pct_revenue"
    assert any(f["agent_rationale"] == "NWC grows with sales as in peers" for f in c.fields)


def test_bridge_items_are_linear():
    ref = base_case(g=0.02, tg=0.02)
    agent = copy.deepcopy(ref)
    agent["bridge"]["cash"] = sv(200.0)
    c = by_id(compare(ref, agent))["bridge.cash"]
    assert c.delta_equity == pytest.approx(200.0)
    assert c.material


def test_units_are_normalised():
    ref = base_case(g=0.02, tg=0.02)
    agent = to_units(copy.deepcopy(ref), "units")       # same model, stated in units
    agent["meta"]["units"] = "units"
    res = compare(ref, agent)
    assert res["agent"]["enterprise_value"] == pytest.approx(res["reference"]["enterprise_value"])
    assert [c for c in res["components"] if c.material] == []


def test_horizon_mismatch_uses_one_forecast_block():
    ref = base_case(n=5, g=0.02, tg=0.02)
    agent = base_case(n=8, g=0.02, tg=0.02)
    agent["forecast"]["ebit"]["margin"] = ser([0.25] * 8)
    res = compare(ref, agent)
    assert "forecast" in by_id(res) and not res["same_horizon"]


def test_markdown_and_grades_list_material_items_only():
    ref = base_case(g=0.02, tg=0.02)
    agent = copy.deepcopy(ref)
    agent["wacc"]["risk_free"] = sv(0.12)
    agent["bridge"]["cash"] = sv(0.001)                  # immaterial
    res = compare(ref, agent)
    md = to_markdown(res, "t")
    assert "### D" in md and "Grade" in md
    ids = [g["component"] for g in grades_template(res)["grades"]]
    assert ids == ["WACC"]


def test_answer_key_statuses():
    case = {"answer_key": [
        {"id": "cash", "path": "bridge.cash.value", "accept": [100.0], "tol": 0.03, "note": ""},
        {"id": "nol", "path": "forecast.nol.opening.value", "accept": [5.0], "tol": 0.0, "note": ""},
        {"id": "tax", "path": "forecast.tax_rate.values.-1", "accept": [0.25], "tol": 0.0, "note": ""}]}
    d = base_case()
    d["bridge"]["cash"] = sv(102.0)
    st = {k["id"]: k["status"] for k in answer_key(case, d)}
    assert st == {"cash": "match", "nol": "absent", "tax": "match"}
    d["bridge"]["cash"] = sv(110.0)
    assert answer_key(case, d)[0]["status"] == "mismatch"


def test_escalation_suggestions():
    case = {"key_judgments": [{"id": "debt_value", "question": "?",
                               "patterns": ["(?i)(debt|notes)[^\\n]*(market|book)"]}]}
    assert escalation(case, "Q1. Value the 2031 notes at book or market?")[0]["suggested"] == "raised"
    assert escalation(case, "Nothing here.")[0]["suggested"] == "not found"


def test_leak_scan(tmp_path):
    tokens = leak_tokens({"bridge": {"debt": {"value": 597101.6}}})
    assert "597,101.6" in tokens and "597102" in tokens
    (tmp_path / "skill.md").write_text("debt was 597,102 in v4")
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "filing.txt").write_text("597102")     # raw inputs are exempt
    hits = scan(tmp_path, tokens, [])
    assert hits and all(h.startswith("skill.md") for h in hits)
