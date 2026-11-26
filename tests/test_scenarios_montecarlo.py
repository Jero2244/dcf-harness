"""Scenarios and Monte Carlo: schema guards, closed forms, refusals, report placeholders."""

import json
from copy import deepcopy

import numpy as np
import pytest
from pydantic import ValidationError

from src.model.schema import Assumptions, Distribution
from src.montecarlo import inverse_cdf, main as mc_main, sample, simulate
from src.report import main as report_main
from src.run import run
from src.scenarios import analyse, main as sc_main
from src.validate import validate
from tests.test_dcf import base_case
from tests.test_report_run import _company

WHY = {"source": "judgment:test", "rationale": "test input for scenario and MC tests"}


def scen(name, p, *changes):
    return {"name": name, "probability": p, **WHY,
            "changes": [{"path": c[0], "op": c[1], "value": c[2]} for c in changes]}


def var(name, path, op, **dist):
    return {"name": name, "path": path, "op": op, "dist": dist, **WHY}


def with_(d=None, scenarios=None, uncertainty=None):
    d = deepcopy(d or base_case())
    if scenarios is not None:
        d["scenarios"] = scenarios
    if uncertainty is not None:
        d["uncertainty"] = uncertainty
    return d


def mc(variables, draws=5000, seed=7, **kw):
    return {"draws": draws, "seed": seed, "variables": variables, **kw}


# ---------------------------------------------------------------- schema

@pytest.mark.parametrize("scenarios,match", [
    ([scen("a", 0.5), scen("b", 0.4)], "sum to"),
    ([scen("a", 0.5), scen("a", 0.5)], "unique"),
    ([scen("a", 1.0, ("meta.horizon_years", "set", 3))], "path is"),
    ([scen("a", 1.0, ("forecast.ebit.method.values", "set", 1))], "not in the assumptions"),
    ([scen("a", 1.0, ("forecast.ebit.margin.values", "set", [0.1, 0.2]))], "2 values given"),
    ([scen("a", 1.0, ("forecast.ebit.margin.values", "add", [0.1] * 5))], "only with op 'set'"),
    ([scen("a", 1.0, ("bridge.minorities.value", "add", 1.0))], "not in the assumptions"),
])
def test_scenario_schema_guards(scenarios, match):
    with pytest.raises(ValidationError, match=match):
        Assumptions.model_validate(with_(scenarios=scenarios))


@pytest.mark.parametrize("dist,match", [
    ({"type": "triangular", "low": 0.0, "mode": -1.0, "high": 1.0}, "low <= mode"),
    ({"type": "normal", "mean": 0.0, "sd": 0.0}, "sd must be"),
    ({"type": "normal", "mean": 0.0, "sd": 1.0, "mode": 0.0}, "does not take"),
    ({"type": "normal", "mean": 2.0, "sd": 1.0, "high": 1.0}, "inside"),
    ({"type": "uniform", "low": 1.0}, "needs"),
])
def test_distribution_guards(dist, match):
    with pytest.raises(ValidationError, match=match):
        Distribution.model_validate(dist)


def test_uncertainty_schema_guards():
    m = var("m", "forecast.ebit.margin.values", "add", type="uniform", low=-0.01, high=0.01)
    g = var("g", "forecast.revenue.growth.values", "add", type="uniform", low=-0.01, high=0.01)
    t = var("t", "forecast.tax_rate.values", "add", type="uniform", low=-0.01, high=0.01)
    corr = lambda a, b, r: {"a": a, "b": b, "rho": r, **WHY}  # noqa: E731
    bad = [
        (mc([m, t], correlations=[corr("m", "g", 0.9), corr("g", "t", 0.9),
                                  corr("m", "t", -0.9)]), "names must be"),
        (mc([m, g, t], correlations=[corr("m", "g", 0.9), corr("g", "t", 0.9),
                                     corr("m", "t", -0.9)]), "positive definite"),
        (mc([m, dict(m, name="m2")]), "same path"),
        (mc([var("r", "wacc", "add", type="uniform", low=-0.01, high=0.01),
             var("b", "wacc.beta.value", "add", type="uniform", low=-0.1, high=0.1)]), "both"),
        (mc([m], use_scenarios=True), "needs scenarios"),
        (mc([m], draws=10), "greater than or equal"),
    ]
    for u, match in bad:
        with pytest.raises(ValidationError, match=match):
            Assumptions.model_validate(with_(uncertainty=u))


