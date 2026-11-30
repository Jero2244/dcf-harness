"""Model correctness: closed forms, properties, methods, schema guards."""

from copy import deepcopy
from datetime import date

import pytest
from pydantic import ValidationError

from src.model import methods
from src.model.dcf import value, year_fraction
from src.model.schema import Assumptions

SRC = {"source": "judgment:test", "rationale": "test input for model unit tests"}


def sv(x):
    return {"value": x, **SRC}


def ser(xs):
    return {"values": list(xs), **SRC}


def peer(name, beta, de=0.0, tax=0.25, ticker=None):
    p = {"name": name, "levered_beta": beta, "debt_to_equity": de, "tax_rate": tax, **SRC}
    return {**p, "ticker": ticker} if ticker else p


def peers_beta(*peers):
    return {"method": "relevered_peers", "peers": list(peers),
            "rationale": "test peer set for model unit tests"}


def base_case(n=5, mid_year=False, stub="none", g=0.0, r_equity=0.10, tg=None):
    """Constant business: revenue 1000, margin 20%, tax 25%, D&A = capex, no NWC.

    FCFF = 1000 x 0.20 x 0.75 = 150 every year. All-equity, WACC = r_equity.
    """
    return {
        "meta": {"ticker": "TEST", "as_of": date(2025, 12, 31), "valuation_date": date(2025, 12, 31),
                 "first_fy_end": date(2026, 12, 31), "horizon_years": n, "currency": "USD",
                 "units": "millions", "inflation_basis": "nominal"},
        "timing": {"mid_year": mid_year, "stub": stub, "day_count": "act/365"},
        "base": {"revenue": sv(1000.0), "nwc": sv(100.0)},
        "forecast": {
            "revenue": {"method": "growth", "growth": ser([g] * n)},
            "ebit": {"method": "margin", "margin": ser([0.20] * n)},
            "tax_rate": ser([0.25] * n),
            "da": {"method": "pct_revenue", "pct": ser([0.05] * n)},
            "capex": {"method": "pct_revenue", "pct": ser([0.05] * n)},
            "nwc": {"method": "none", "rationale": "test business has no working capital"},
        },
        "wacc": {"risk_free": sv(r_equity), "erp": sv(0.05),
                 "beta": peers_beta(peer("Peer A", 0.0, ticker="PA"), peer("Peer B", 0.0, ticker="PB"),
                                    peer("Peer C", 0.0, ticker="PC")),
                 "country_risk": sv(0.0), "cost_of_debt_pretax": sv(0.05),
                 "tax_rate_marginal": sv(0.25), "debt_weight": sv(0.0)},
        "terminal": {"method": "gordon", "growth": sv(g if tg is None else tg),
                     "reinvestment": "carry_forward"},
        "bridge": {"cash": sv(0.0), "debt": sv(0.0), "shares_diluted": sv(1.0)},
    }


def run(d):
    return value(Assumptions.model_validate(d))


# ---------------------------------------------------------------- closed forms

def test_zero_growth_perpetuity_end_year():
    assert run(base_case()).enterprise_value == pytest.approx(150 / 0.10, rel=1e-12)


def test_zero_growth_perpetuity_mid_year():
    ev = run(base_case(mid_year=True)).enterprise_value
    assert ev == pytest.approx(150 / 0.10 * 1.10 ** 0.5, rel=1e-12)


def test_constant_growth_equals_gordon():
    # with growth g, FCFF_1 = 150 x (1+g); EV = FCFF_1 / (r - g), whatever the horizon
    g = 0.03
    for n in (1, 5, 12):
        ev = run(base_case(n=n, g=g)).enterprise_value
        assert ev == pytest.approx(150 * (1 + g) / (0.10 - g), rel=1e-10), n


