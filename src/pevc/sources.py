"""Verify that every SEC-sourced figure in case_dnb appears in its filing.

    python -m pevc.sources

Downloads each filing (SEC asks for a descriptive User-Agent), converts the
HTML to plain text and checks each expected string. Writes a report to
docs/source_verification.md and exits non-zero if anything is missing.
"""

from __future__ import annotations

import html
import re
import sys
import time
import urllib.request
from pathlib import Path

from pevc.case_dnb import SOURCES

USER_AGENT = "Simone Genna simogenna@users.noreply.github.com"  # SEC format: name + email


def to_text(raw: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text).replace("\xa0", " ")
    text = re.sub(r"\$\s+", "$", text)          # "$ 9.15" -> "$9.15" (split table cells)
    return re.sub(r"\s+", " ", text)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept-Encoding": "identity",
                                               "Host": "www.sec.gov"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def verify(sources: dict[str, list[str]] = SOURCES) -> list[tuple[str, str, bool]]:
    rows = []
    for url, expected in sources.items():
        try:
            text = to_text(fetch(url))
        except OSError as exc:  # network or HTTP error: report it, do not crash
            rows.append((url, f"download failed: {exc}", False))
            continue
        rows += [(url, s, s in text) for s in expected]
        time.sleep(0.5)  # SEC fair-access limit is 10 requests per second
    return rows


def main() -> int:
    rows = verify()
    ok = sum(r[2] for r in rows)
    lines = ["# Source verification", "",
             f"{ok} of {len(rows)} figures found verbatim in the SEC filings.", "",
             "| Filing | Expected text | Found |", "|---|---|---|"]
    for url, s, found in rows:
        lines.append(f"| [{url.rsplit('/', 1)[-1]}]({url}) | `{s}` | {'yes' if found else '**NO**'} |")
    out = Path("docs/source_verification.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
