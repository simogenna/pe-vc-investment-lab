"""Generate the charts and key numbers used in the README.

    python scripts/make_charts.py
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pevc import case_dnb as c
from pevc.lbo import (
    LBOInputs,
    max_price,
    monte_carlo,
    required_exit_multiple,
    run,
    sensitivity,
    with_case,
)
from pevc.valuation import dcf_grid, deal_multiples, multiple_range
from pevc.vc import prob_fund_multiple, waterfall

DOCS = Path("docs")
INK, TEAL, ORANGE, GREY, RED, PLUM = "#1f2933", "#2f6f73", "#c06c34", "#9aa5b1", "#a23b3b", "#6b4c7a"
OFFER = c.DEAL["offer_price"]


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(DOCS / name, dpi=150)
    plt.close(fig)


def main() -> dict:
    DOCS.mkdir(exist_ok=True)
    base = LBOInputs()
    res = run(base)
    e = c.PROJECTIONS["March"]["adj_ebitda"]
    grid = dcf_grid(c.PROJECTIONS["March"]["ufcf"], [0.095, 0.105, 0.115], [0.02, 0.0225, 0.025])
    lbo_lo, lbo_hi = max_price(base, 0.25), max_price(base, 0.15)

    # 1. Football field
    bars = [("52-week trading range", c.DEAL["week52_low"], c.DEAL["week52_high"]),
            ("Trading comps, EV / 2025E EBITDA", *multiple_range(e[0], 7.4, 9.0)),
            ("Trading comps, EV / 2026E EBITDA", *multiple_range(e[1], 7.2, 8.5)),
            ("Precedent transactions, EV / LTM EBITDA", *multiple_range(c.LTM_ADJ_EBITDA_2024, 7.0, 9.5)),
            ("DCF, seller adviser (published)", *c.BOFA["dcf"]["per_share"]),
            ("DCF, this model (reported 2029 UFCF)", grid.values.min(), grid.values.max()),
            ("LBO: max price for 25% to 15% IRR", lbo_lo, lbo_hi)]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    for k, (lab, lo, hi) in enumerate(bars):
        col = ORANGE if lab.startswith("LBO") else TEAL
        ax.barh(k, hi - lo, left=lo, color=col, height=0.55)
        ax.text(lo - 0.08, k, f"\\${lo:.2f}", va="center", ha="right", fontsize=8)
        ax.text(hi + 0.08, k, f"\\${hi:.2f}", va="center", ha="left", fontsize=8)
    ax.axvline(OFFER, color=RED, lw=1.5, ls="--", label=f"Offer \\${OFFER:.2f}")
    ax.axvline(c.DEAL["unaffected_price"], color=GREY, lw=1, ls=":",
               label=f"Unaffected \\${c.DEAL['unaffected_price']:.2f} (21 Mar 2025)")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_yticks(range(len(bars)), [b[0] for b in bars], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(5, 14)
    ax.set_xlabel("Value per share ($)")
    ax.set_title("Dun & Bradstreet: valuation ranges against Clearlake's \\$9.15 offer", fontsize=10)
    style(ax)
    save(fig, "football_field.png")

    # 2. Bid history
    bids = pd.DataFrame(c.BIDS, columns=["date", "bidder", "low", "high", "note"])
    bids["date"] = pd.to_datetime(bids["date"])
    fig, ax = plt.subplots(figsize=(9, 3.8))
    colors = {"Clearlake": TEAL, "Party B": GREY, "Party C": ORANGE}
    for who, g in bids.groupby("bidder"):
        ax.vlines(g["date"], g["low"], g["high"], color=colors[who], lw=3)
        ax.scatter(g["date"], (g["low"] + g["high"]) / 2, color=colors[who], s=28, label=who, zorder=3)
    ax.axhline(OFFER, color=RED, ls="--", lw=1, label="Agreed \\$9.15")
    ax.set_ylabel("\\$ per share")
    ax.set_title("How the price fell: indications of \\$12.00 in November 2024, agreement at "
                 "\\$9.15 in March 2025", fontsize=10)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    save(fig, "bid_history.png")

    # 3. Value creation bridge
    br = res["bridge"]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    steps = [("Equity in", res["sponsor_equity"])] + list(br.items())
    run_tot = 0.0
    for k, (lab, v) in enumerate(steps):
        bottom = 0 if k == 0 else (run_tot if v >= 0 else run_tot + v)
        ax.bar(k, abs(v), bottom=bottom, color=INK if k == 0 else (TEAL if v >= 0 else RED))
        ax.text(k, bottom + abs(v) + 60, f"{v:+,.0f}" if k else f"{v:,.0f}", ha="center", fontsize=8)
        run_tot = v if k == 0 else run_tot + v
    ax.bar(len(steps), res["exit_equity"], color=ORANGE)
    ax.text(len(steps), res["exit_equity"] + 60, f"{res['exit_equity']:,.0f}", ha="center", fontsize=8)
    names = [lab.replace(" and ", "\nand ").replace("Multiple ", "Multiple\n")
             .replace("EBITDA ", "EBITDA\n") for lab, _ in steps] + ["Equity out"]
    ax.set_xticks(range(len(steps) + 1), names, fontsize=8)
    ax.set_ylabel("USD m")
    ax.set_title(f"Where the return comes from (March plan, exit at entry multiple): "
                 f"MOIC {res['moic']:.2f}x, IRR {res['irr']:.1%}", fontsize=10)
    style(ax)
    save(fig, "value_creation_bridge.png")

    # 4. IRR sensitivity
    prices = [8.0, 8.5, 9.0, 9.15, 9.5, 10.0]
    mults = [7.0, 7.5, 8.0, 8.34, 9.0, 9.5, 10.0]
    sens = sensitivity(replace(base, exit_multiple=8.34), "price", prices, "exit_multiple", mults)
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    im = ax.imshow(sens.values, cmap="RdYlGn", vmin=0.05, vmax=0.30, aspect="auto")
    for i_ in range(len(prices)):
        for j in range(len(mults)):
            ax.text(j, i_, f"{sens.values[i_, j]:.1%}", ha="center", va="center", fontsize=8,
                    fontweight="bold" if prices[i_] == OFFER else None)
    ax.set_xticks(range(len(mults)), [f"{m:.2f}x" for m in mults])
    ax.set_yticks(range(len(prices)), [f"${p:.2f}" for p in prices])
    ax.set_xlabel("Exit EV / 2029 EBITDA")
    ax.set_ylabel("Price paid per share")
    ax.set_title("Sponsor IRR: price paid x exit multiple (March plan)", fontsize=10)
    fig.colorbar(im, ax=ax, format=matplotlib.ticker.PercentFormatter(1.0))
    save(fig, "irr_sensitivity.png")

    # 5. Monte Carlo
    mc = monte_carlo(base, n=10_000)
    p20 = float((mc["irr"] >= 0.20).mean())
    ploss = float((mc["moic"] < 1).mean())
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.hist(mc["irr"].clip(-0.3, 0.5), bins=70, color=TEAL, alpha=0.85)
    ax.axvline(0.20, color=RED, ls="--", lw=1.2)
    ax.axvline(mc["irr"].median(), color=INK, lw=1)
    ax.set_xlabel("IRR")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(f"10,000 scenarios (exit multiple, EBITDA, SOFR): median IRR {mc['irr'].median():.1%}, "
                 f"P(IRR >= 20%) {p20:.0%}, P(loss) {ploss:.1%}", fontsize=10)
    style(ax)
    save(fig, "irr_monte_carlo.png")

    # 6. Deleveraging
    s = res["schedule"]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    yrs = ["Close", *map(str, s.index)]
    lev = [res["entry_leverage"], *s["net_leverage"]]
    ax.bar(yrs, [base.term_loan - base.min_cash, *s["net_debt"]], color=GREY)
    ax2 = ax.twinx()
    ax2.plot(yrs, lev, color=ORANGE, marker="o", lw=2)
    for x, y in zip(yrs, lev, strict=True):
        ax2.text(x, y + 0.28, f"{y:.1f}x", ha="center", fontsize=8, color=ORANGE)
    ax.set_ylabel("Net debt (USD m)")
    ax2.set_ylabel("Net debt / EBITDA")
    ax2.set_ylim(0, 6.5)
    ax.set_title("Deleveraging: from 5.3x at close to 3.1x in 2029, mostly through EBITDA growth",
                 fontsize=10)
    style(ax)
    save(fig, "deleveraging.png")

    # 7. VC liquidation preference
    ev = np.linspace(0, 200, 201)
    non = waterfall(ev, invested=20, ownership=0.25)
    part = waterfall(ev, invested=20, ownership=0.25, participating=True)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(ev, ev * 0.25, color=GREY, ls=":", label="Common-equivalent (25% as converted)")
    ax.plot(ev, non["investor"], color=TEAL, lw=2, label="1x non-participating preferred")
    ax.plot(ev, part["investor"], color=ORANGE, lw=2, label="1x participating preferred")
    ax.axvline(80, color=INK, lw=0.8, ls="--")
    ax.text(82, 5, "conversion point $80m", fontsize=8)
    ax.set_xlabel("Exit value (USD m)")
    ax.set_ylabel("Investor proceeds (USD m)")
    ax.set_title("Term sheet economics: $20m for 25%", fontsize=10)
    style(ax)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "vc_waterfall.png")

    key = {
        "deal_multiples": deal_multiples(),
        "lbo_base": {k: res[k] for k in ["entry_ev", "entry_multiple", "entry_leverage", "sponsor_equity",
                                         "equity_share", "exit_ev", "exit_equity", "moic", "irr",
                                         "max_net_leverage", "min_interest_cover"]},
        "bridge": br,
        "max_price": {t: max_price(base, t) for t in (0.15, 0.20, 0.25)},
        "required_exit_multiple_20": required_exit_multiple(base, 0.20),
        "max_price_20_at_9x": max_price(replace(base, exit_multiple=9.0), 0.20),
        "cases_irr": {n: run(with_case(base, n))["irr"] for n in ["September", "March", "Downside"]},
        "cases_moic": {n: run(with_case(base, n))["moic"] for n in ["September", "March", "Downside"]},
        "monte_carlo": {"median_irr": float(mc["irr"].median()), "p_irr_20": p20, "p_loss": ploss,
                        "p10": float(mc["irr"].quantile(0.1)), "p90": float(mc["irr"].quantile(0.9))},
        "dcf_grid": grid.round(2).to_dict(),
        "sofr_sens": sensitivity(base, "sofr", [0.03, 0.04, 0.05], "exit_multiple",
                                 [7.5, 8.34, 9.0]).round(4).to_dict(),
        "vc_p_fund_3x": prob_fund_multiple(3.0).round(3).to_dict(),
        "vc_p_fund_1x": prob_fund_multiple(1.0).round(3).to_dict(),
    }
    (DOCS / "key_numbers.json").write_text(json.dumps(key, indent=2, default=float) + "\n")
    return key


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, default=float))
