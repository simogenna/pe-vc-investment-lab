"""Leveraged buyout model of the Dun & Bradstreet take-private.

Annual model, entry pro forma on 1 January 2025, exit on 31 December 2029.

Cash flow waterfall each year:
    unlevered FCF (management case, after 22.5% unlevered tax)
  - cash interest on the term loan (SOFR + spread, on the opening balance)
  - revolver commitment fee
  + tax shield on deductible interest (capped at a share of EBITDA, as US
    rules cap net interest deductions)
  = cash flow available for debt service
  - mandatory amortisation (1% a year)
  - cash sweep (a share of the remaining excess cash flow)
  = change in cash

Interest is charged on the opening balance, so the model has no circular
reference and the Excel version computes the same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from pevc import case_dnb as case


@dataclass(frozen=True)
class LBOInputs:
    price: float = case.DEAL["offer_price"]
    shares: float = case.ASSUMPTIONS["diluted_shares"]
    refinanced_debt: float = case.BRIDGE["gross_debt"]
    target_cash: float = case.BRIDGE["cash"]
    other_claims: float = (case.BRIDGE["non_controlling_interest"]
                           + case.BRIDGE["pension_after_tax"]
                           + case.BRIDGE["ar_securitization"])
    ltm_ebitda: float = case.LTM_ADJ_EBITDA_2024
    term_loan: float = case.FINANCING["term_loan"]
    spread: float = case.FINANCING["term_loan_spread"]
    oid: float = 1 - case.FINANCING["term_loan_oid"]
    revolver: float = case.FINANCING["revolver"]
    revolver_fee: float = 0.00375
    sofr: tuple[float, ...] = (case.ASSUMPTIONS["sofr"],) * 5
    amortization: float = case.ASSUMPTIONS["amortization"]
    sweep: float = case.ASSUMPTIONS["cash_sweep"]
    min_cash: float = case.ASSUMPTIONS["min_cash"]
    transaction_costs: float = case.ASSUMPTIONS["transaction_costs"]
    financing_fees: float = case.ASSUMPTIONS["financing_fees"]
    tax_rate: float = case.TAX_RATE_UFCF
    interest_cap: float = 0.30          # deductible interest <= 30% of EBITDA
    exit_multiple: float | None = None  # None = entry multiple (no expansion)
    exit_costs: float = 0.01            # % of exit enterprise value
    ebitda: tuple[float, ...] = tuple(case.PROJECTIONS["March"]["adj_ebitda"])
    ufcf: tuple[float, ...] = tuple(case.PROJECTIONS["March"]["ufcf"])
    years: tuple[int, ...] = tuple(case.YEARS)
    meta: dict = field(default_factory=dict, compare=False)

    # ---- entry
    @property
    def equity_purchase(self) -> float:
        return self.price * self.shares

    @property
    def entry_ev(self) -> float:
        """Enterprise value paid, including the claims that stay in place."""
        return self.equity_purchase + self.refinanced_debt - self.target_cash + self.other_claims

    @property
    def entry_multiple(self) -> float:
        return self.entry_ev / self.ltm_ebitda

    @property
    def oid_cost(self) -> float:
        return self.term_loan * self.oid

    @property
    def uses(self) -> dict[str, float]:
        return {"Equity purchase price": self.equity_purchase,
                "Refinance existing debt": self.refinanced_debt,
                "Transaction costs": self.transaction_costs,
                "Financing fees": self.financing_fees,
                "Original issue discount": self.oid_cost}

    @property
    def sponsor_equity(self) -> float:
        cash_used = self.target_cash - self.min_cash
        return sum(self.uses.values()) - self.term_loan - cash_used

    @property
    def sources(self) -> dict[str, float]:
        return {"Term loan": self.term_loan,
                "Balance sheet cash": self.target_cash - self.min_cash,
                "Sponsor equity": self.sponsor_equity}


def with_case(inputs: LBOInputs, name: str) -> LBOInputs:
    """Switch the operating case: 'March', 'September' or 'Downside'."""
    if name in case.PROJECTIONS:
        p = case.PROJECTIONS[name]
        return replace(inputs, ebitda=tuple(p["adj_ebitda"]), ufcf=tuple(p["ufcf"]))
    if name == "Downside":   # March plan with EBITDA 10% lower, cash flow cut after tax
        p = case.PROJECTIONS["March"]
        e = np.array(p["adj_ebitda"], dtype=float)
        cut = 0.10 * e
        return replace(inputs, ebitda=tuple(e - cut),
                       ufcf=tuple(np.array(p["ufcf"]) - cut * (1 - inputs.tax_rate)))
    raise ValueError(f"unknown case {name}")


def run(inp: LBOInputs) -> dict:
    """Project the debt schedule and compute returns."""
    n = len(inp.years)
    debt = inp.term_loan
    rcf = 0.0
    cash = inp.min_cash
    rows = []
    for i in range(n):
        ebitda, ufcf = inp.ebitda[i], inp.ufcf[i]
        rate = inp.sofr[i] + inp.spread
        interest = debt * rate + rcf * rate
        rcf_fee = (inp.revolver - rcf) * inp.revolver_fee
        deductible = min(interest, inp.interest_cap * ebitda)
        shield = deductible * inp.tax_rate
        cfads = ufcf - interest - rcf_fee + shield
        mandatory = min(debt, inp.amortization * inp.term_loan)
        excess = cfads - mandatory
        # repay revolver first, then sweep the term loan
        rcf_repay = min(rcf, max(excess, 0.0))
        excess -= rcf_repay
        sweep = min(debt - mandatory, max(excess, 0.0) * inp.sweep)
        cash_change = excess - sweep
        # if cash would fall below the minimum, draw the revolver
        draw = max(0.0, inp.min_cash - (cash + cash_change))
        rcf = rcf - rcf_repay + draw
        cash = cash + cash_change + draw
        debt_open = debt
        debt = debt - mandatory - sweep
        net_debt = debt + rcf - cash
        rows.append({"year": inp.years[i], "ebitda": ebitda, "ufcf": ufcf,
                     "opening_term_loan": debt_open, "rate": rate, "interest": interest,
                     "revolver_fee": rcf_fee, "tax_shield": shield, "cfads": cfads,
                     "mandatory_amortization": mandatory, "cash_sweep": sweep,
                     "closing_term_loan": debt, "revolver": rcf, "cash": cash,
                     "net_debt": net_debt, "net_leverage": net_debt / ebitda,
                     "interest_cover": ebitda / interest if interest else np.inf})
    sched = pd.DataFrame(rows).set_index("year")

    exit_multiple = inp.exit_multiple if inp.exit_multiple is not None else inp.entry_multiple
    exit_ev = exit_multiple * inp.ebitda[-1]
    exit_net_debt = sched["net_debt"].iloc[-1]
    exit_equity = exit_ev - exit_net_debt - inp.other_claims - inp.exit_costs * exit_ev
    equity_in = inp.sponsor_equity
    moic = exit_equity / equity_in
    irr = moic ** (1 / n) - 1 if moic > 0 else -1.0

    # value creation bridge (sums exactly to the equity gain)
    entry_net_debt = inp.term_loan - inp.min_cash
    bridge = {
        "EBITDA growth": (inp.ebitda[-1] - inp.ltm_ebitda) * inp.entry_multiple,
        "Multiple expansion": (exit_multiple - inp.entry_multiple) * inp.ebitda[-1],
        "Debt paydown and cash build": entry_net_debt - exit_net_debt,
        "Fees and costs": -(inp.transaction_costs + inp.financing_fees + inp.oid_cost
                            + inp.exit_costs * exit_ev),
    }
    return {"schedule": sched, "entry_ev": inp.entry_ev, "entry_multiple": inp.entry_multiple,
            "entry_leverage": entry_net_debt / inp.ltm_ebitda, "sponsor_equity": equity_in,
            "equity_share": equity_in / (equity_in + inp.term_loan),
            "exit_multiple": exit_multiple, "exit_ev": exit_ev, "exit_net_debt": exit_net_debt,
            "exit_equity": exit_equity, "moic": moic, "irr": irr, "bridge": bridge,
            "max_net_leverage": sched["net_leverage"].max(),
            "min_interest_cover": sched["interest_cover"].min()}


def max_price(inp: LBOInputs, target_irr: float) -> float:
    """Highest price per share that still delivers the target IRR.

    The exit multiple is held at its base-case value (if it was left at the
    entry multiple, it is frozen at the entry multiple of the inputs given).
    Debt is fixed, so the exit equity does not depend on the price paid and
    the answer has a closed form.
    """
    res = run(inp)
    inp = replace(inp, exit_multiple=res["exit_multiple"])
    equity_needed = res["exit_equity"] / (1 + target_irr) ** len(inp.years)
    fixed = inp.sponsor_equity - inp.equity_purchase
    return (equity_needed - fixed) / inp.shares


def required_exit_multiple(inp: LBOInputs, target_irr: float) -> float:
    """Exit EV/EBITDA needed to reach the target IRR at the given price."""
    return brentq(lambda m: run(replace(inp, exit_multiple=m))["irr"] - target_irr, 1.0, 40.0)


def sensitivity(inp: LBOInputs, row_field: str, row_values, col_field: str, col_values,
                metric: str = "irr") -> pd.DataFrame:
    """Grid of a return metric over two inputs (SOFR is applied as a flat curve)."""
    def setv(i: LBOInputs, f: str, v: float) -> LBOInputs:
        if f == "sofr":
            return replace(i, sofr=(v,) * len(i.years))
        return replace(i, **{f: v})
    data = {c: [run(setv(setv(inp, row_field, r), col_field, c))[metric] for r in row_values]
            for c in col_values}
    out = pd.DataFrame(data, index=row_values)
    out.index.name, out.columns.name = row_field, col_field
    return out


def monte_carlo(inp: LBOInputs, n: int = 10_000, seed: int = 7,
                multiple_sd: float = 1.0, ebitda_sd: float = 0.10,
                sofr_sd: float = 0.01) -> pd.DataFrame:
    """IRR distribution under uncertain exit multiple, EBITDA and rates.

    EBITDA shocks grow linearly over the five years (full shock in 2029) and
    pass through to cash flow after tax.
    """
    rng = np.random.default_rng(seed)
    base_mult = inp.entry_multiple if inp.exit_multiple is None else inp.exit_multiple
    mult = np.clip(rng.normal(base_mult, multiple_sd, n), 4.0, 14.0)
    shock = rng.normal(0.0, ebitda_sd, n)
    sofr = np.clip(rng.normal(inp.sofr[0], sofr_sd, n), 0.005, None)
    e0, u0 = np.array(inp.ebitda), np.array(inp.ufcf)
    ramp = np.arange(1, len(e0) + 1) / len(e0)
    out = []
    for k in range(n):
        de = e0 * shock[k] * ramp
        sim = replace(inp, exit_multiple=float(mult[k]), ebitda=tuple(e0 + de),
                      ufcf=tuple(u0 + de * (1 - inp.tax_rate)), sofr=(float(sofr[k]),) * len(e0))
        r = run(sim)
        out.append((mult[k], shock[k], sofr[k], r["irr"], r["moic"]))
    return pd.DataFrame(out, columns=["exit_multiple", "ebitda_shock", "sofr", "irr", "moic"])
