"""Build the Excel model of the Dun & Bradstreet take-private with live formulas.

    python -m pevc.excel_model            # writes models/DNB_Take_Private_Model.xlsx

Every calculation is an Excel formula that mirrors the Python model, so the
workbook can be audited and changed by hand. Inputs are blue, formulas black,
links to other sheets green, key assumptions on yellow. Every hardcoded input
carries its source in a cell comment.
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill, Side

from pevc import case_dnb as case

OUT = Path("models/DNB_Take_Private_Model.xlsx")
FONT = "Arial"
BLUE, BLACK, GREEN, WHITE = "0000FF", "000000", "008000", "FFFFFF"
NAVY = "1F2933"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEADER = PatternFill("solid", fgColor=NAVY)
SECTION = PatternFill("solid", fgColor="DDE3E8")
THIN = Side(style="thin", color="9AA5B1")

USD = '#,##0;(#,##0);"-"'
USD1 = '#,##0.0;(#,##0.0);"-"'
PRICE = '$#,##0.00;($#,##0.00);"-"'
PCT = '0.0%;(0.0%);"-"'
PCT2 = '0.00%;(0.00%);"-"'
MULT = '0.0"x"'
MULT2 = '0.00"x"'

PROXY = "Source: DEFM14A proxy statement, May 2025 (SEC EDGAR, CIK 1799208)."
PRESS = "Source: press reports (Bloomberg, 21-23 May 2025); private loan, not in SEC filings."
ASSUME = "Modelling assumption (not a disclosed fact); change freely."


class Sheet:
    """Small helper: writes styled cells and remembers named cells."""

    names: ClassVar[dict[str, str]] = {}

    def __init__(self, wb: Workbook, title: str, widths: dict[str, float] | None = None):
        self.ws = wb.create_sheet(title)
        self.title = title
        self.ws.sheet_view.showGridLines = False
        for col, w in (widths or {"A": 46, "B": 14}).items():
            self.ws.column_dimensions[col].width = w

    def ref(self, name: str, same_sheet: bool = False) -> str:
        sheet, cell = Sheet.names[name].split("!")
        return cell if same_sheet or sheet == self.title else f"'{sheet}'!{cell}"

    def label(self, cell: str, text: str, bold: bool = False, italic: bool = False,
              size: int = 10, color: str = BLACK) -> None:
        c = self.ws[cell]
        c.value = text
        c.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)

    def title_bar(self, text: str, sub: str = "") -> None:
        self.label("A1", text, bold=True, size=14)
        if sub:
            self.label("A2", sub, italic=True, size=9, color="52606D")

    def section(self, row: int, text: str, ncols: int = 8) -> None:
        for col in range(1, ncols + 1):
            self.ws.cell(row=row, column=col).fill = SECTION
        self.label(f"A{row}", text, bold=True)

    def header(self, row: int, labels: list[str], start_col: int = 1) -> None:
        for j, text in enumerate(labels):
            c = self.ws.cell(row=row, column=start_col + j, value=text)
            c.font = Font(name=FONT, size=10, bold=True, color=WHITE)
            c.fill = HEADER
            c.alignment = Alignment(horizontal="center" if j else "left")

    def put(self, cell: str, value, fmt: str | None = None, name: str | None = None,
            kind: str = "formula", note: str | None = None, key: bool = False,
            bold: bool = False) -> str:
        c = self.ws[cell]
        c.value = value
        color = {"input": BLUE, "link": GREEN}.get(kind, BLACK)
        c.font = Font(name=FONT, size=10, color=color, bold=bold)
        if fmt:
            c.number_format = fmt
        if key:
            c.fill = YELLOW
        if note:
            c.comment = Comment(note, "Simone Genna", width=320, height=110)
        if name:
            Sheet.names[name] = f"{self.title}!{cell}"
        return cell

    def row_input(self, row: int, text: str, value, fmt: str, name: str, note: str,
                  key: bool = False) -> None:
        self.label(f"A{row}", text)
        self.put(f"B{row}", value, fmt, name, "input", note, key)


def build(path: Path = OUT) -> Path:
    Sheet.names = {}
    wb = Workbook()
    wb.remove(wb.active)
    years = case.YEARS
    ycols = ["C", "D", "E", "F", "G"]
    A = case.ASSUMPTIONS

    # ======================================================== Cover
    cv = Sheet(wb, "Cover", {"A": 34, "B": 70})

    # ======================================================== Inputs
    inp = Sheet(wb, "Inputs", {"A": 46, "B": 13, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12,
                               "H": 4, "I": 60})
    inp.title_bar("Inputs and sources",
                  "Blue = hardcoded input (hover for source). Yellow = key assumption. "
                  "USD millions unless stated.")
    r = 4
    inp.section(r, "Deal terms")
    inp.row_input(5, "Offer price ($ per share)", case.DEAL["offer_price"], PRICE, "price",
                  PROXY + " Merger consideration, cash.", key=True)
    inp.row_input(6, "Diluted shares (m)", A["diluted_shares"], USD1, "shares",
                  "Headline equity value $4.1bn / $9.15 (announcement, 24 Mar 2025). "
                  "Reproduces BofA's per-share ranges to within $0.05.")
    inp.row_input(7, "Unaffected share price, 21 Mar 2025 ($)", case.DEAL["unaffected_price"],
                  PRICE, "unaffected", PROXY)
    inp.row_input(8, "52-week low ($)", case.DEAL["week52_low"], PRICE, "low52", PROXY)
    inp.row_input(9, "52-week high ($)", case.DEAL["week52_high"], PRICE, "high52", PROXY)

    inp.section(11, "Balance sheet bridge (BofA, as of 31 Dec 2024)")
    b = case.BRIDGE
    inp.row_input(12, "Gross debt", b["gross_debt"], USD, "gross_debt", PROXY)
    inp.row_input(13, "Cash", b["cash"], USD, "cash", PROXY)
    inp.row_input(14, "Net debt (as stated by BofA)", b["net_debt"], USD, "net_debt",
                  PROXY + " Stated as $3,321m; the rounded components give 3,548 - 228 = 3,320.")
    inp.row_input(15, "Non-controlling interest", b["non_controlling_interest"], USD, "nci", PROXY)
    inp.row_input(16, "Pension obligations, after tax", b["pension_after_tax"], USD, "pension", PROXY)
    inp.row_input(17, "Accounts receivable securitisation", b["ar_securitization"], USD, "arsec",
                  PROXY)
    inp.label("A18", "Total deductions from enterprise value", bold=True)
    inp.put("B18", "=B14+B15+B16+B17", USD, "deductions", bold=True)
    inp.label("A19", "Other claims staying in place (NCI, pension, AR facility)")
    inp.put("B19", "=B15+B16+B17", USD, "other_claims")

    inp.section(21, "Management projections (proxy)")
    inp.header(22, ["USD m", "", *[str(y) for y in years]])
    inp.label("A23", "Case selected: 1 = March, 2 = September, 3 = Downside", bold=True)
    inp.put("B23", 1, "0", "case_sel", "input", "1 = March projections (used by BofA), "
            "2 = September 2024 projections, 3 = March with EBITDA 10% lower.", key=True)
    rows = {"March": 24, "September": 28}
    for nm, r0 in rows.items():
        p = case.PROJECTIONS[nm]
        inp.label(f"A{r0}", f"{nm} projections", italic=True)
        for k, (lab, key_) in enumerate([("Revenue", "revenue"), ("Adjusted EBITDA", "adj_ebitda"),
                                         ("Unlevered free cash flow", "ufcf")]):
            rr = r0 + 1 + k
            inp.label(f"A{rr}", f"  {lab}")
            for j, col in enumerate(ycols):
                inp.put(f"{col}{rr}", p[key_][j], USD, None, "input", PROXY if j == 0 else None)
    inp.label("A32", "Downside case (March, EBITDA lower by)", italic=True)
    inp.put("B32", 0.10, PCT, "downside_cut", "input", ASSUME)
    inp.label("A33", "  Adjusted EBITDA")
    inp.label("A34", "  Unlevered free cash flow")
    for col in ycols:
        inp.put(f"{col}33", f"={col}26*(1-$B$32)", USD)
        inp.put(f"{col}34", f"={col}27-{col}26*$B$32*(1-$B$39)", USD)
    inp.label("A36", "Selected case", bold=True)
    inp.label("A37", "  Adjusted EBITDA", bold=True)
    inp.label("A38", "  Unlevered free cash flow", bold=True)
    for j, col in enumerate(ycols):
        inp.put(f"{col}37", f"=CHOOSE($B$23,{col}26,{col}30,{col}33)", USD, f"ebitda_{j}", bold=True)
        inp.put(f"{col}38", f"=CHOOSE($B$23,{col}27,{col}31,{col}34)", USD, f"ufcf_{j}", bold=True)
    inp.row_input(39, "Tax rate in unlevered free cash flow", case.TAX_RATE_UFCF, PCT, "tax",
                  PROXY + " UFCF taxed at 22.5%.")
    inp.row_input(40, "Adjusted EBITDA 2024 (LTM at entry)", case.LTM_ADJ_EBITDA_2024, USD,
                  "ltm_ebitda", PROXY)

    inp.section(42, "Financing")
    f = case.FINANCING
    inp.row_input(43, "Term loan (7-year, private credit)", f["term_loan"], USD, "tl", PRESS, key=True)
    inp.row_input(44, "Spread over SOFR", f["term_loan_spread"], PCT2, "spread", PRESS)
    inp.row_input(45, "Original issue discount (1 - issue price)", 1 - f["term_loan_oid"], PCT2,
                  "oid", PRESS + " Issued at 99.")
    inp.row_input(46, "Revolving credit facility (undrawn at close)", f["revolver"], USD, "rcf", PRESS)
    inp.row_input(47, "Revolver commitment fee", 0.00375, PCT2, "rcf_fee", ASSUME)
    inp.row_input(48, "Mandatory amortisation (% of original loan)", A["amortization"], PCT, "amort",
                  ASSUME + " Market standard for term loans.")
    inp.row_input(49, "Cash sweep (% of excess cash flow)", A["cash_sweep"], PCT, "sweep", ASSUME)
    inp.row_input(50, "Minimum cash", A["min_cash"], USD, "min_cash", ASSUME)
    inp.row_input(51, "Deductible interest cap (% of EBITDA)", 0.30, PCT, "int_cap",
                  "US rules cap net interest deductions at 30% of adjusted taxable income, "
                  "approximated here with Adjusted EBITDA.")
    inp.label("A52", "SOFR by year")
    for j, col in enumerate(ycols):
        inp.put(f"{col}52", A["sofr"], PCT2, f"sofr_{j}", "input",
                ASSUME + " Flat curve; see Sensitivity." if j == 0 else None, key=(j == 0))
    for j, col in enumerate(ycols):
        inp.put(f"{col}22", str(years[j]))
        inp.ws[f"{col}22"].font = Font(name=FONT, size=10, bold=True, color=WHITE)
        inp.ws[f"{col}22"].fill = HEADER

    inp.section(54, "Costs, exit and returns")
    inp.row_input(55, "Transaction costs (advisory, legal, other)", A["transaction_costs"], USD,
                  "txn_costs", ASSUME)
    inp.row_input(56, "Financing fees", A["financing_fees"], USD, "fin_fees", ASSUME + " ~2% of loan.")
    inp.row_input(57, "Exit costs (% of exit EV)", 0.01, PCT, "exit_cost", ASSUME)
    inp.row_input(58, "Exit multiple minus entry multiple (x)", 0.0, MULT, "mult_delta",
                  ASSUME + " 0 = exit at the entry multiple (no expansion).", key=True)
    inp.row_input(59, "Holding period (years)", A["holding_years"], "0", "years",
                  "Entry 1 Jan 2025 pro forma (actual close 26 Aug 2025), exit 31 Dec 2029.")
    inp.row_input(60, "Target IRR", A["target_irr"], PCT, "target_irr", ASSUME, key=True)

    inp.section(62, "Valuation ranges used by the seller's adviser (BofA)")
    bf = case.BOFA
    inp.row_input(63, "Trading comps EV / 2025E EBITDA, low", bf["trading_comps"]["ev_ebitda_2025"][0],
                  MULT, "tc25_lo", PROXY + " Peers: Clarivate, Informa, IQVIA, ZoomInfo.")
    inp.row_input(64, "Trading comps EV / 2025E EBITDA, high", bf["trading_comps"]["ev_ebitda_2025"][1],
                  MULT, "tc25_hi", PROXY)
    inp.row_input(65, "Trading comps EV / 2026E EBITDA, low", bf["trading_comps"]["ev_ebitda_2026"][0],
                  MULT, "tc26_lo", PROXY)
    inp.row_input(66, "Trading comps EV / 2026E EBITDA, high", bf["trading_comps"]["ev_ebitda_2026"][1],
                  MULT, "tc26_hi", PROXY)
    inp.row_input(67, "Precedent transactions EV / LTM EBITDA, low", bf["precedents"]["ev_ltm_ebitda"][0],
                  MULT, "pt_lo", PROXY + " 10 deals 2019-2025, mean 9.6x, median 8.8x.")
    inp.row_input(68, "Precedent transactions EV / LTM EBITDA, high", bf["precedents"]["ev_ltm_ebitda"][1],
                  MULT, "pt_hi", PROXY)
    inp.row_input(69, "DCF discount rate, low", bf["dcf"]["wacc"][0], PCT2, "w_lo", PROXY)
    inp.row_input(70, "DCF discount rate, high", bf["dcf"]["wacc"][1], PCT2, "w_hi", PROXY)
    inp.row_input(71, "DCF perpetuity growth, low", bf["dcf"]["perpetuity_growth"][0], PCT2, "g_lo", PROXY)
    inp.row_input(72, "DCF perpetuity growth, high", bf["dcf"]["perpetuity_growth"][1], PCT2, "g_hi",
                  PROXY)
    inp.row_input(73, "DCF base discount rate", 0.105, PCT2, "w_base", ASSUME + " Mid-point of BofA range.",
                  key=True)
    inp.row_input(74, "DCF base perpetuity growth", 0.0225, PCT2, "g_base",
                  ASSUME + " Mid-point of BofA range.", key=True)
    # published per-share results, for the football field
    pub = [("tc25", bf["trading_comps"]["per_share_2025"]), ("tc26", bf["trading_comps"]["per_share_2026"]),
           ("pt", bf["precedents"]["per_share"]), ("dcfb", bf["dcf"]["per_share"])]
    inp.label("A76", "BofA published per-share ranges ($)", bold=True)
    for k, (nm, (lo, hi)) in enumerate(pub):
        rr = 77 + k
        inp.label(f"A{rr}", {"tc25": "  Trading comps, 2025E", "tc26": "  Trading comps, 2026E",
                             "pt": "  Precedent transactions", "dcfb": "  DCF"}[nm])
        inp.put(f"B{rr}", lo, PRICE, f"{nm}_pub_lo", "input", PROXY)
        inp.put(f"C{rr}", hi, PRICE, f"{nm}_pub_hi", "input", PROXY)

    # ======================================================== DCF
    d = Sheet(wb, "DCF", {"A": 40, "B": 13, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12})
    d.title_bar("Discounted cash flow", "Mid-year convention, valuation date 31 Dec 2024, "
                "Gordon terminal value on 2029 cash flow (the seller adviser's stated method).")
    d.header(4, ["USD m", "", *[str(y) for y in years]])
    d.label("A5", "Unlevered free cash flow (selected case)")
    d.label("A6", "Period (mid-year)")
    d.label("A7", "Discount factor")
    d.label("A8", "Present value")
    for j, col in enumerate(ycols):
        d.put(f"{col}5", f"={d.ref(f'ufcf_{j}')}", USD, kind="link")
        d.put(f"{col}6", j + 0.5, "0.0", kind="input", note="Mid-year convention." if j == 0 else None)
        d.put(f"{col}7", f"=1/(1+{d.ref('w_base')})^{col}6", "0.000")
        d.put(f"{col}8", f"={col}5*{col}7", USD)
    rows_ = [("Discount rate", f"={d.ref('w_base')}", PCT2, "dcf_w", "link"),
             ("Perpetuity growth", f"={d.ref('g_base')}", PCT2, "dcf_g", "link"),
             ("Sum of PV of explicit cash flows", "=SUM(C8:G8)", USD, "dcf_pv", "formula"),
             ("Terminal value at end of 2029", "=G5*(1+B11)/(B10-B11)", USD, "dcf_tv", "formula"),
             ("PV of terminal value", "=B13/(1+B10)^5", USD, "dcf_pvtv", "formula"),
             ("Enterprise value", "=B12+B14", USD, "dcf_ev", "formula"),
             ("Terminal value share of EV", "=B14/B15", PCT, None, "formula"),
             ("Implied exit EV / 2029 EBITDA", f"=B13/{d.ref('ebitda_4')}", MULT, None, "formula"),
             ("Less: deductions (net debt and other claims)", f"=-{d.ref('deductions')}", USD, None, "link"),
             ("Equity value", "=B15+B18", USD, "dcf_eq", "formula"),
             ("Value per share ($)", f"=B19/{d.ref('shares')}", PRICE, "dcf_px", "formula"),
             ("Premium / (discount) of offer to DCF value", f"={d.ref('price')}/B20-1", PCT, None, "formula")]
    for k, (lab, formula, fmt, nm, kind) in enumerate(rows_):
        rr = 10 + k
        d.label(f"A{rr}", lab, bold=(nm in ("dcf_ev", "dcf_px")))
        d.put(f"B{rr}", formula, fmt, nm, kind, bold=(nm in ("dcf_ev", "dcf_px")))
    d.section(23, "Value per share ($): discount rate (rows) x perpetuity growth (columns)")
    rates = [0.095, 0.100, 0.105, 0.110, 0.115]
    growths = [0.0200, 0.0213, 0.0225, 0.0238, 0.0250]
    for j, g in enumerate(growths):
        d.put(f"{ycols[j]}24", g, PCT2, kind="input")
    for i_, w in enumerate(rates):
        rr = 25 + i_
        d.put(f"B{rr}", w, PCT2, kind="input")
        for j, col in enumerate(ycols):
            formula = (f"=(SUMPRODUCT($C$5:$G$5/(1+$B{rr})^$C$6:$G$6)"
                       f"+$G$5*(1+{col}$24)/($B{rr}-{col}$24)/(1+$B{rr})^5"
                       f"-{d.ref('deductions')})/{d.ref('shares')}")
            d.put(f"{col}{rr}", formula, PRICE, f"dcfgrid_{i_}_{j}")
    d.label("A31", "Range of this grid ($)")
    d.put("B31", "=MIN(C25:G29)", PRICE, "dcf_grid_lo")
    d.put("C31", "=MAX(C25:G29)", PRICE, "dcf_grid_hi")
    d.label("A32", "BofA published DCF range ($)")
    d.put("B32", f"={d.ref('dcfb_pub_lo')}", PRICE, kind="link")
    d.put("C32", f"={d.ref('dcfb_pub_hi')}", PRICE, kind="link")
    d.label("A34", "Note: BofA used a 'normalized' 2029 cash flow for the terminal value that the "
            "proxy does not disclose; on reported 2029 UFCF this grid sits below BofA's range.",
            italic=True, size=9)

    # ======================================================== Multiples
    m = Sheet(wb, "Multiples", {"A": 40, "B": 12, "C": 12, "D": 14, "E": 14, "F": 14, "G": 14})
    m.title_bar("Trading comparables and precedent transactions",
                "Seller adviser's multiple ranges applied through the same net debt bridge.")
    m.header(4, ["Method", "Low (x)", "High (x)", "EBITDA", "Per share low", "Per share high",
                 "BofA published"])
    specs = [("Trading comps, EV / 2025E EBITDA", "tc25_lo", "tc25_hi", "ebitda_0", "tc25"),
             ("Trading comps, EV / 2026E EBITDA", "tc26_lo", "tc26_hi", "ebitda_1", "tc26"),
             ("Precedent transactions, EV / LTM EBITDA", "pt_lo", "pt_hi", "ltm_ebitda", "pt")]
    for k, (lab, lo, hi, eb, nm) in enumerate(specs):
        rr = 5 + k
        m.label(f"A{rr}", lab)
        m.put(f"B{rr}", f"={m.ref(lo)}", MULT, kind="link")
        m.put(f"C{rr}", f"={m.ref(hi)}", MULT, kind="link")
        m.put(f"D{rr}", f"={m.ref(eb)}", USD, kind="link")
        m.put(f"E{rr}", f"=(B{rr}*D{rr}-{m.ref('deductions')})/{m.ref('shares')}", PRICE, f"{nm}_lo")
        m.put(f"F{rr}", f"=(C{rr}*D{rr}-{m.ref('deductions')})/{m.ref('shares')}", PRICE, f"{nm}_hi")
        m.put(f"G{rr}", f'=TEXT({m.ref(nm + "_pub_lo")},"$0.00")&" - "&TEXT({m.ref(nm + "_pub_hi")},"$0.00")',
              None, kind="link")
    m.section(9, "What Clearlake paid")
    paid = [("Enterprise value at offer", f"={m.ref('price')}*{m.ref('shares')}+{m.ref('deductions')}",
             USD, "ev_offer"),
            ("EV / 2024 Adjusted EBITDA (LTM)", f"=B10/{m.ref('ltm_ebitda')}", MULT, "mult_ltm"),
            ("EV / 2025E Adjusted EBITDA", f"=B10/{m.ref('ebitda_0')}", MULT, None),
            ("EV / 2026E Adjusted EBITDA", f"=B10/{m.ref('ebitda_1')}", MULT, None),
            ("Premium to unaffected price", f"={m.ref('price')}/{m.ref('unaffected')}-1", PCT, None),
            ("Discount to 52-week high", f"={m.ref('price')}/{m.ref('high52')}-1", PCT, None)]
    for k, (lab, formula, fmt, nm) in enumerate(paid):
        m.label(f"A{10 + k}", lab)
        m.put(f"B{10 + k}", formula, fmt, nm)

    # ======================================================== LBO
    lb = Sheet(wb, "LBO", {"A": 44, "B": 13, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12, "H": 4,
                           "I": 30, "J": 12})
    lb.title_bar("Leveraged buyout: Clearlake / Dun & Bradstreet",
                 "Entry 1 Jan 2025 pro forma; interest on opening balances (no circularity).")
    lb.section(4, "Sources and uses", 10)
    lb.header(5, ["Uses", "USD m"])
    lb.header(5, ["Sources", "USD m"], start_col=9)
    uses = [("Equity purchase price", f"={lb.ref('price')}*{lb.ref('shares')}", "u_eq"),
            ("Refinance existing debt", f"={lb.ref('gross_debt')}", "u_refi"),
            ("Transaction costs", f"={lb.ref('txn_costs')}", "u_txn"),
            ("Financing fees", f"={lb.ref('fin_fees')}", "u_fin"),
            ("Original issue discount", f"={lb.ref('tl')}*{lb.ref('oid')}", "u_oid")]
    for k, (lab, formula, nm) in enumerate(uses):
        lb.label(f"A{6 + k}", lab)
        lb.put(f"B{6 + k}", formula, USD, nm, "link")
    lb.label("A11", "Total uses", bold=True)
    lb.put("B11", "=SUM(B6:B10)", USD, "uses", bold=True)
    lb.label("I6", "Term loan")
    lb.put("J6", f"={lb.ref('tl')}", USD, "s_tl", "link")
    lb.label("I7", "Balance sheet cash")
    lb.put("J7", f"={lb.ref('cash')}-{lb.ref('min_cash')}", USD, "s_cash")
    lb.label("I8", "Sponsor equity (plug)", bold=True)
    lb.put("J8", "=B11-J6-J7", USD, "equity_in", bold=True, key=True)
    lb.label("I9", "Total sources", bold=True)
    lb.put("J9", "=SUM(J6:J8)", USD, "sources", bold=True)
    lb.label("I10", "Equity share of capital")
    lb.put("J10", "=J8/(J8+J6)", PCT)

    lb.section(13, "Entry", 10)
    entry = [("Enterprise value paid (incl. claims kept in place)",
              f"=B6+B7-{lb.ref('cash')}+{lb.ref('other_claims')}", USD, "entry_ev"),
             ("Entry multiple, EV / LTM EBITDA", f"=B14/{lb.ref('ltm_ebitda')}", MULT2, "entry_mult"),
             ("Net debt at close (term loan less minimum cash)", f"=J6-{lb.ref('min_cash')}", USD,
              "entry_nd"),
             ("Net leverage at close, x LTM EBITDA", f"=B16/{lb.ref('ltm_ebitda')}", MULT, None)]
    for k, (lab, formula, fmt, nm) in enumerate(entry):
        lb.label(f"A{14 + k}", lab)
        lb.put(f"B{14 + k}", formula, fmt, nm)

    lb.section(19, "Debt schedule and cash flow", 10)
    lb.header(20, ["USD m", "Close", *[str(y) for y in years]])
    labels = ["Adjusted EBITDA", "Unlevered free cash flow", "SOFR", "All-in rate",
              "Opening term loan", "Opening revolver", "Opening cash", "Cash interest",
              "Revolver commitment fee", "Deductible interest (capped)", "Tax shield on interest",
              "Cash flow available for debt service", "Mandatory amortisation",
              "Revolver repayment", "Cash sweep", "Change in cash before revolver draw",
              "Revolver draw", "Closing term loan", "Closing revolver", "Closing cash",
              "Net debt", "Net leverage (x EBITDA)", "Interest cover (EBITDA / interest)"]
    R = {lab: 21 + k for k, lab in enumerate(labels)}
    for lab, rr in R.items():
        lb.label(f"A{rr}", lab, bold=lab in ("Cash flow available for debt service", "Net debt"))
    lb.put(f"B{R['Closing term loan']}", "=J6", USD, kind="link")
    lb.put(f"B{R['Closing revolver']}", 0, USD, kind="input", note="Revolver undrawn at close.")
    lb.put(f"B{R['Closing cash']}", f"={lb.ref('min_cash')}", USD, kind="link")
    for j, col in enumerate(ycols):
        prev = "B" if j == 0 else ycols[j - 1]
        rr = R
        lb.put(f"{col}{rr['Adjusted EBITDA']}", f"={lb.ref(f'ebitda_{j}')}", USD, kind="link")
        lb.put(f"{col}{rr['Unlevered free cash flow']}", f"={lb.ref(f'ufcf_{j}')}", USD, kind="link")
        lb.put(f"{col}{rr['SOFR']}", f"={lb.ref(f'sofr_{j}')}", PCT2, kind="link")
        lb.put(f"{col}{rr['All-in rate']}", f"={col}{rr['SOFR']}+{lb.ref('spread')}", PCT2)
        lb.put(f"{col}{rr['Opening term loan']}", f"={prev}{rr['Closing term loan']}", USD)
        lb.put(f"{col}{rr['Opening revolver']}", f"={prev}{rr['Closing revolver']}", USD)
        lb.put(f"{col}{rr['Opening cash']}", f"={prev}{rr['Closing cash']}", USD)
        lb.put(f"{col}{rr['Cash interest']}",
               f"=({col}{rr['Opening term loan']}+{col}{rr['Opening revolver']})*{col}{rr['All-in rate']}", USD)
        lb.put(f"{col}{rr['Revolver commitment fee']}",
               f"=({lb.ref('rcf')}-{col}{rr['Opening revolver']})*{lb.ref('rcf_fee')}", USD1)
        lb.put(f"{col}{rr['Deductible interest (capped)']}",
               f"=MIN({col}{rr['Cash interest']},{lb.ref('int_cap')}*{col}{rr['Adjusted EBITDA']})", USD)
        lb.put(f"{col}{rr['Tax shield on interest']}",
               f"={col}{rr['Deductible interest (capped)']}*{lb.ref('tax')}", USD1)
        lb.put(f"{col}{rr['Cash flow available for debt service']}",
               f"={col}{rr['Unlevered free cash flow']}-{col}{rr['Cash interest']}"
               f"-{col}{rr['Revolver commitment fee']}+{col}{rr['Tax shield on interest']}", USD, bold=True)
        lb.put(f"{col}{rr['Mandatory amortisation']}",
               f"=MIN({col}{rr['Opening term loan']},{lb.ref('amort')}*$J$6)", USD)
        lb.put(f"{col}{rr['Revolver repayment']}",
               f"=MIN({col}{rr['Opening revolver']},MAX({col}{rr['Cash flow available for debt service']}"
               f"-{col}{rr['Mandatory amortisation']},0))", USD)
        excess = (f"({col}{rr['Cash flow available for debt service']}-{col}{rr['Mandatory amortisation']}"
                  f"-{col}{rr['Revolver repayment']})")
        lb.put(f"{col}{rr['Cash sweep']}",
               f"=MIN({col}{rr['Opening term loan']}-{col}{rr['Mandatory amortisation']},"
               f"MAX({excess},0)*{lb.ref('sweep')})", USD)
        lb.put(f"{col}{rr['Change in cash before revolver draw']}", f"={excess}-{col}{rr['Cash sweep']}", USD)
        lb.put(f"{col}{rr['Revolver draw']}",
               f"=MAX(0,{lb.ref('min_cash')}-({col}{rr['Opening cash']}"
               f"+{col}{rr['Change in cash before revolver draw']}))", USD)
        lb.put(f"{col}{rr['Closing term loan']}",
               f"={col}{rr['Opening term loan']}-{col}{rr['Mandatory amortisation']}-{col}{rr['Cash sweep']}",
               USD, f"tl_close_{j}")
        lb.put(f"{col}{rr['Closing revolver']}",
               f"={col}{rr['Opening revolver']}-{col}{rr['Revolver repayment']}+{col}{rr['Revolver draw']}",
               USD)
        lb.put(f"{col}{rr['Closing cash']}",
               f"={col}{rr['Opening cash']}+{col}{rr['Change in cash before revolver draw']}"
               f"+{col}{rr['Revolver draw']}", USD, f"cash_close_{j}")
        lb.put(f"{col}{rr['Net debt']}",
               f"={col}{rr['Closing term loan']}+{col}{rr['Closing revolver']}-{col}{rr['Closing cash']}",
               USD, f"nd_{j}", bold=True)
        lb.put(f"{col}{rr['Net leverage (x EBITDA)']}",
               f"={col}{rr['Net debt']}/{col}{rr['Adjusted EBITDA']}", MULT, f"lev_{j}")
        lb.put(f"{col}{rr['Interest cover (EBITDA / interest)']}",
               f"=IF({col}{rr['Cash interest']}>0,{col}{rr['Adjusted EBITDA']}/{col}{rr['Cash interest']},0)",
               MULT, f"cover_{j}")

    lb.section(46, "Exit and returns", 10)
    ex = [("Exit multiple, EV / 2029 EBITDA", f"=B15+{lb.ref('mult_delta')}", MULT2, "exit_mult"),
          ("Exit enterprise value", "=B47*G21", USD, "exit_ev"),
          ("Less: net debt at exit", "=-G41", USD, None),
          ("Less: other claims", f"=-{lb.ref('other_claims')}", USD, None),
          ("Less: exit costs", f"=-B48*{lb.ref('exit_cost')}", USD, None),
          ("Exit equity value", "=SUM(B48:B51)", USD, "exit_eq"),
          ("Sponsor equity invested", "=J8", USD, None),
          ("MOIC", "=B52/B53", MULT2, "moic"),
          ("IRR", f"=B54^(1/{lb.ref('years')})-1", PCT, "irr")]
    for k, (lab, formula, fmt, nm) in enumerate(ex):
        lb.label(f"A{47 + k}", lab, bold=nm in ("moic", "irr", "exit_eq"))
        lb.put(f"B{47 + k}", formula, fmt, nm, bold=nm in ("moic", "irr"), key=nm == "irr")

    lb.section(57, "Value creation bridge (sums to the equity gain)", 10)
    br = [("EBITDA growth x entry multiple", f"=(G21-{lb.ref('ltm_ebitda')})*B15", "vb_growth"),
          ("Multiple expansion x exit EBITDA", "=(B47-B15)*G21", "vb_mult"),
          ("Debt paydown and cash build", "=B16-G41", "vb_debt"),
          ("Fees and costs", "=-(B8+B9+B10)+B51", "vb_fees")]
    for k, (lab, formula, nm) in enumerate(br):
        lb.label(f"A{58 + k}", lab)
        lb.put(f"B{58 + k}", formula, USD, nm)
        lb.put(f"C{58 + k}", f"=B{58 + k}/$B$62", PCT)
    lb.label("A62", "Total equity gain", bold=True)
    lb.put("B62", "=SUM(B58:B61)", USD, "vb_total", bold=True)
    lb.label("A63", "Check: exit equity less equity invested")
    lb.put("B63", "=B52-B53", USD, "gain_check")

    lb.section(65, "What had to be true", 10)
    wt = [("Maximum price for target IRR, at this exit multiple ($)",
           f"=(B52/(1+{lb.ref('target_irr')})^{lb.ref('years')}-(J8-B6))/{lb.ref('shares')}", PRICE, "max_px"),
          ("Exit multiple needed for target IRR (x)",
           (f"=((B53*(1+{lb.ref('target_irr')})^{lb.ref('years')}+G41+{lb.ref('other_claims')})"
            f"/(1-{lb.ref('exit_cost')}))/G21"), MULT2, "req_mult"),
          ("2029 EBITDA needed for target IRR at the exit multiple",
           (f"=((B53*(1+{lb.ref('target_irr')})^{lb.ref('years')}+G41+{lb.ref('other_claims')})"
            f"/(1-{lb.ref('exit_cost')}))/B47"), USD, "req_ebitda"),
          ("Peak net leverage (x)", "=MAX(C42:G42)", MULT, "peak_lev"),
          ("Lowest interest cover (x)", "=MIN(C43:G43)", MULT, "min_cover")]
    for k, (lab, formula, fmt, nm) in enumerate(wt):
        lb.label(f"A{66 + k}", lab)
        lb.put(f"B{66 + k}", formula, fmt, nm)
    lb.label("A72", "Note: 2029 EBITDA needed holds 2029 net debt fixed; higher EBITDA would also "
             "reduce debt, so this is a conservative hurdle.", italic=True, size=9)

    # ======================================================== Sensitivity
    s = Sheet(wb, "Sensitivity", {"A": 30, "B": 11, "C": 11, "D": 11, "E": 11, "F": 11, "G": 11,
                                  "H": 11})
    s.title_bar("Returns sensitivity",
                "Debt is fixed, so exit equity does not depend on the price paid; each cell is exact.")
    prices = [7.50, 8.00, 8.50, 9.00, 9.15, 9.50, 10.00, 10.50]
    mults = [6.5, 7.5, 8.34, 9.0, 10.0]
    mcols = ["C", "D", "E", "F", "G"]

    def grid(top: int, title: str, cell_formula, fmt: str):
        s.section(top, title)
        s.label(f"A{top + 1}", "Price per share (rows) x exit multiple (columns)", italic=True, size=9)
        for j, mv in enumerate(mults):
            s.put(f"{mcols[j]}{top + 1}", mv, MULT2, kind="input")
        for i_, pv in enumerate(prices):
            rr = top + 2 + i_
            s.put(f"B{rr}", pv, PRICE, kind="input")
            for j, col in enumerate(mcols):
                s.put(f"{col}{rr}", cell_formula(f"$B{rr}", f"{col}${top + 1}"), fmt,
                      f"{title[:4]}_{i_}_{j}")

    exit_eq = (lambda mv: f"({mv}*{s.ref('ebitda_4')}*(1-{s.ref('exit_cost')})"
               f"-{s.ref('nd_4')}-{s.ref('other_claims')})")
    eq_in = (lambda pv: f"({pv}*{s.ref('shares')}+{s.ref('equity_in')}-{s.ref('u_eq')})")
    grid(4, "IRR", lambda pv, mv: f"=({exit_eq(mv)}/{eq_in(pv)})^(1/{s.ref('years')})-1", PCT)
    grid(16, "MOIC", lambda pv, mv: f"={exit_eq(mv)}/{eq_in(pv)}", MULT2)
    s.section(28, "Maximum price per share by target IRR (rows) and exit multiple (columns)")
    for j, mv in enumerate(mults):
        s.put(f"{mcols[j]}29", mv, MULT2, kind="input")
    for i_, t in enumerate([0.15, 0.20, 0.25]):
        rr = 30 + i_
        s.put(f"B{rr}", t, PCT, kind="input")
        for j, col in enumerate(mcols):
            s.put(f"{col}{rr}", f"=({exit_eq(f'{col}$29')}/(1+$B{rr})^{s.ref('years')}"
                  f"-({s.ref('equity_in')}-{s.ref('u_eq')}))/{s.ref('shares')}", PRICE, f"maxpx_{i_}_{j}")
    s.label("A34", "8.34x is the entry multiple paid at $9.15 (EV / 2024 Adjusted EBITDA).",
            italic=True, size=9)

    # ======================================================== Football field
    ff = Sheet(wb, "Football Field", {"A": 40, "B": 12, "C": 12, "D": 12})
    ff.title_bar("Valuation summary ($ per share)", "Offer price: $9.15. Bars show low to high.")
    ff.header(4, ["Method", "Low", "High", "Width"])
    bars = [("52-week trading range", "low52", "high52"),
            ("Trading comps, 2025E (this model)", "tc25_lo", "tc25_hi"),
            ("Trading comps, 2026E (this model)", "tc26_lo", "tc26_hi"),
            ("Precedent transactions (this model)", "pt_lo", "pt_hi"),
            ("DCF, BofA published", "dcfb_pub_lo", "dcfb_pub_hi"),
            ("DCF, this model", "dcf_grid_lo", "dcf_grid_hi"),
            ("LBO, max price at 25% to 15% IRR", "maxpx_2_2", "maxpx_0_2")]
    for k, (lab, lo, hi) in enumerate(bars):
        rr = 5 + k
        ff.label(f"A{rr}", lab)
        ff.put(f"B{rr}", f"={ff.ref(lo)}", PRICE, kind="link")
        ff.put(f"C{rr}", f"={ff.ref(hi)}", PRICE, kind="link")
        ff.put(f"D{rr}", f"=C{rr}-B{rr}", PRICE)
    ff.label("A13", "Offer price", bold=True)
    ff.put("B13", f"={ff.ref('price')}", PRICE, kind="link", bold=True)
    ch = BarChart()
    ch.type, ch.grouping, ch.overlap = "bar", "stacked", 100
    ch.title = "Valuation ranges vs $9.15 offer ($ per share)"
    ch.add_data(Reference(ff.ws, min_col=2, min_row=4, max_row=11), titles_from_data=True)
    ch.add_data(Reference(ff.ws, min_col=4, min_row=4, max_row=11), titles_from_data=True)
    ch.set_categories(Reference(ff.ws, min_col=1, min_row=5, max_row=11))
    ch.series[0].graphicalProperties.noFill = True
    ch.series[0].graphicalProperties.line.noFill = True
    ch.series[1].graphicalProperties.solidFill = "2F6F73"
    ch.legend = None
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.y_axis.scaling.min = 5
    ch.y_axis.scaling.max = 14
    ch.y_axis.number_format = '$0'
    ch.x_axis.scaling.orientation = "maxMin"
    ch.title.overlay = False
    ch.height, ch.width = 9, 18
    ff.ws.add_chart(ch, "F4")

    # ======================================================== Bids
    bd = Sheet(wb, "Bid History", {"A": 13, "B": 12, "C": 10, "D": 10, "E": 52})
    bd.title_bar("How the price was set", "From the proxy's Background of the Merger.")
    bd.header(4, ["Date", "Bidder", "Low ($)", "High ($)", "Note"])
    for k, (dt, who, lo, hi, note) in enumerate(case.BIDS):
        rr = 5 + k
        bd.put(f"A{rr}", dt, None, kind="input", note=PROXY if k == 0 else None)
        bd.put(f"B{rr}", who, None, kind="input")
        bd.put(f"C{rr}", lo, PRICE, kind="input")
        bd.put(f"D{rr}", hi, PRICE, kind="input")
        bd.put(f"E{rr}", note, None, kind="input")
    last = 5 + len(case.BIDS)
    bd.label(f"A{last + 1}", "Fall from first sponsor indication to agreed price", bold=True)
    bd.put(f"D{last + 1}", f"=D{last - 1}/D6-1", PCT)

    # ======================================================== VC
    vc = Sheet(wb, "VC", {"A": 40, "B": 12, "C": 12, "D": 14, "E": 14, "F": 14})
    vc.title_bar("Venture capital: from pipeline to decision",
                 "Illustrative early-stage assumptions; not data on any real company.")
    vc.section(4, "Pipeline funnel")
    vc.header(5, ["Stage", "Conversion", "Companies"])
    from pevc.vc import FUNNEL_STAGES
    vc.row_input(6, "Companies sourced per year", 2000, "#,##0", "vc_sourced", ASSUME)
    for k, (stage, conv) in enumerate(FUNNEL_STAGES[1:]):
        rr = 7 + k
        vc.label(f"A{rr}", stage)
        vc.put(f"B{rr}", conv, PCT, kind="input")
        prev = "B6" if k == 0 else f"C{rr - 1}"
        vc.put(f"C{rr}", f"={prev}*B{rr}", "#,##0.0", f"vc_stage_{k}")
    vc.label("A12", "Overall conversion, sourced to invested")
    vc.put("B12", "=C11/B6", PCT2, "vc_conv")

    vc.section(14, "VC method: maximum pre-money valuation")
    vcm = [("Expected exit value (USD m)", 500, "#,##0", "vc_exit"),
           ("Target gross multiple (x)", 10, MULT, "vc_mult"),
           ("Investment this round (USD m)", 5, "#,##0.0", "vc_inv"),
           ("Dilution from future rounds", 0.40, PCT, "vc_dil")]
    for k, (lab, val, fmt, nm) in enumerate(vcm):
        vc.row_input(15 + k, lab, val, fmt, nm, ASSUME)
    vc.label("A19", "Post-money today = exit value x retention / multiple", bold=True)
    vc.put("B19", "=B15*(1-B18)/B16", "#,##0.0", "vc_post", bold=True)
    vc.label("A20", "Pre-money today", bold=True)
    vc.put("B20", "=B19-B17", "#,##0.0", "vc_pre", bold=True, key=True)
    vc.label("A21", "Ownership at entry / at exit")
    vc.put("B21", "=B17/B19", PCT, "vc_own")
    vc.put("C21", "=B21*(1-B18)", PCT)

    vc.section(23, "Liquidation preference waterfall (investor proceeds, USD m)")
    vc.row_input(24, "Preferred invested (USD m)", 20, "#,##0", "wf_inv", ASSUME)
    vc.row_input(25, "As-converted ownership", 0.25, PCT, "wf_own", ASSUME)
    vc.row_input(26, "Preference multiple (x)", 1.0, MULT, "wf_pref", ASSUME)
    vc.header(27, ["Exit value", "", "", "Non-participating", "Participating", "Common (non-part.)"])
    for k, evv in enumerate([10, 20, 40, 80, 120, 200, 400]):
        rr = 28 + k
        vc.put(f"A{rr}", evv, "#,##0", kind="input")
        pref = f"MIN(A{rr},$B$26*$B$24)"
        vc.put(f"D{rr}", f"=MAX({pref},$B$25*A{rr})", "#,##0.0", f"wf_np_{k}")
        vc.put(f"E{rr}", f"={pref}+$B$25*MAX(A{rr}-{pref},0)", "#,##0.0", f"wf_p_{k}")
        vc.put(f"F{rr}", f"=A{rr}-D{rr}", "#,##0.0")
    vc.label("A36", "Non-participating preferred converts once its share of the exit exceeds the "
             "preference: here above $80m (20 / 25%).", italic=True, size=9)

    # ======================================================== Checks
    ck = Sheet(wb, "Checks", {"A": 56, "B": 14, "C": 10})
    ck.title_bar("Model integrity checks", "All checks must read OK.")
    ck.header(4, ["Check", "Difference", "Status"])
    checks = [("Sources equal uses", f"={ck.ref('sources')}-{ck.ref('uses')}"),
              ("Value bridge equals equity gain", f"={ck.ref('vb_total')}-{ck.ref('gain_check')}"),
              ("Term loan never negative", f"=MIN(0,{', '.join(ck.ref(f'tl_close_{j}') for j in range(5))})"),
              ("Cash never below minimum",
               f"=MIN(0,MIN({', '.join(ck.ref(f'cash_close_{j}') for j in range(5))})-{ck.ref('min_cash')}+0.0001)"),
              ("Max-price formula returns target IRR at the max price",
               (f"=(({ck.ref('exit_eq')})/({ck.ref('max_px')}*{ck.ref('shares')}+{ck.ref('equity_in')}"
                f"-{ck.ref('u_eq')}))^(1/{ck.ref('years')})-1-{ck.ref('target_irr')}"))]
    for k, (lab, formula) in enumerate(checks):
        rr = 5 + k
        ck.label(f"A{rr}", lab)
        ck.put(f"B{rr}", formula, "0.000000")
        ck.put(f"C{rr}", f'=IF(ABS(B{rr})<0.001,"OK","ERROR")')
    ck.label("A11", "Overall", bold=True)
    ck.put("C11", '=IF(COUNTIF(C5:C9,"OK")=5,"OK","ERROR")', None, "overall_check", bold=True)

    # ======================================================== Cover (filled last: links)
    cv.title_bar("Dun & Bradstreet take-private by Clearlake Capital (2025)",
                 "LBO, DCF and multiples on public data. Built by Simone Genna; generated by "
                 "pevc.excel_model (Python) so Excel and code stay identical.")
    summary = [("Offer price ($ per share)", f"={cv.ref('price')}", PRICE),
               ("Enterprise value paid (USD m)", f"={cv.ref('ev_offer')}", USD),
               ("EV / 2024 Adjusted EBITDA", f"={cv.ref('mult_ltm')}", MULT),
               ("Sponsor equity (USD m)", f"={cv.ref('equity_in')}", USD),
               ("Net leverage at close (x LTM EBITDA)", f"={cv.ref('entry_nd')}/{cv.ref('ltm_ebitda')}", MULT),
               ("IRR, selected case", f"={cv.ref('irr')}", PCT),
               ("MOIC, selected case", f"={cv.ref('moic')}", MULT2),
               ("Maximum price for target IRR ($)", f"={cv.ref('max_px')}", PRICE),
               ("DCF value per share, base ($)", f"={cv.ref('dcf_px')}", PRICE),
               ("Integrity checks", f"={cv.ref('overall_check')}", None)]
    cv.section(4, "Key outputs (live)", 2)
    for k, (lab, formula, fmt) in enumerate(summary):
        cv.label(f"A{5 + k}", lab)
        cv.put(f"B{5 + k}", formula, fmt, kind="link")
    cv.section(16, "How to use", 2)
    guide = ["Change only blue cells on 'Inputs'. Yellow cells are the main levers.",
             "Inputs!B23 switches the operating case: 1 March, 2 September, 3 Downside.",
             "Inputs!B58 sets multiple expansion at exit; Inputs!C52:G52 the SOFR path.",
             "Hover over any blue input to see its source.",
             "Colours: blue input, black formula, green link to another sheet."]
    for k, t in enumerate(guide):
        cv.label(f"A{17 + k}", f"{k + 1}.")
        cv.label(f"B{17 + k}", t)
    cv.section(23, "Sheets", 2)
    for k, (nm, desc) in enumerate([
            ("Inputs", "All inputs with sources; case selector"),
            ("DCF", "Mid-year DCF and discount rate x growth grid"),
            ("Multiples", "Trading comps, precedents, multiples paid"),
            ("LBO", "Sources and uses, debt schedule, returns, value bridge, what had to be true"),
            ("Sensitivity", "IRR, MOIC and maximum price grids"),
            ("Football Field", "Valuation summary with chart"),
            ("Bid History", "How the price fell from $12.00 to $9.15"),
            ("VC", "Funnel, VC method and liquidation preference waterfall"),
            ("Checks", "Integrity checks")]):
        cv.label(f"A{24 + k}", nm, bold=True)
        cv.label(f"B{24 + k}", desc)
    cv.section(34, "Sources", 2)
    for k, t in enumerate([f"Proxy statement (DEFM14A): {case.PROXY_URL}",
                           f"Deal announcement, 24 Mar 2025: {case.ANNOUNCEMENT_URL}",
                           f"Closing announcement, 26 Aug 2025: {case.CLOSING_URL}",
                           "Term loan terms: Bloomberg, 21-23 May 2025 (press reports)"]):
        cv.label(f"A{35 + k}", t, size=9)

    for ws in wb.worksheets:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.sheet_properties.tabColor = {"Cover": NAVY, "Inputs": "0000FF", "Checks": "008000"}.get(
            ws.title, "9AA5B1")
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None and c.font.name != FONT:
                    c.font = Font(name=FONT, size=c.font.size or 10, bold=c.font.bold,
                                  italic=c.font.italic, color=c.font.color)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


if __name__ == "__main__":
    print(build())
