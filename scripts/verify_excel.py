"""Recalculate the Excel model with LibreOffice and compare it with the Python model.

    python scripts/verify_excel.py

Exits non-zero if any formula errors out or any key output differs from Python.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from openpyxl import load_workbook

from pevc import case_dnb as c
from pevc.excel_model import OUT, Sheet, build
from pevc.lbo import LBOInputs, max_price, required_exit_multiple, run
from pevc.valuation import Bridge, dcf_ev, multiple_range
from pevc.vc import vc_method


def recalculate(path: Path) -> Path:
    """Open and re-save with LibreOffice so every formula gets a cached value."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        sys.exit("LibreOffice not found")
    out_dir = Path(tempfile.mkdtemp())
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                    "--outdir", str(out_dir), str(path)], check=True, capture_output=True, timeout=180)
    return out_dir / path.name


def expected() -> dict[str, float]:
    i, b = LBOInputs(), Bridge()
    r = run(i)
    ufcf = c.PROJECTIONS["March"]["ufcf"]
    return {
        "dcf_px": b.per_share(dcf_ev(ufcf, 0.105, 0.0225)["ev"]),
        "dcfgrid_0_0": b.per_share(dcf_ev(ufcf, 0.095, 0.02)["ev"]),
        "dcfgrid_4_4": b.per_share(dcf_ev(ufcf, 0.115, 0.025)["ev"]),
        "tc25_lo": multiple_range(970, 7.4, 9.0)[0],
        "pt_hi": multiple_range(927, 7.0, 9.5)[1],
        "ev_offer": b.enterprise_value(9.15),
        "equity_in": r["sponsor_equity"], "entry_mult": r["entry_multiple"],
        "nd_4": r["exit_net_debt"], "exit_eq": r["exit_equity"],
        "moic": r["moic"], "irr": r["irr"],
        "vb_growth": r["bridge"]["EBITDA growth"],
        "vb_debt": r["bridge"]["Debt paydown and cash build"],
        "vb_fees": r["bridge"]["Fees and costs"],
        "max_px": max_price(i, 0.20), "req_mult": required_exit_multiple(i, 0.20),
        "IRR_0_2": run(replace(i, price=7.5, exit_multiple=8.34))["irr"],
        "IRR_7_4": run(replace(i, price=10.5, exit_multiple=10.0))["irr"],
        "MOIC_4_1": run(replace(i, price=9.15, exit_multiple=7.5))["moic"],
        "maxpx_1_3": max_price(replace(i, exit_multiple=9.0), 0.20),
        "vc_pre": vc_method(500, 10, 5, 0.40)["pre_money"],
    }


def main() -> int:
    build()
    calc = recalculate(OUT)
    wb = load_workbook(calc, data_only=True)
    errors = [f"{ws.title}!{cell.coordinate}" for ws in wb.worksheets for row in ws.iter_rows()
              for cell in row if isinstance(cell.value, str) and cell.value.startswith("#")]
    bad = 0
    for name, py in expected().items():
        sheet, cell = Sheet.names[name].split("!")
        xl = wb[sheet][cell].value
        ok = xl is not None and abs(xl - py) <= 1e-6 * max(1.0, abs(py))
        bad += not ok
        print(f"{name:12s} excel={xl!s:>18} python={py:18.6f} {'OK' if ok else 'MISMATCH'}")
    # the case selector must reproduce the Python scenarios
    from pevc.lbo import with_case
    for sel, name in [(2, "September"), (3, "Downside")]:
        src = load_workbook(OUT)
        src["Inputs"]["B23"] = sel
        tmp = Path(tempfile.mkdtemp()) / OUT.name
        src.save(tmp)
        xl = load_workbook(recalculate(tmp), data_only=True)["LBO"]["B55"].value
        py = run(with_case(LBOInputs(), name))["irr"]
        ok = abs(xl - py) < 1e-9
        bad += not ok
        print(f"case {name:9s} IRR excel={xl:.6f} python={py:.6f} {'OK' if ok else 'MISMATCH'}")
    overall = wb["Checks"]["C11"].value
    print(f"formula errors: {len(errors)} {errors[:5]} | integrity checks: {overall} | mismatches: {bad}")
    return 0 if not errors and not bad and overall == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
