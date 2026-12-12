"""Case data: Clearlake Capital's take-private of Dun & Bradstreet (2025).

Every number below comes from a public document. `SOURCES` lists, for
each figure taken from an SEC filing, the exact text that must appear in
that filing; the `verify-sources` workflow downloads the filings and
checks them, so the model cannot drift from its sources. Figures from
press reports are marked as such. Modelling assumptions (not facts) are
kept separately in `ASSUMPTIONS`.

All amounts in USD millions unless stated.
"""

from __future__ import annotations

PROXY_URL = ("https://www.sec.gov/Archives/edgar/data/1799208/000110465925047992/"
             "tm2513251-2_defm14a.htm")
ANNOUNCEMENT_URL = ("https://www.sec.gov/Archives/edgar/data/1799208/000110465925027293/"
                    "tm2510133d1_ex99-1.htm")
CLOSING_URL = ("https://www.sec.gov/Archives/edgar/data/0001799208/000110465925082892/"
               "tm2524330d1_ex99-1.htm")

# ---------------------------------------------------------------- deal terms
DEAL = {
    "target": "Dun & Bradstreet Holdings, Inc. (NYSE: DNB)",
    "sponsor": "Clearlake Capital Group",
    "announced": "2025-03-24",
    "closed": "2025-08-26",
    "offer_price": 9.15,            # USD per share, cash
    "unaffected_price": 8.73,       # close on 21 March 2025
    "unaffected_date": "2025-03-21",
    "equity_value": 4_100.0,        # headline, announcement
    "transaction_value": 7_700.0,   # headline, including debt
    "week52_low": 7.89,
    "week52_high": 12.75,
}

# Balance-sheet bridge used by the seller's adviser (proxy, BofA analyses)
BRIDGE = {
    "gross_debt": 3_548.0,
    "cash": 228.0,
    "net_debt": 3_321.0,
    "non_controlling_interest": 16.0,
    "pension_after_tax": 81.0,
    "ar_securitization": 215.0,
}

# ---------------------------------------------------------------- management projections (proxy)
YEARS = [2025, 2026, 2027, 2028, 2029]
PROJECTIONS = {
    "March": {   # projections used by BofA for the fairness opinion
        "revenue": [2_476, 2_580, 2_704, 2_845, 3_001],
        "adj_ebitda": [970, 1_021, 1_083, 1_157, 1_243],
        "ufcf": [485, 534, 589, 645, 714],
    },
    "September": {   # earlier, more optimistic plan (September 2024)
        "revenue": [2_564, 2_729, 2_911, 3_116, 3_344],
        "adj_ebitda": [1_014, 1_102, 1_203, 1_318, 1_448],
        "ufcf": [388, 515, 630, 714, 806],
    },
}
LTM_ADJ_EBITDA_2024 = 927.0
TAX_RATE_UFCF = 0.225   # rate used in the proxy's unlevered free cash flow definition

# ---------------------------------------------------------------- seller adviser's valuation (BofA)
BOFA = {
    "trading_comps": {"peers": ["Clarivate", "Informa", "IQVIA", "ZoomInfo"],
                      "ev_ebitda_2025": (7.4, 9.0), "per_share_2025": (7.90, 11.40),
                      "ev_ebitda_2026": (7.2, 8.5), "per_share_2026": (8.30, 11.25)},
    "precedents": {"n_deals": 10, "mean": 9.6, "median": 8.8,
                   "ev_ltm_ebitda": (7.0, 9.5), "per_share": (6.35, 11.55),
                   "deals": ["Kantar Media", "Interpublic", "Sterling Check", "HireRight",
                             "Nielsen", "Cerved", "CoreLogic", "Nielsen Global Connect",
                             "Kantar Group", "Epsilon"]},
    "dcf": {"wacc": (0.095, 0.115), "perpetuity_growth": (0.02, 0.025),
            "per_share": (7.55, 12.90)},
}

