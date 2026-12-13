"""Valuation: DCF, multiples and the bridge from enterprise value to price per share.

The DCF follows the seller adviser's stated method so it can be checked
against the proxy: unlevered free cash flows for 2025-2029, mid-year
discounting to 31 December 2024, Gordon-growth terminal value on the final
year's cash flow discounted from the end of 2029.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pevc import case_dnb as case


@dataclass(frozen=True)
class Bridge:
    """Claims ranking ahead of common equity."""

    net_debt: float = case.BRIDGE["net_debt"]
    nci: float = case.BRIDGE["non_controlling_interest"]
    pension: float = case.BRIDGE["pension_after_tax"]
    ar_securitization: float = case.BRIDGE["ar_securitization"]
    shares: float = case.ASSUMPTIONS["diluted_shares"]

    @property
    def deductions(self) -> float:
        return self.net_debt + self.nci + self.pension + self.ar_securitization

    def per_share(self, enterprise_value: float) -> float:
        return (enterprise_value - self.deductions) / self.shares

    def enterprise_value(self, price: float) -> float:
        return price * self.shares + self.deductions


def wacc(rf: float, beta: float, erp: float, cost_of_debt: float, tax: float,
         debt_weight: float) -> float:
    """Weighted average cost of capital with CAPM cost of equity."""
    ke = rf + beta * erp
    return (1 - debt_weight) * ke + debt_weight * cost_of_debt * (1 - tax)


def dcf_ev(ufcf: list[float], rate: float, growth: float, mid_year: bool = True) -> dict:
    """Enterprise value from explicit cash flows plus a Gordon terminal value."""
    if rate <= growth:
        raise ValueError("discount rate must exceed terminal growth")
    cf = np.asarray(ufcf, dtype=float)
    t = np.arange(1, len(cf) + 1) - (0.5 if mid_year else 0.0)
    pv_explicit = float(np.sum(cf / (1 + rate) ** t))
    tv = cf[-1] * (1 + growth) / (rate - growth)
    pv_tv = tv / (1 + rate) ** len(cf)
    ev = pv_explicit + pv_tv
    return {"ev": ev, "pv_explicit": pv_explicit, "terminal_value": tv, "pv_terminal": pv_tv,
            "tv_share": pv_tv / ev, "implied_exit_multiple": None}


def dcf_grid(ufcf: list[float], rates: list[float], growths: list[float],
             bridge: Bridge | None = None) -> pd.DataFrame:
    """Price per share for each discount rate (rows) and terminal growth (columns)."""
    bridge = bridge or Bridge()
    data = {g: [bridge.per_share(dcf_ev(ufcf, r, g)["ev"]) for r in rates] for g in growths}
    out = pd.DataFrame(data, index=rates)
    out.index.name, out.columns.name = "wacc", "growth"
    return out


def multiple_range(ebitda: float, low: float, high: float,
                   bridge: Bridge | None = None) -> tuple[float, float]:
    """Price per share implied by a range of EV/EBITDA multiples."""
    bridge = bridge or Bridge()
    return bridge.per_share(low * ebitda), bridge.per_share(high * ebitda)


def deal_multiples(price: float = case.DEAL["offer_price"], bridge: Bridge | None = None) -> dict:
    """Headline multiples paid at a given price."""
    bridge = bridge or Bridge()
    ev = bridge.enterprise_value(price)
    e = case.PROJECTIONS["March"]["adj_ebitda"]
    return {"enterprise_value": ev,
            "ev_ltm_ebitda": ev / case.LTM_ADJ_EBITDA_2024,
            "ev_2025_ebitda": ev / e[0],
            "ev_2026_ebitda": ev / e[1],
            "premium_unaffected": price / case.DEAL["unaffected_price"] - 1,
            "discount_to_52w_high": price / case.DEAL["week52_high"] - 1}