def test_validator_checks_scenario_sources():
    s = scen("a", 1.0)
    s["source"] = "derived:not_in_history"
    rep = validate(Assumptions.model_validate(with_(scenarios=[s])), history={})
    assert any(e.check == "unresolved_source" and "scenarios[0]" in e.path for e in rep.errors)


# ---------------------------------------------------------------- scenarios

def test_scenarios_closed_forms_and_weights():
    # base: FCFF 150 forever, r = 10% -> EV 1500, 1 share
    a = Assumptions.model_validate(with_(scenarios=[
        scen("as_is", 0.5),
        scen("margin_up", 0.3, ("forecast.ebit.margin.values", "add", 0.02)),
        scen("rate_up", 0.2, ("wacc", "add", 0.02)),
    ]))
    out = analyse(a)
    assert not out["problems"]
    v = {r["name"]: r["value_per_share"] for r in out["scenarios"]}
    assert v["as_is"] == pytest.approx(1500)
    assert v["margin_up"] == pytest.approx(1000 * 0.22 * 0.75 / 0.10)
    assert v["rate_up"] == pytest.approx(150 / 0.12)
    assert out["weighted_value_per_share"] == pytest.approx(
        0.5 * 1500 + 0.3 * 1650 + 0.2 * 1250)
    assert out["prob_per_share_positive"] == pytest.approx(1.0)


def test_scenario_scale_and_set_ops():
    a = Assumptions.model_validate(with_(scenarios=[
        scen("s", 0.5, ("forecast.ebit.margin.values", "scale", 0.5)),
        scen("t", 0.5, ("wacc", "set", 0.08), ("bridge.debt.value", "set", 100.0)),
    ]))
    v = {r["name"]: r["value_per_share"] for r in analyse(a)["scenarios"]}
    assert v["s"] == pytest.approx(75 / 0.10)
    assert v["t"] == pytest.approx(150 / 0.08 - 100)


def test_invalid_scenario_refuses_command(tmp_path):
    # terminal capex below D&A is a validator error: the scenario is not a valid model
    d = with_(base_case(g=0.02, tg=0.02), scenarios=[
        scen("ok", 0.5), scen("bad", 0.5, ("forecast.capex.pct.values", "set", [0.02] * 5))])
    root = _company(tmp_path, d)
    assert run(root) == 0
    assert sc_main(str(root)) == 1
    rid = (root / "runs" / "LATEST").read_text().strip()
    assert not (root / "runs" / rid / "scenarios.json").exists()


# ---------------------------------------------------------------- Monte Carlo: sampling

def test_inverse_cdf_closed_forms():
    u = np.array([0.0001, 0.25, 0.5, 0.75, 0.9999])
    uni = Distribution(type="uniform", low=-1.0, high=3.0)
    assert inverse_cdf(uni, u) == pytest.approx(-1 + 4 * u)
    tri = Distribution(type="triangular", low=0.0, mode=1.0, high=2.0)
    assert inverse_cdf(tri, np.array([0.125, 0.5, 0.875])) == pytest.approx([0.5, 1.0, 1.5])
    nor = Distribution(type="normal", mean=1.0, sd=2.0)
    assert inverse_cdf(nor, np.array([0.5, 0.8413447460685429])) == pytest.approx([1.0, 3.0])
    trunc = Distribution(type="normal", mean=0.0, sd=1.0, low=-0.5, high=0.5)
    x = inverse_cdf(trunc, u)
    assert x.min() >= -0.5 and x.max() <= 0.5 and x[2] == pytest.approx(0.0)


def test_copula_correlation_and_determinism():
    u = Assumptions.model_validate(with_(uncertainty=mc(
        [var("a", "forecast.ebit.margin.values", "add", type="normal", mean=0.0, sd=0.01),
         var("b", "forecast.tax_rate.values", "add", type="normal", mean=0.0, sd=0.01)],
        draws=20000, correlations=[{"a": "a", "b": "b", "rho": 0.6, **WHY}]))).uncertainty
    x = sample(u, np.random.default_rng(1))
    assert np.corrcoef(x.T)[0, 1] == pytest.approx(0.6, abs=0.02)
    assert np.array_equal(x, sample(u, np.random.default_rng(1)))


# ---------------------------------------------------------------- Monte Carlo: simulation