def test_ronic_equal_wacc_growth_adds_no_value():
    # value-driver formula: TV = NOPAT_{N+1} x (1 - g/RONIC) / (r - g).
    # With RONIC = WACC this collapses to NOPAT_{N+1} / WACC for any g.
    for g in (0.0, 0.02, 0.04):
        d = base_case()
        d["terminal"] = {"method": "gordon", "growth": sv(g), "reinvestment": "ronic",
                         "ronic": sv(0.10)}
        assert run(d).terminal.tv_gordon == pytest.approx(150 * (1 + g) / 0.10, rel=1e-12)


def test_wacc_with_debt():
    d = base_case()
    d["wacc"].update(risk_free=sv(0.04), erp=sv(0.05), beta=sv(1.2), debt_weight=sv(0.3),
                     cost_of_debt_pretax=sv(0.06), tax_rate_marginal=sv(0.25))
    w = run(d).wacc
    assert w.cost_of_equity == pytest.approx(0.10)
    assert w.wacc == pytest.approx(0.7 * 0.10 + 0.3 * 0.045)


def test_beta_relevered_from_peer_median():
    # unlevered: 1.2/(1+0.75x0.5)=0.8727, 0.9/(1+0.7x0.2)=0.7895, 1.0 (no debt) -> median 0.8727
    d = base_case()
    d["wacc"].update(risk_free=sv(0.04), erp=sv(0.05), debt_weight=sv(0.3),
                     tax_rate_marginal=sv(0.30),
                     beta=peers_beta(peer("Peer A", 1.2, 0.5, 0.25), peer("Peer B", 0.9, 0.2, 0.30),
                                     peer("Peer C", 1.0)))
    w = run(d).wacc
    bu = 1.2 / 1.375
    assert w.beta_unlevered == pytest.approx(bu)
    assert w.beta == pytest.approx(bu * (1 + 0.7 * 0.3 / 0.7))
    assert w.cost_of_equity == pytest.approx(0.04 + w.beta * 0.05)


def test_relevered_beta_moves_with_debt_weight():
    # a typed beta stays put when the structure changes; a relevered one follows it
    d = base_case()
    d["wacc"]["beta"] = peers_beta(peer("Peer A", 1.0), peer("Peer B", 1.0), peer("Peer C", 1.0))
    betas = []
    for wd in (0.0, 0.28, 0.4152):
        d["wacc"]["debt_weight"] = sv(wd)
        betas.append(run(d).wacc.beta)
    assert betas[0] == pytest.approx(1.0)                       # all equity: unlevered
    assert betas[0] < betas[1] < betas[2]
    assert betas[2] == pytest.approx(1 + 0.75 * 0.4152 / 0.5848)


def test_beta_even_peer_count_takes_mean_of_middle_two():
    d = base_case()
    d["wacc"]["beta"] = peers_beta(*(peer(n, b) for n, b in
                                     [("Peer A", 0.6), ("Peer B", 0.8), ("Peer C", 1.0), ("Peer D", 1.4)]))
    assert run(d).wacc.beta == pytest.approx(0.9)


def test_beta_peer_bounds():
    d = base_case()
    d["wacc"]["beta"] = peers_beta(peer("Peer A", 1.0, tax=30))
    with pytest.raises(ValidationError):
        Assumptions.model_validate(d)


def test_exit_multiple_discounted_at_year_end():
    d = base_case(mid_year=True)
    d["terminal"] = {"method": "exit_multiple", "metric": "ebitda", "multiple": sv(8.0)}
    r = run(d)
    ebitda = 1000 * 0.25
    assert r.terminal.pv_exit == pytest.approx(8 * ebitda / 1.10 ** 5)


def test_implied_growth_round_trip():
    # gordon TV at g -> implied exit multiple -> back to g
    d = base_case(mid_year=True, g=0.02)
    r1 = run(d)
    d["terminal"] = {"method": "exit_multiple", "metric": "ebitda",
                     "multiple": sv(r1.terminal.implied_exit_multiple_ebitda)}
    assert run(d).terminal.implied_growth == pytest.approx(0.02, abs=1e-10)


