from dataclasses import replace

import numpy as np
import pytest

from pevc import case_dnb as case
from pevc.lbo import LBOInputs, max_price, monte_carlo, required_exit_multiple, run, with_case
from pevc.valuation import Bridge, dcf_ev, dcf_grid, deal_multiples, multiple_range, wacc
from pevc.vc import funnel, prob_fund_multiple, vc_method, waterfall

# ---------- valuation reproduces the seller adviser's published ranges ----------


@pytest.mark.parametrize("ebitda,lo,hi,expected", [
    (case.PROJECTIONS["March"]["adj_ebitda"][0], 7.4, 9.0, case.BOFA["trading_comps"]["per_share_2025"]),
    (case.PROJECTIONS["March"]["adj_ebitda"][1], 7.2, 8.5, case.BOFA["trading_comps"]["per_share_2026"]),
    (case.LTM_ADJ_EBITDA_2024, 7.0, 9.5, case.BOFA["precedents"]["per_share"]),
])
def test_multiples_match_bofa_within_5_cents(ebitda, lo, hi, expected):
    got = multiple_range(ebitda, lo, hi)
    assert got[0] == pytest.approx(expected[0], abs=0.05)
    assert got[1] == pytest.approx(expected[1], abs=0.05)


def test_headline_values_match_announcement():
    m = deal_multiples()
    assert m["enterprise_value"] == pytest.approx(case.DEAL["transaction_value"], rel=0.01)
    assert 9.15 * case.ASSUMPTIONS["diluted_shares"] == pytest.approx(case.DEAL["equity_value"], rel=0.001)
    assert m["premium_unaffected"] == pytest.approx(0.048, abs=0.001)


def test_dcf_mechanics():
    out = dcf_ev([100.0] * 5, 0.10, 0.0, mid_year=False)
    annuity = sum(100 / 1.1 ** t for t in range(1, 6))
    assert out["pv_explicit"] == pytest.approx(annuity)
    assert out["terminal_value"] == pytest.approx(1000.0)
    grid = dcf_grid(case.PROJECTIONS["March"]["ufcf"], [0.095, 0.115], [0.02, 0.025])
    assert grid.loc[0.095, 0.025] > grid.loc[0.115, 0.02]   # lower rate, higher growth: higher value
    with pytest.raises(ValueError):
        dcf_ev([1.0], 0.02, 0.03)


def test_wacc_formula():
    assert wacc(0.04, 1.0, 0.05, 0.08, 0.25, 0.5) == pytest.approx(0.5 * 0.09 + 0.5 * 0.06)


def test_bridge_round_trip():
    b = Bridge()
    assert b.per_share(b.enterprise_value(9.15)) == pytest.approx(9.15)

# ---------- LBO ----------


def test_sources_equal_uses():
    i = LBOInputs()
    assert sum(i.sources.values()) == pytest.approx(sum(i.uses.values()))


def test_value_creation_bridge_sums_to_equity_gain():
    r = run(LBOInputs(exit_multiple=9.5))
    assert sum(r["bridge"].values()) == pytest.approx(r["exit_equity"] - r["sponsor_equity"])


def test_debt_schedule_identities():
    i = LBOInputs()
    s = run(i)["schedule"]
    repaid = s["mandatory_amortization"] + s["cash_sweep"]
    assert np.allclose(s["opening_term_loan"] - repaid, s["closing_term_loan"])
    assert (s["closing_term_loan"] >= 0).all() and (s["cash"] >= i.min_cash - 1e-9).all()
    assert s["interest"].iloc[0] == pytest.approx(i.term_loan * (i.sofr[0] + i.spread))


def test_max_price_delivers_target_irr():
    i = LBOInputs()
    p = max_price(i, 0.20)
    base_exit = run(i)["exit_multiple"]
    assert run(replace(i, price=p, exit_multiple=base_exit))["irr"] == pytest.approx(0.20, abs=1e-9)
    assert p < case.DEAL["offer_price"]


def test_required_exit_multiple():
    i = LBOInputs()
    m = required_exit_multiple(i, 0.20)
    assert run(replace(i, exit_multiple=m))["irr"] == pytest.approx(0.20, abs=1e-6)


def test_cases_rank_as_expected():
    i = LBOInputs()
    irr = {c: run(with_case(i, c))["irr"] for c in ["September", "March", "Downside"]}
    assert irr["September"] > irr["March"] > irr["Downside"]


def test_revolver_covers_cash_shortfall():
    i = replace(LBOInputs(), ufcf=(100.0, 100.0, 100.0, 100.0, 100.0))
    s = run(i)["schedule"]
    assert s["revolver"].iloc[-1] > 0
    assert (s["cash"] >= i.min_cash - 1e-9).all()


def test_monte_carlo_is_reproducible_and_centred():
    a = monte_carlo(LBOInputs(), n=400, seed=1)
    b = monte_carlo(LBOInputs(), n=400, seed=1)
    assert a["irr"].equals(b["irr"])
    assert a["irr"].median() == pytest.approx(run(LBOInputs())["irr"], abs=0.03)

# ---------- VC ----------


def test_funnel_and_vc_method():
    f = funnel(2000)
    assert f["companies"].is_monotonic_decreasing
    out = vc_method(exit_value=500, target_multiple=10, investment=5, future_dilution=0.4)
    assert out["post_money"] == pytest.approx(30.0)
    assert out["ownership_exit"] * 500 == pytest.approx(10 * 5)


def test_waterfall_preference_and_conversion():
    ev = np.array([10.0, 200.0])
    non = waterfall(ev, invested=20, ownership=0.25)
    assert non["investor"].tolist() == [10.0, 50.0]          # takes all below pref, converts above
    part = waterfall(ev, invested=20, ownership=0.25, participating=True)
    assert part.loc[200.0, "investor"] == pytest.approx(20 + 0.25 * 180)
    assert (part["investor"] >= non["investor"]).all()


def test_power_law_diversification_reduces_loss_probability():
    p = prob_fund_multiple(1.0, sizes=(5, 50), n_funds=4000)
    assert p[50] > p[5]
