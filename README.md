# PE & VC Investment Lab

![tests](https://github.com/simogenna/pe-vc-investment-lab/actions/workflows/tests.yml/badge.svg)
![excel](https://github.com/simogenna/pe-vc-investment-lab/actions/workflows/excel.yml/badge.svg)

**A real take-private, rebuilt from public filings:** Clearlake Capital's $7.7bn acquisition
of Dun & Bradstreet (announced March 2025, closed August 2025), modelled in Python and in a
live-formula Excel workbook, with an interactive dashboard. A short venture capital section
covers the path from deal pipeline to investment decision.

| | |
|---|---|
| [**Excel model**](models/DNB_Take_Private_Model.xlsx) | 10 sheets, 428 formulas: inputs with sources, DCF, multiples, LBO, sensitivities, football field, bid history, VC, integrity checks |
| [**Dashboard**](app/streamlit_app.py) | Streamlit app: change price, leverage, rates and exit multiple and see returns update |
| [**Python package**](src/pevc) | `valuation`, `lbo`, `vc`: tested models that the workbook mirrors exactly |

## The deal in brief

| | |
|---|---|
| Target | Dun & Bradstreet Holdings (NYSE: DNB), business data and analytics |
| Sponsor | Clearlake Capital Group |
| Price | $9.15 per share in cash; equity $4.1bn, enterprise value $7.7bn |
| Multiple paid | 8.3x 2024 Adjusted EBITDA ($927m); 8.0x 2025E |
| Premium | 4.8% to the unaffected price of $8.73; 28% below the 52-week high |
| Financing | $5.0bn 7-year private credit term loan led by Ares, SOFR + 550 bp at 99; $500m revolver |
| Timeline | Announced 24 Mar 2025 after a year-long strategic review; closed 26 Aug 2025 |

## What the analysis shows

1. **The price was set by a weaker plan, not by the market.** In November 2024 Clearlake and
   another bidder indicated $12.00 per share. Management then cut its plan, lowering 2029
   EBITDA from $1,448m to $1,243m, and the bids fell to $9.15.

   ![Bid history](docs/bid_history.png)

2. **The seller adviser's valuation is reproducible.** Applying BofA's published multiple ranges
   through this model's net debt bridge reproduces all three of its per-share ranges to within
   $0.05. On the reported 2029 cash flow, the DCF comes out below BofA's range. Both ends of
   their range are matched by a "normalized" terminal cash flow of about $760–767m, 7% above the
   reported $714m. That figure is not disclosed in the proxy, and this gap is the reconciling item.

   ![Football field](docs/football_field.png)

3. **At $9.15 the sponsor needs more than the management plan.** With the March plan and an exit
   at the entry multiple, the model gives a **17.0% IRR and 2.2x MOIC** over five years. A 20%
   IRR requires either a price no higher than **$8.42**, or an exit at **9.0x** instead of 8.3x.
   At a 9.0x exit, $9.15 is exactly the 20% price.

   ![IRR sensitivity](docs/irr_sensitivity.png)

4. **Returns come from EBITDA growth, not from financial engineering.** Debt costs about 9.5% and
   interest cover starts at 2.0x, so deleveraging is slow (5.3x to 3.1x). EBITDA growth
   contributes $2.6bn of the $3.3bn equity gain.

   ![Value creation bridge](docs/value_creation_bridge.png)
   ![Deleveraging](docs/deleveraging.png)

5. **Scenarios and risk.**

   | Case | IRR | MOIC |
   |---|---|---|
   | September plan (pre-cut) | 23.2% | 2.84x |
   | March plan (base) | 17.0% | 2.20x |
   | Downside: EBITDA 10% below March | 10.3% | 1.64x |

   Across 10,000 Monte Carlo scenarios on exit multiple, EBITDA and SOFR, the median IRR is 16.7%.
   The chance of reaching 20% is 31%, and the chance of losing money is 2.9%. Each percentage
   point of SOFR moves the IRR by about one point.

   ![Monte Carlo](docs/irr_monte_carlo.png)

**Reading for an investment committee:** Clearlake paid a full price for the March plan and is
underwriting upside beyond it. That upside is what it described as AI-powered products, plus
operational improvement and possible disposals, a separation it had already explored during the
process. The private credit structure makes rates the main external risk.

## The Excel model

![LBO sheet](docs/excel_lbo_sheet.png)

- **Every calculation is a live formula.** Inputs are blue, links green, formulas black, and key
  levers have a yellow background. Each hardcoded number carries its source in a cell comment.
- **Case selector** (March / September / Downside), an SOFR path, an exit multiple lever and a
  target IRR.
- **Debt schedule:**
  - mandatory amortisation, cash sweep and a revolver that draws automatically on shortfalls
  - interest on opening balances, so there are no circular references
  - a US-style cap on deductible interest (30% of EBITDA)
- **What had to be true:** the maximum price for the target IRR, and the exit multiple or 2029
  EBITDA needed to reach it.
- **Integrity checks:** sources equal uses, the value bridge equals the equity gain, debt and cash
  stay within limits. The Cover sheet shows "OK".

**The workbook is generated from Python** (`python -m pevc.excel_model`), so code and Excel can
never drift apart. A CI job recalculates every formula with LibreOffice and checks 22 key outputs
and both alternative cases against the Python model.

## Venture capital: from pipeline to decision

A compact toolkit for an early-stage fund. The inputs are illustrative assumptions, not data on
any real company.

- **Funnel:** out of 2,000 companies sourced, about 24 investments (1.2%)
- **VC method:** the maximum pre-money valuation given exit value, target multiple and future
  dilution
- **Term sheet waterfall:** non-participating against participating preferred, and the conversion
  point
- **Power-law portfolio simulation:** with more companies the chance of losing money falls (72% →
  57% from 5 to 50 companies), but the chance of a 3x fund does not rise. That depends on owning
  the rare outlier.

![VC waterfall](docs/vc_waterfall.png)

## How the inputs were verified

See [`docs/source_verification.md`](docs/source_verification.md). In short:

- Every filing-based number is listed in `src/pevc/case_dnb.py` with the exact text expected in
  the SEC filing.
- The numbers were checked in two independent readings of the proxy statement.
- The replication of BofA's ranges runs as a test on every commit.
- The term loan terms come from press reports and are labelled as such.

## Run it

```bash
pip install -e ".[app,dev]"
pytest -q                               # 20 tests: models, adviser replication, dashboard
python -m pevc.excel_model              # rebuild the Excel model
python scripts/verify_excel.py          # Excel vs Python (needs LibreOffice)
python scripts/make_charts.py           # charts and docs/key_numbers.json
streamlit run app/streamlit_app.py      # dashboard
```

To publish the dashboard, deploy `app/streamlit_app.py` from this repository on Streamlit
Community Cloud; `requirements.txt` lists the dependencies.

## Limitations

- **Annual model**, with entry pro forma on 1 January 2025; the deal actually closed on
  26 August 2025.
- **Management cash flow forecasts** are taken as given. The proxy defines unlevered free cash flow
  after stock-based compensation and a 22.5% tax rate.
- **The sponsor's equity cheque is an output** (sources less uses, about $2.8bn), not a disclosed
  figure. Fees and the SOFR path are assumptions, and they are flagged in the model.
- **The other claims** (non-controlling interest, pension, receivables facility) are assumed to stay
  in place at exit.

## Sources

- Dun & Bradstreet definitive proxy statement (DEFM14A), May 2025: [SEC EDGAR](https://www.sec.gov/Archives/edgar/data/1799208/000110465925047992/tm2513251-2_defm14a.htm)
- Merger announcement, 24 March 2025: [SEC EDGAR](https://www.sec.gov/Archives/edgar/data/1799208/000110465925027293/tm2510133d1_ex99-1.htm)
- Completion announcement, 26 August 2025: [SEC EDGAR](https://www.sec.gov/Archives/edgar/data/0001799208/000110465925082892/tm2524330d1_ex99-1.htm)
- Term loan terms: Bloomberg and Private Equity Wire, May 2025

## Author

**Simone Genna**, Investment Analyst, Private Markets & Quant ·
[LinkedIn](https://www.linkedin.com/in/simone-genna)