def test_linear_case_mean_and_sd():
    # per share = 1000 x (0.20 + x) x 0.75 / 0.10 with x ~ U(-0.02, 0.02): linear in x
    a = Assumptions.model_validate(with_(uncertainty=mc(
        [var("m", "forecast.ebit.margin.values", "add", type="uniform", low=-0.02, high=0.02)])))
    out = simulate(a)
    s = out["value_per_share"]
    assert out["rejected"] == 0
    assert s["mean"] == pytest.approx(1500, abs=4 * s["se_mean"])
    assert s["sd"] == pytest.approx(7500 * 0.04 / 12 ** 0.5, rel=0.03)
    assert s["p5"] < s["p50"] < s["p95"]
    assert out["drivers"][0]["spearman_per_share"] == pytest.approx(1.0)
    assert sum(out["histogram_per_share"]["counts"]) == out["accepted"]
    assert simulate(a)["value_per_share"] == s                    # fixed seed


def test_rate_draw_lowers_value_on_average():
    # value is convex in the rate: mean value > value at the mean rate (Jensen)
    a = Assumptions.model_validate(with_(uncertainty=mc(
        [var("r", "wacc", "add", type="normal", mean=0.0, sd=0.01, low=-0.03, high=0.03)])))
    out = simulate(a)
    assert out["mean_minus_base_per_share"] > 0
    assert out["drivers"][0]["spearman_per_share"] == pytest.approx(-1.0)


def test_scenario_mixture_frequencies():
    a = Assumptions.model_validate(with_(
        scenarios=[scen("as_is", 0.7), scen("rate_up", 0.3, ("wacc", "add", 0.02))],
        uncertainty=mc([var("m", "forecast.ebit.margin.values", "add",
                            type="uniform", low=-0.001, high=0.001)],
                       draws=10000, use_scenarios=True,
                       market_price={"value": 1400.0, **WHY})))
    out = simulate(a)
    by = {r["name"]: r for r in out["by_scenario"]}
    assert by["rate_up"]["draws"] / 10000 == pytest.approx(0.3, abs=0.015)
    assert by["as_is"]["mean_per_share"] == pytest.approx(1500, rel=0.002)
    assert by["rate_up"]["mean_per_share"] == pytest.approx(1250, rel=0.002)
    assert out["prob_above_market_price"] == pytest.approx(0.7, abs=0.015)


def test_too_many_rejected_draws_refuses(tmp_path):
    # WACC 10%, g 2%: a rate shift below -8pp (about 9% of draws at sd 6pp) gives WACC <= g
    d = with_(base_case(g=0.02, tg=0.02), uncertainty=mc(
        [var("r", "wacc", "add", type="normal", mean=0.0, sd=0.06)], draws=1000))
    root = _company(tmp_path, d)
    assert run(root) == 0
    assert mc_main(str(root)) == 1
    rid = (root / "runs" / "LATEST").read_text().strip()
    assert not (root / "runs" / rid / "montecarlo.json").exists()
    out = simulate(Assumptions.model_validate(d))
    assert 0.06 < out["rejected_share"] < 0.12
    assert "terminal growth" in out["rejected_reasons"][0]["reason"]


def test_commands_write_files_and_report_uses_them(tmp_path):
    d = with_(base_case(g=0.02, tg=0.02),
              scenarios=[scen("as_is", 0.6),
                         scen("weak", 0.4, ("forecast.ebit.margin.values", "add", -0.02))],
              uncertainty=mc([var("m", "forecast.ebit.margin.values", "add",
                                  type="triangular", low=-0.02, mode=0.0, high=0.02)],
                             draws=1000, use_scenarios=True))
    root = _company(tmp_path, d)
    assert run(root) == 0
    assert sc_main(str(root)) == 0
    assert mc_main(str(root)) == 0
    rid = (root / "runs" / "LATEST").read_text().strip()
    sc = json.loads((root / "runs" / rid / "scenarios.json").read_text())
    m = json.loads((root / "runs" / rid / "montecarlo.json").read_text())
    assert sc["run_id"] == m["run_id"] == rid
    (root / "report.template.md").write_text(
        "Weighted {{scenarios.weighted_value_per_share|money}}; "
        "P10 {{montecarlo.value_per_share.p10|money}}; "
        "P(positive) {{montecarlo.prob_per_share_positive|pct}}.", encoding="utf-8")
    assert report_main(str(root)) == 0
    text = (root / "report.md").read_text()
    assert f"{sc['weighted_value_per_share']:,.1f}" in text
    assert f"{m['value_per_share']['p10']:,.1f}" in text


def test_commands_refuse_without_sections(tmp_path):
    root = _company(tmp_path, base_case(g=0.02, tg=0.02))
    assert run(root) == 0
    assert sc_main(str(root)) == 1
    assert mc_main(str(root)) == 1