def test_bridge():
    d = base_case()
    d["bridge"] = {"cash": sv(100.0), "debt": sv(300.0), "lease_liabilities": sv(50.0),
                   "minorities": sv(20.0), "non_operating_assets": sv(30.0),
                   "other_claims": sv(10.0), "shares_diluted": sv(10.0)}
    r = run(d)
    assert r.equity_value == pytest.approx(1500 + 100 + 30 - 300 - 50 - 20 - 10)
    assert r.value_per_share == pytest.approx(r.equity_value / 10)


# ---------------------------------------------------------------- properties

def test_ev_decreases_with_wacc():
    evs = [run(base_case(g=0.02, r_equity=r)).enterprise_value for r in (0.08, 0.09, 0.10, 0.12)]
    assert evs == sorted(evs, reverse=True)


def test_mid_year_gives_higher_ev():
    assert run(base_case(mid_year=True)).enterprise_value > run(base_case()).enterprise_value


def test_wacc_below_growth_fails():
    with pytest.raises(ValueError, match="WACC"):
        run(base_case(g=0.05, r_equity=0.04))


# ---------------------------------------------------------------- timing

def test_year_fraction_30_360_matches_excel():
    assert year_fraction(date(2024, 8, 30), date(2024, 12, 31), "30/360") == pytest.approx(1 / 3)
    assert year_fraction(date(2024, 10, 31), date(2024, 12, 31), "30/360") == pytest.approx(1 / 6)


def test_stub_prorates_first_year_and_shifts_periods():
    d = base_case(mid_year=True, stub="prorate")
    d["meta"].update(valuation_date=date(2026, 7, 2), as_of=date(2026, 7, 2))
    r = run(d)
    f = r.stub_fraction
    assert r.years[0].fcff_counted == pytest.approx(150 * f)
    assert r.years[0].period == pytest.approx(f / 2)
    assert r.years[1].period == pytest.approx(f + 0.5)


# ---------------------------------------------------------------- methods

def test_registry_lists_methods():
    assert methods.methods_for("nwc") == ["change_pct_revenue", "change_pct_revenue_change",
                                          "level_pct_revenue", "none"]
    assert methods.methods_for("da") == ["pct_capex", "pct_revenue", "ppe_rollforward"]


def test_nwc_level_method():
    d = base_case(n=3, g=0.10, tg=0.02)
    d["forecast"]["nwc"] = {"method": "level_pct_revenue", "pct": ser([0.10, 0.10, 0.12])}
    r = run(d)
    # base NWC 100; revenue 1100, 1210, 1331 -> levels 110, 121, 159.72
    assert [y.delta_nwc for y in r.years] == pytest.approx([10.0, 11.0, 159.72 - 121.0])


def test_nwc_change_methods():
    d = base_case(n=2, g=0.10, tg=0.02)
    d["forecast"]["nwc"] = {"method": "change_pct_revenue_change", "pct": ser([0.2, 0.2])}
    assert [y.delta_nwc for y in run(d).years] == pytest.approx([20.0, 22.0])
    d["forecast"]["nwc"] = {"method": "change_pct_revenue", "pct": ser([0.01, 0.01])}
    assert [y.delta_nwc for y in run(d).years] == pytest.approx([11.0, 12.1])


def test_nwc_increase_reduces_fcff():
    d = base_case(n=1)
    d["forecast"]["nwc"] = {"method": "change_pct_revenue", "pct": ser([0.01])}
    assert run(d).years[0].fcff == pytest.approx(150 - 10)


def test_da_pct_capex():
    d = base_case(n=2)
    d["forecast"]["capex"] = {"method": "pct_revenue", "pct": ser([0.08, 0.08])}
    d["forecast"]["da"] = {"method": "pct_capex", "pct": ser([0.75, 0.75])}
    y = run(d).years[0]
    assert y.da == pytest.approx(60.0)
    # D&A only matters via the tax line here: EBIT is set by margin, so FCFF falls by capex - da
    assert y.fcff == pytest.approx(150 - (80 - 60))


