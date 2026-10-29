"""Collector for Senate LDA filings — a dumb hoover.

Fetches filing pages for an explicit year/period and writes each page to
disk verbatim. No interpretation here; that's the extract stage's job.
"""

import time
from pathlib import Path

from lobbylist.collect.pages import collect_pages

# lda.senate.gov 301-redirects here as of 2026-10
BASE_URL = "https://lda.gov/api/v1/filings/"
ANON_DELAY_S = 4.1  # anonymous rate limit is 15 requests/minute
KEYED_DELAY_S = 0.55  # registered-key rate limit is 120 requests/minute


def collect_filings(
    year: int,
    period: str,
    out_dir: Path,
    api_key: str | None = None,
    delay_s: float | None = None,
    sleep=time.sleep,
) -> list[Path]:
    """Fetch every filings page for year/period; return the written paths."""
    if delay_s is None:
        delay_s = KEYED_DELAY_S if api_key else ANON_DELAY_S
    headers = {"Authorization": f"Token {api_key}"} if api_key else None
    first = f"{BASE_URL}?filing_year={year}&filing_period={period}"
    return collect_pages(first, "next", out_dir, delay_s, sleep, extra_headers=headers)
