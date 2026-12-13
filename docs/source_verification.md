# Source verification

Every figure taken from an SEC filing is listed, with the exact text expected in the filing,
in `SOURCES` in [`src/pevc/case_dnb.py`](../src/pevc/case_dnb.py).

How the inputs were checked:

1. **Two independent extractions** of the definitive proxy statement (DEFM14A, filed May 2025):
   management projections (September and March cases), the seller adviser's valuation ranges,
   the net debt bridge, 2024 Adjusted EBITDA and the bid history all matched.
2. **Replication of the adviser's published ranges.** Applying BofA's EV/EBITDA multiple ranges
   to the projected EBITDA through this repository's net debt bridge and share count reproduces
   all three multiple-based per-share ranges to within $0.05. This runs as a test on every commit
   (`tests/test_models.py`), so a wrong input would break the build.
3. **Automated text check.** `python -m pevc.sources` downloads each filing and confirms every
   expected string appears verbatim. SEC blocks most cloud servers, so this check is run from a
   personal machine rather than in GitHub Actions; the workflow is kept for manual runs.

Financing terms of the term loan (size, spread, issue price) come from press reports
(Bloomberg, May 2025) because the loan was arranged privately; they are marked as such in
the code.
