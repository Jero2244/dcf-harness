"""src.beta: one window and frequency for every peer; validate.py checks peers against it."""

import json
import random
from datetime import date, timedelta

import pytest

from src.beta import WINDOW_WEEKS, compute, main, read_prices, week_end, weekly_closes
from src.validate import validate
from src.model.schema import Assumptions
from tests.test_dcf import base_case, peer, peers_beta

AS_OF = date(2026, 6, 19)            # a Friday


def series(true_beta, noise, seed, days=900, zero_every=0):
    """Daily bench and peer prices with peer weekly return = true_beta x bench + noise."""
    rng = random.Random(seed)
    start = AS_OF - timedelta(days=days)
    bench, peer_p = {}, {}
    b, p = 100.0, 50.0
    d = start
    while d <= AS_OF + timedelta(days=30):          # 30 days past as_of must be dropped
        if d.weekday() < 5:
            if d.weekday() == 4:                     # move once a week, on Friday
                rb = rng.gauss(0.002, 0.02)
                b *= 1 + rb
                n = len(peer_p)
                if not (zero_every and (n // 5) % zero_every == 0):
                    p *= 1 + true_beta * rb + rng.gauss(0, noise)
            bench[d], peer_p[d] = b, p
        d += timedelta(days=1)
    return bench, peer_p


def test_week_end_is_friday():
    assert week_end(date(2026, 6, 15)) == date(2026, 6, 19)   # Monday
    assert week_end(date(2026, 6, 19)) == date(2026, 6, 19)   # Friday
    assert week_end(date(2026, 6, 20)) == date(2026, 6, 26)   # Saturday -> next week


def test_weekly_close_is_last_price_on_or_before_as_of():
    px = {date(2026, 6, 15): 1.0, date(2026, 6, 17): 2.0, date(2026, 6, 19): 3.0}
    assert weekly_closes(px, date(2026, 6, 18)) == {date(2026, 6, 19): 2.0}


def test_recovers_beta_with_noise_free_data():
    bench, p = series(1.3, 0.0, seed=1)
    out = compute({"IDX": bench, "P": p}, [("P", "IDX")], AS_OF)
    m = out["peers"]["P"]
    assert m["beta"] == pytest.approx(1.3, abs=1e-6)
    assert m["r2"] == pytest.approx(1.0)
    assert m["n_obs"] == WINDOW_WEEKS
    assert m["flags"] == []
    assert out["meta"]["window_end"] == AS_OF.isoformat()


def test_prices_after_as_of_do_not_change_the_beta():
    bench, p = series(0.8, 0.01, seed=2)
    full = compute({"IDX": bench, "P": p}, [("P", "IDX")], AS_OF)["peers"]["P"]
    cut = {d: v for d, v in p.items() if d <= AS_OF}
    cutb = {d: v for d, v in bench.items() if d <= AS_OF}
    assert compute({"IDX": cutb, "P": cut}, [("P", "IDX")], AS_OF)["peers"]["P"] == full


def test_each_peer_keeps_its_own_benchmark():
    b1, p1 = series(1.0, 0.0, seed=3)
    b2, p2 = series(0.5, 0.0, seed=4)
    out = compute({"IDX1": b1, "IDX2": b2, "P1": p1, "P2": p2},
                  [("P1", "IDX1"), ("P2", "IDX2")], AS_OF)
    assert out["peers"]["P1"]["benchmark"] == "IDX1"
    assert out["peers"]["P2"]["beta"] == pytest.approx(0.5, abs=1e-6)


def test_quality_flags():
    bench, p = series(1.0, 0.0, seed=5, days=300)               # under a year of prices
    assert "short_history" in compute({"I": bench, "P": p}, [("P", "I")], AS_OF)["peers"]["P"]["flags"]
    bench, p = series(1.0, 0.0, seed=6, zero_every=3)           # a third of weeks unchanged
    assert "thin_trading" in compute({"I": bench, "P": p}, [("P", "I")], AS_OF)["peers"]["P"]["flags"]
    bench, p = series(0.2, 0.08, seed=7)                        # mostly idiosyncratic
    assert "low_r2" in compute({"I": bench, "P": p}, [("P", "I")], AS_OF)["peers"]["P"]["flags"]


def test_missing_series_is_named():
    with pytest.raises(ValueError, match="'NOPE'"):
        compute({"I": {AS_OF: 1.0}}, [("NOPE", "I")], AS_OF)


def test_cli_reads_csv_with_title_rows(tmp_path):
    bench, p = series(1.1, 0.0, seed=8)
    rows = ["Price History export,,", ",,", "Date,IDX,P"]
    rows += [f"{d.isoformat()},{bench[d]},{p[d]}" for d in sorted(bench)]
    f = tmp_path / "prices.csv"
    f.write_text("\n".join(rows), encoding="utf-8")
    assert set(read_prices(f)) == {"IDX", "P"}
    out = tmp_path / "betas.json"
    assert main([str(f), "--as-of", AS_OF.isoformat(), "--pair", "P=IDX", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["peers"]["P"]["beta"] == pytest.approx(1.1, abs=1e-6)


# ---------------------------------------------------------------- validate.py


def _case(betas):
    d = base_case(g=0.02, tg=0.02)
    ps = []
    for t, b in betas.items():
        x = peer(f"Company {t}", b)
        x["ticker"] = t
        ps.append(x)
    d["wacc"]["beta"] = peers_beta(*ps)
    return d


def _betas_json(root, as_of, peers, flags=()):
    root.joinpath("betas.json").write_text(json.dumps({
        "meta": {"as_of": as_of},
        "peers": {t: {"benchmark": "IDX", "beta": b, "se": 0.1, "r2": 0.4, "n_obs": 104,
                      "n_expected": 104, "zero_return_share": 0.0, "flags": list(flags)}
                  for t, b in peers.items()}}), encoding="utf-8")


def _checks(d, root):
    rep = validate(Assumptions.model_validate(d), None, root)
    return {f.check for f in rep.errors} | {f.check for f in rep.warnings}, rep


def test_no_betas_json_warns(tmp_path):
    c, _ = _checks(_case({"A": 1.0, "B": 0.9, "C": 1.1}), tmp_path)
    assert "beta_not_measured" in c


def test_matching_betas_are_quiet(tmp_path):
    d = _case({"A": 1.0, "B": 0.9, "C": 1.1})
    _betas_json(tmp_path, str(d["meta"]["as_of"]), {"A": 1.0012, "B": 0.9, "C": 1.1})
    c, _ = _checks(d, tmp_path)
    assert not {x for x in c if x.startswith("beta_")}


def test_typed_beta_that_differs_is_error(tmp_path):
    d = _case({"A": 1.2, "B": 0.9, "C": 1.1})
    _betas_json(tmp_path, str(d["meta"]["as_of"]), {"A": 1.0, "B": 0.9, "C": 1.1})
    c, rep = _checks(d, tmp_path)
    assert "beta_peer_mismatch" in {f.check for f in rep.errors}


def test_unmeasured_peer_and_flags_warn(tmp_path):
    d = _case({"A": 1.0, "B": 0.9, "C": 1.1})
    _betas_json(tmp_path, str(d["meta"]["as_of"]), {"A": 1.0, "B": 0.9}, flags=["thin_trading"])
    c, _ = _checks(d, tmp_path)
    assert {"beta_peer_not_measured", "beta_peer_thin_trading"} <= c


def test_betas_after_as_of_is_error(tmp_path):
    d = _case({"A": 1.0, "B": 0.9, "C": 1.1})
    later = (date.fromisoformat(str(d["meta"]["as_of"])) + timedelta(days=7)).isoformat()
    _betas_json(tmp_path, later, {"A": 1.0, "B": 0.9, "C": 1.1})
    _, rep = _checks(d, tmp_path)
    assert "beta_after_as_of" in {f.check for f in rep.errors}
