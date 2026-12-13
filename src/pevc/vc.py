"""Venture capital: from pipeline to investment decision.

* `funnel`: how many companies must be screened to make a handful of
  investments, given stage conversion rates.
* `vc_method`: maximum pre-money valuation for a target return, after the
  dilution of future rounds.
* `waterfall`: what preferred and common holders receive at each exit value
  under non-participating or participating liquidation preferences.
* `portfolio_simulation`: power-law outcomes, and the probability that a
  fund of N companies returns a target multiple.

Inputs are illustrative assumptions for an early-stage fund, not data on
any real company.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FUNNEL_STAGES = [
    ("Sourced", 1.00), ("First screen", 0.25), ("Partner meeting", 0.30),
    ("Due diligence", 0.40), ("Term sheet", 0.50), ("Investment", 0.80),
]


def funnel(sourced: int = 2_000, stages=FUNNEL_STAGES) -> pd.DataFrame:
    """Companies left at each stage given stage-to-stage conversion rates."""
    n = float(sourced)
    rows = []
    for name, conv in stages:
        n *= conv
        rows.append({"stage": name, "companies": n, "conversion": conv})
    df = pd.DataFrame(rows).set_index("stage")
    df["cumulative_rate"] = df["companies"] / sourced
    return df


def vc_method(exit_value: float, target_multiple: float, investment: float,
              future_dilution: float) -> dict:
    """VC method: post-money today = exit value x retention / target multiple."""
    if not 0 <= future_dilution < 1:
        raise ValueError("future dilution must be in [0, 1)")
    retention = 1 - future_dilution
    post = exit_value * retention / target_multiple
    pre = post - investment
    ownership_now = investment / post
    return {"post_money": post, "pre_money": pre, "ownership_entry": ownership_now,
            "ownership_exit": ownership_now * retention,
            "implied_irr_7y": target_multiple ** (1 / 7) - 1}


def waterfall(exit_values: np.ndarray, invested: float, ownership: float,
              participating: bool = False, multiple: float = 1.0,
              cap: float | None = None) -> pd.DataFrame:
    """Preferred vs common proceeds for a single preferred series.

    Non-participating: the investor takes the greater of its preference or
    its as-converted share. Participating: preference first, then its share
    of the remainder (optionally capped at `cap` times the investment).
    """
    ev = np.asarray(exit_values, dtype=float)
    pref = np.minimum(ev, multiple * invested)
    if participating:
        part = pref + ownership * np.maximum(ev - pref, 0)
        if cap is not None:
            part = np.minimum(part, np.maximum(cap * invested, ownership * ev))
        investor = part
    else:
        investor = np.maximum(pref, ownership * ev)
    return pd.DataFrame({"exit_value": ev, "investor": investor, "common": ev - investor,
                         "investor_multiple": investor / invested}).set_index("exit_value")


def portfolio_simulation(n_companies: int, n_funds: int = 20_000, alpha: float = 1.16,
                         p_zero: float = 0.5, seed: int = 11) -> np.ndarray:
    """Gross fund multiples with power-law outcomes.

    Each investment loses everything with probability `p_zero`; otherwise
    its multiple follows a Pareto with tail index `alpha` (minimum 0.5x).
    Equal cheques; returns one multiple per simulated fund.
    """
    rng = np.random.default_rng(seed)
    alive = rng.random((n_funds, n_companies)) > p_zero
    mult = 0.5 * (1 + rng.pareto(alpha, (n_funds, n_companies)))
    return np.where(alive, mult, 0.0).mean(axis=1)


def prob_fund_multiple(target: float, sizes=(5, 10, 20, 30, 50), **kw) -> pd.Series:
    return pd.Series({n: float((portfolio_simulation(n, **kw) >= target).mean()) for n in sizes},
                     name=f"P(fund >= {target}x)")
