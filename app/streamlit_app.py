"""PE & VC Investment Lab: interactive dashboard.

    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from pevc import case_dnb as case
from pevc.lbo import (
    LBOInputs,
    max_price,
    monte_carlo,
    required_exit_multiple,
    run,
    sensitivity,
    with_case,
)
from pevc.valuation import Bridge, dcf_ev, deal_multiples, multiple_range
from pevc.vc import funnel, portfolio_simulation, vc_method, waterfall

TEAL, ORANGE, RED, GREY, INK = "#2f6f73", "#c06c34", "#a23b3b", "#9aa5b1", "#1f2933"
st.set_page_config(page_title="PE & VC Investment Lab", layout="wide")
st.title("PE & VC Investment Lab")
st.caption("Clearlake Capital's take-private of Dun & Bradstreet (2025), rebuilt from public "
           "filings, plus a venture capital decision toolkit. USD millions unless stated.")

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Deal assumptions")
    case_name = st.selectbox("Operating case", ["March", "September", "Downside"],
                             help="March: management plan used for the fairness opinion. September: "
                                  "earlier, more optimistic plan. Downside: March with EBITDA 10% lower.")
    price = st.slider("Price per share ($)", 7.0, 12.0, float(case.DEAL["offer_price"]), 0.05)
    exit_mult = st.slider("Exit EV / 2029 EBITDA (x)", 6.0, 11.0, 8.34, 0.05)
    term_loan = st.slider("Term loan (USD m)", 3_500, 6_000, int(case.FINANCING["term_loan"]), 100)
    sofr = st.slider("SOFR (flat)", 0.01, 0.07, case.ASSUMPTIONS["sofr"], 0.0025, format="%.4f")
    spread = st.slider("Spread over SOFR", 0.03, 0.08, case.FINANCING["term_loan_spread"], 0.0025,
                       format="%.4f")
    sweep = st.slider("Cash sweep", 0.0, 1.0, case.ASSUMPTIONS["cash_sweep"], 0.05)
    target_irr = st.slider("Target IRR", 0.10, 0.30, case.ASSUMPTIONS["target_irr"], 0.01)

inp = with_case(LBOInputs(), case_name)
inp = replace(inp, price=price, exit_multiple=exit_mult, term_loan=float(term_loan),
              sofr=(sofr,) * 5, spread=spread, sweep=sweep)
res = run(inp)

tab_deal, tab_val, tab_lbo, tab_risk, tab_vc = st.tabs(
    ["Deal", "Valuation", "LBO", "Risk", "Venture capital"])

# ---------------------------------------------------------------- deal
with tab_deal:
    dm = deal_multiples(price)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Enterprise value", f"${dm['enterprise_value']:,.0f}m")
    c2.metric("EV / 2024 Adj. EBITDA", f"{dm['ev_ltm_ebitda']:.1f}x")
    c3.metric("Premium to unaffected", f"{dm['premium_unaffected']:.1%}")
    c4.metric("Vs 52-week high", f"{dm['discount_to_52w_high']:.1%}")
    st.subheader("How the price was set")
    bids = pd.DataFrame(case.BIDS, columns=["date", "bidder", "low", "high", "note"])
    bids["mid"] = (bids["low"] + bids["high"]) / 2
    fig = px.scatter(bids, x="date", y="mid", color="bidder", hover_data=["low", "high", "note"],
                     color_discrete_map={"Clearlake": TEAL, "Party B": GREY, "Party C": ORANGE})
    fig.add_hline(y=case.DEAL["offer_price"], line_dash="dash", line_color=RED,
                  annotation_text="Agreed $9.15")
    fig.update_layout(yaxis_title="$ per share", xaxis_title="", height=360)
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
        "Clearlake and another bidder indicated **$12.00** in November 2024. After management cut "
        "its plan (2029 EBITDA from \\$1,448m to \\$1,243m), bids fell and the deal was agreed at "
        "**\\$9.15** on 23 March 2025, a 4.8% premium to the unaffected price. A 30-day go-shop "
        "produced no higher offer.")

# ---------------------------------------------------------------- valuation
with tab_val:
    col_a, col_b = st.columns([1, 2])
    with col_a:
        w = st.slider("DCF discount rate", 0.08, 0.13, 0.105, 0.0025, format="%.4f")
        g = st.slider("Perpetuity growth", 0.0, 0.04, 0.0225, 0.0025, format="%.4f")
        dcf = dcf_ev(list(inp.ufcf), w, g)
        b = Bridge()
        st.metric("DCF value per share", f"${b.per_share(dcf['ev']):.2f}")
        st.metric("Terminal value share of EV", f"{dcf['tv_share']:.0%}")
        st.caption("Mid-year discounting to 31 Dec 2024, Gordon terminal value on 2029 unlevered "
                   "free cash flow, as described for the seller adviser's DCF.")
    with col_b:
        e = inp.ebitda
        ranges = [("52-week range", case.DEAL["week52_low"], case.DEAL["week52_high"]),
                  ("Trading comps 2025E", *multiple_range(e[0], 7.4, 9.0)),
                  ("Trading comps 2026E", *multiple_range(e[1], 7.2, 8.5)),
                  ("Precedents (LTM)", *multiple_range(case.LTM_ADJ_EBITDA_2024, 7.0, 9.5)),
                  ("DCF, seller adviser", *case.BOFA["dcf"]["per_share"]),
                  ("LBO, max price 25%-15% IRR", max_price(inp, 0.25), max_price(inp, 0.15))]
        fig = go.Figure()
        for lab, lo, hi in ranges:
            fig.add_trace(go.Bar(y=[lab], x=[hi - lo], base=[lo], orientation="h",
                                 marker_color=ORANGE if lab.startswith("LBO") else TEAL,
                                 hovertemplate=f"{lab}: ${lo:.2f} - ${hi:.2f}<extra></extra>"))
        fig.add_vline(x=price, line_dash="dash", line_color=RED, annotation_text=f"${price:.2f}")
        fig.update_layout(showlegend=False, height=380, xaxis_title="$ per share",
                          yaxis={"autorange": "reversed"}, title="Football field")
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- LBO
with tab_lbo:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("IRR", f"{res['irr']:.1%}")
    c2.metric("MOIC", f"{res['moic']:.2f}x")
    c3.metric("Sponsor equity", f"${res['sponsor_equity']:,.0f}m")
    c4.metric("Leverage at close", f"{res['entry_leverage']:.1f}x")
    c5.metric(f"Max price for {target_irr:.0%} IRR", f"${max_price(inp, target_irr):.2f}")
    st.caption(f"Exit multiple needed for {target_irr:.0%} IRR at this price: "
               f"{required_exit_multiple(inp, target_irr):.2f}x. Lowest interest cover: "
               f"{res['min_interest_cover']:.1f}x.")
    left, right = st.columns(2)
    with left:
        su = pd.DataFrame({"Uses": pd.Series(inp.uses), "Sources": pd.Series(inp.sources)})
        st.dataframe(su.style.format("{:,.0f}", na_rep=""), use_container_width=True)
        br = res["bridge"]
        fig = go.Figure(go.Waterfall(
            x=["Equity in", *br.keys(), "Equity out"],
            measure=["absolute", *["relative"] * len(br), "total"],
            y=[res["sponsor_equity"], *br.values(), 0],
            connector={"line": {"color": GREY}},
            increasing={"marker": {"color": TEAL}}, decreasing={"marker": {"color": RED}},
            totals={"marker": {"color": ORANGE}}))
        fig.update_layout(title="Value creation bridge", height=360, yaxis_title="USD m")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        sched = res["schedule"][["ebitda", "interest", "cfads", "cash_sweep", "closing_term_loan",
                                 "net_debt", "net_leverage", "interest_cover"]]
        st.dataframe(sched.T.style.format("{:,.1f}"), use_container_width=True)
        prices = np.round(np.arange(price - 1.0, price + 1.01, 0.25), 2)
        mults = np.round(np.arange(exit_mult - 1.5, exit_mult + 1.51, 0.5), 2)
        grid = sensitivity(inp, "price", list(prices), "exit_multiple", list(mults))
        fig = px.imshow(grid.values, x=[f"{m:.2f}x" for m in mults], y=[f"${p:.2f}" for p in prices],
                        color_continuous_scale="RdYlGn", zmin=0.05, zmax=0.30, text_auto=".1%",
                        aspect="auto", labels={"x": "Exit multiple", "y": "Price", "color": "IRR"})
        fig.update_layout(title="IRR sensitivity", height=380)
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- risk
with tab_risk:
    n = st.select_slider("Scenarios", [1_000, 2_500, 5_000, 10_000], 2_500)
    sd_m = st.slider("Exit multiple volatility (x)", 0.0, 2.0, 1.0, 0.1)
    sd_e = st.slider("2029 EBITDA volatility", 0.0, 0.25, 0.10, 0.01)

    @st.cache_data(show_spinner="Simulating...")
    def _mc(inp_key: tuple, n: int, sd_m: float, sd_e: float) -> pd.DataFrame:
        return monte_carlo(inp, n=n, multiple_sd=sd_m, ebitda_sd=sd_e)

    mc = _mc((case_name, price, exit_mult, term_loan, sofr, spread, sweep), n, sd_m, sd_e)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Median IRR", f"{mc['irr'].median():.1%}")
    c2.metric(f"P(IRR >= {target_irr:.0%})", f"{(mc['irr'] >= target_irr).mean():.0%}")
    c3.metric("P(loss)", f"{(mc['moic'] < 1).mean():.1%}")
    c4.metric("10th-90th percentile", f"{mc['irr'].quantile(.1):.0%} to {mc['irr'].quantile(.9):.0%}")
    fig = px.histogram(mc, x="irr", nbins=70, color_discrete_sequence=[TEAL])
    fig.add_vline(x=target_irr, line_dash="dash", line_color=RED)
    fig.update_layout(height=360, xaxis_tickformat=".0%", xaxis_title="IRR", yaxis_title="Scenarios")
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- VC
with tab_vc:
    st.caption("Illustrative early-stage assumptions; not data on any real company.")
    a, b_, c_ = st.columns(3)
    with a:
        st.subheader("1. Pipeline")
        sourced = st.number_input("Companies sourced per year", 500, 10_000, 2_000, 100)
        f = funnel(sourced)
        fig = go.Figure(go.Funnel(y=f.index, x=f["companies"].round(0), marker_color=TEAL))
        fig.update_layout(height=330, margin={"l": 10, "r": 10, "t": 10, "b": 10})
        st.plotly_chart(fig, use_container_width=True)
    with b_:
        st.subheader("2. VC method")
        ev = st.number_input("Expected exit value (USD m)", 50, 5_000, 500, 50)
        mult = st.number_input("Target multiple (x)", 3.0, 30.0, 10.0, 1.0)
        inv = st.number_input("Investment (USD m)", 0.5, 50.0, 5.0, 0.5)
        dil = st.slider("Future dilution", 0.0, 0.7, 0.4, 0.05)
        out = vc_method(ev, mult, inv, dil)
        st.metric("Maximum pre-money", f"${out['pre_money']:,.1f}m")
        st.caption(f"Post-money ${out['post_money']:,.1f}m; ownership {out['ownership_entry']:.1%} "
                   f"today, {out['ownership_exit']:.1%} at exit.")
    with c_:
        st.subheader("3. Term sheet")
        invested = st.number_input("Preferred invested (USD m)", 1.0, 100.0, 20.0, 1.0)
        own = st.slider("As-converted ownership", 0.05, 0.6, 0.25, 0.01)
        grid_ev = np.linspace(0, invested / own * 2.5, 200)
        non = waterfall(grid_ev, invested, own)
        par = waterfall(grid_ev, invested, own, participating=True)
        fig = go.Figure()
        fig.add_scatter(x=grid_ev, y=non["investor"], name="Non-participating", line_color=TEAL)
        fig.add_scatter(x=grid_ev, y=par["investor"], name="Participating", line_color=ORANGE)
        fig.add_scatter(x=grid_ev, y=grid_ev * own, name="As converted", line_dash="dot",
                        line_color=GREY)
        fig.update_layout(height=330, xaxis_title="Exit value", yaxis_title="Investor proceeds",
                          legend={"orientation": "h"})
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("4. Portfolio construction under power-law returns")
    sizes = [5, 10, 20, 30, 50]
    sims = {k: portfolio_simulation(k, n_funds=5_000) for k in sizes}
    tbl = pd.DataFrame({"P(fund < 1x)": {k: (v < 1).mean() for k, v in sims.items()},
                        "P(fund >= 3x)": {k: (v >= 3).mean() for k, v in sims.items()},
                        "Median multiple": {k: np.median(v) for k, v in sims.items()}})
    tbl.index.name = "Companies in fund"
    st.dataframe(tbl.style.format({"P(fund < 1x)": "{:.0%}", "P(fund >= 3x)": "{:.0%}",
                                   "Median multiple": "{:.2f}x"}), use_container_width=True)
    st.caption("Half of investments return zero; the rest follow a Pareto tail. More companies "
               "lower the chance of losing money but do not raise the chance of a top-decile fund: "
               "that depends on owning the rare outlier.")