# ---------------------------------------------------------------- schema guards

def test_series_length_must_match_horizon():
    d = base_case(n=5)
    d["forecast"]["tax_rate"] = ser([0.25] * 4)
    with pytest.raises(ValidationError, match="has 4 values"):
        Assumptions.model_validate(d)


def test_percent_entered_instead_of_decimal():
    d = base_case(n=5)
    d["forecast"]["ebit"]["margin"] = ser([20.0] * 5)
    with pytest.raises(ValidationError, match="decimals"):
        Assumptions.model_validate(d)


def test_level_nwc_needs_base():
    d = base_case(n=2)
    d["base"].pop("nwc")
    d["forecast"]["nwc"] = {"method": "level_pct_revenue", "pct": ser([0.1, 0.1])}
    with pytest.raises(ValidationError, match="base.nwc"):
        Assumptions.model_validate(d)


def test_missing_source_rejected():
    d = base_case()
    d["wacc"]["erp"] = {"value": 0.05, "rationale": "no source"}
    with pytest.raises(ValidationError):
        Assumptions.model_validate(d)


def test_unknown_method_rejected():
    d = base_case()
    d["forecast"]["nwc"] = {"method": "vibes", "pct": ser([0.1] * 5)}
    with pytest.raises(ValidationError):
        Assumptions.model_validate(d)


def test_valuation_after_as_of_rejected():
    d = base_case()
    d["meta"]["valuation_date"] = date(2026, 1, 15)
    with pytest.raises(ValidationError, match="after as_of"):
        Assumptions.model_validate(d)


def test_ronic_required_for_ronic_reinvestment():
    d = deepcopy(base_case())
    d["terminal"] = {"method": "gordon", "growth": sv(0.02), "reinvestment": "ronic"}
    with pytest.raises(ValidationError, match="ronic"):
        Assumptions.model_validate(d)


# ---------------------------------------------------------------- D&A: PP&E roll-forward

def rollforward_case(first_year="half"):
    d = base_case(n=3)
    d["base"]["ppe_net"] = sv(1000.0)
    d["base"]["ppe_non_depreciable"] = sv(200.0)      # land
    d["forecast"]["capex"] = {"method": "pct_revenue", "pct": ser([0.10, 0.10, 0.10])}  # 100/yr
    d["forecast"]["da"] = {"method": "ppe_rollforward", "existing_life": sv(10.0),
                           "new_life": sv(5.0), "first_year": first_year}
    return d


def test_ppe_rollforward_vintages():
    r = run(rollforward_case("half"))
    # existing: 800/10 = 80; new: 100/5 = 20 per vintage, half in its first year
    assert [y.da for y in r.years] == pytest.approx([80 + 10, 80 + 20 + 10, 80 + 20 + 20 + 10])
    assert r.years[0].ppe_open == pytest.approx(1000.0)
    assert r.years[0].ppe_close == pytest.approx(1000 + 100 - 90)
    assert r.years[2].ppe_open == pytest.approx(r.years[1].ppe_close)


def test_ppe_rollforward_first_year_rules():
    assert run(rollforward_case("full")).years[0].da == pytest.approx(100.0)
    assert run(rollforward_case("none")).years[0].da == pytest.approx(80.0)


def test_ppe_rollforward_stops_when_fully_depreciated():
    d = rollforward_case("full")
    d["base"]["ppe_non_depreciable"] = sv(0.0)
    d["forecast"]["capex"]["pct"] = ser([0.0, 0.0, 0.0])
    d["forecast"]["da"]["existing_life"] = sv(2.5)          # 400, 400, 200
    assert [y.da for y in run(d).years] == pytest.approx([400.0, 400.0, 200.0])


