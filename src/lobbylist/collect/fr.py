"""Collector for Federal Register documents — a dumb hoover.

Fetches document-listing pages for an explicit publication-date range and
writes each page to disk verbatim.
"""

import time
from pathlib import Path

import httpx

from lobbylist.collect.pages import collect_pages

BASE_URL = "https://www.federalregister.gov/api/v1/documents.json"
PER_PAGE = 1000
POLITE_DELAY_S = 1.0  # no published rate limit; don't hammer

# The API's default field set omits raw_text_url, docket_ids, and
# regulation_id_numbers, so everything we consume is requested explicitly.
FIELDS = [
    "document_number",
    "title",
    "type",
    "abstract",
    "publication_date",
    "agencies",
    "agency_names",
    "docket_ids",
    "regulation_id_numbers",
    "cfr_references",
    "raw_text_url",
    "html_url",
    "action",
    "comments_close_on",
    "effective_on",
    "significant",
    "topics",
]


def first_page_url(start_date: str, end_date: str) -> str:
    params = httpx.QueryParams(
        [
            ("conditions[publication_date][gte]", start_date),
            ("conditions[publication_date][lte]", end_date),
            ("per_page", str(PER_PAGE)),
        ]
        + [("fields[]", field) for field in FIELDS]
    )
    return f"{BASE_URL}?{params}"


def collect_documents(
    start_date: str,
    end_date: str,
    out_dir: Path,
    delay_s: float = POLITE_DELAY_S,
    sleep=time.sleep,
) -> list[Path]:
    """Fetch every documents page in the date range; return written paths."""
    first = first_page_url(start_date, end_date)
    return collect_pages(first, "next_page_url", out_dir, delay_s, sleep)