# ---------------------------------------------------------------- how the price was set (proxy, Background of the Merger)
BIDS = [
    # date, bidder, low, high, note
    ("2024-07-18", "Party B", 11.00, 12.50, "non-binding proposal"),
    ("2024-11-26", "Clearlake", 12.00, 12.00, "indication"),
    ("2024-11-26", "Party C", 12.00, 12.00, "indication"),
    ("2024-11-26", "Party B", 10.29, 10.29, "verbal revised proposal"),
    ("2025-02-21", "Clearlake", 10.50, 11.00, "conditional on sale of MDM business for >= $6bn"),
    ("2025-03-17", "Clearlake", 8.25, 8.25, "verbal"),
    ("2025-03-18", "Clearlake", 8.50, 8.90, "written $8.50, raised verbally to $8.90"),
    ("2025-03-19", "Clearlake", 9.00, 9.00, "revised"),
    ("2025-03-20", "Party C", 9.00, 9.00, "non-binding"),
    ("2025-03-21", "Party C", 9.15, 9.15, "updated"),
    ("2025-03-23", "Clearlake", 9.15, 9.15, "agreed; no ordinary dividend before closing"),
]

# ---------------------------------------------------------------- financing (press reports and proxy)
FINANCING = {
    "term_loan": 5_000.0,          # 7-year private credit term loan led by Ares (press)
    "term_loan_spread": 0.055,     # SOFR + 550 bp (press)
    "term_loan_oid": 0.99,         # issued at 99 (press)
    "term_loan_tenor_years": 7,
    "revolver": 500.0,             # undrawn at close (assumption based on press)
    "bridge_commitment": 5_750.0,  # proxy
    "equity_commitment": 2_300.0,  # proxy
}

# ---------------------------------------------------------------- modelling assumptions (not facts)
ASSUMPTIONS = {
    "diluted_shares": 448.1,        # m; headline equity value / offer price
    "sofr": 0.040,                  # flat; sensitivity provided
    "amortization": 0.01,           # % of original term loan per year
    "cash_sweep": 0.75,             # share of excess cash flow used to repay debt
    "min_cash": 100.0,              # cash kept on balance sheet at close
    "transaction_costs": 115.0,     # advisory, legal and other deal costs
    "financing_fees": 100.0,        # arrangement fees (2% of term loan)
    "holding_years": 5,             # entry 1 Jan 2025 (pro forma), exit 31 Dec 2029
    "target_irr": 0.20,
}

# ---------------------------------------------------------------- strings verified against SEC filings by CI
SOURCES = {
    PROXY_URL: [
        "$9.15", "$8.73", "March 21, 2025", "$7.89", "$12.75",
        "2,476", "2,580", "2,704", "2,845", "3,001",
        "1,021", "1,083", "1,157", "1,243",
        "485", "534", "589", "645", "714",
        "2,564", "2,729", "2,911", "3,116", "3,344",
        "1,014", "1,102", "1,203", "1,318", "1,448",
        "22.5%", "$927",
        "Clarivate", "Informa", "IQVIA", "ZoomInfo",
        "7.4x", "9.0x", "7.2x", "8.5x", "$7.90", "$11.40", "$8.30", "$11.25",
        "7.0x", "9.5x", "$6.35", "$11.55",
        "9.50%", "11.50%", "2.00%", "2.50%", "$7.55", "$12.90",
        "Kantar Media", "Sterling Check", "HireRight", "Cerved", "CoreLogic", "Epsilon",
        "$3,321", "$16", "$81", "$215",
        "$12.00", "$10.29", "$10.50", "$11.00", "$8.25", "$8.50", "$8.90", "$9.00",
        "5.75 billion", "2.3 billion",
    ],
    ANNOUNCEMENT_URL: ["$9.15", "$7.7 billion", "March 24, 2025"],
    CLOSING_URL: ["August 26, 2025", "$9.15"],
}

PRESS_SOURCES = [
    ("Term loan of $5bn, 7 years, SOFR + 550 bp, OID 99; $500m revolver; led by Ares",
     "Bloomberg, 21-23 May 2025; Private Equity Wire"),
]