def test_ppe_rollforward_needs_base_ppe():
    d = rollforward_case()
    d["base"].pop("ppe_net")
    d["base"].pop("ppe_non_depreciable")
    with pytest.raises(ValidationError, match="ppe_net"):
        Assumptions.model_validate(d)


# ---------------------------------------------------------------- tax losses

def loss_case(losses, nol=None):
    d = base_case(n=3)
    d["forecast"]["ebit"]["margin"] = ser([-0.10, 0.05, 0.20])   # EBIT -100, 50, 200
    d["forecast"]["losses"] = losses
    if nol is not None:
        d["forecast"]["nol"] = {"opening": sv(nol)}
    return d


def test_losses_no_shield():
    r = run(loss_case("no_shield"))
    assert [y.tax for y in r.years] == pytest.approx([0.0, 12.5, 50.0])


def test_losses_immediate_credit():
    r = run(loss_case("immediate_credit"))
    assert [y.tax for y in r.years] == pytest.approx([-25.0, 12.5, 50.0])


def test_losses_carryforward():
    r = run(loss_case("carryforward", nol=30.0))
    # NOL 30 -> +100 loss = 130; year 2 uses 50 -> 80; year 3 uses 80 -> 0
    assert [y.nol_closing for y in r.years] == pytest.approx([130.0, 80.0, 0.0])
    assert [y.tax for y in r.years] == pytest.approx([0.0, 0.0, 0.25 * 120])
    # terminal value uses normal tax, not the shielded tax of the last year
    assert r.years[-1].fcff_normal == pytest.approx(r.years[-1].fcff - 0.25 * 80)
    assert r.terminal.pv_nol == 0.0


def test_nol_left_after_horizon_is_valued():
    d = loss_case("carryforward", nol=1000.0)
    r = run(d)
    last = r.years[-1]
    assert last.nol_closing == pytest.approx(1000 + 100 - 50 - 200)
    # EBIT stays 200 (g = 0): 850 is used over 4.25 years of 200
    expected = sum(0.25 * u * 1.10 ** -(last.period + k)
                   for k, u in enumerate([200, 200, 200, 200, 50], start=1))
    assert r.terminal.pv_nol == pytest.approx(expected)
    assert r.enterprise_value == pytest.approx(r.pv_explicit + r.terminal.pv + r.terminal.pv_nol)


def test_usage_limit():
    d = loss_case("carryforward", nol=1000.0)
    d["forecast"]["nol"]["usage_limit"] = 0.8
    r = run(d)
    assert r.years[2].tax == pytest.approx(0.25 * 200 * 0.2)


def test_carryforward_needs_nol():
    with pytest.raises(ValidationError, match="needs forecast.nol"):
        Assumptions.model_validate(loss_case("carryforward"))


def test_ebitda_margin_method_moves_ebit_with_da():
    d = base_case(n=2)
    d["forecast"]["ebit"] = {"method": "ebitda_margin", "margin": ser([0.25, 0.25])}
    r = run(d)
    assert r.years[0].ebit == pytest.approx(250 - 50)          # D&A 5% of 1000
    d["forecast"]["da"]["pct"] = ser([0.08, 0.08])
    r2 = run(d)
    assert r2.years[0].ebit == pytest.approx(250 - 80)
    # higher D&A lowers tax only: FCFF rises by the tax shield 0.25 x 30
    assert r2.years[0].fcff - r.years[0].fcff == pytest.approx(0.25 * 30)


def test_filing_source_formats():
    from src.schemas.common import SOURCE_PATTERN
    for ok in ("filing:20-F_2025.htm p.F-41", "filing:10-K_2025.pdf p.74",
               "filing:20-F_2025.htm p.F-32-F-33", "filing:20-F_2025.htm p.3"):
        assert SOURCE_PATTERN.match(ok), ok
    assert not SOURCE_PATTERN.match("filing:20-F_2025.docx p.3")
