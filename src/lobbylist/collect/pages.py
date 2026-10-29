"""Shared paging loop for API collectors.

Follows a JSON response's next-page link until exhausted, writing every
page to disk verbatim.
"""

import json
import time
from pathlib import Path

import httpx

USER_AGENT = "lobbylist-dev josh@steverman.org"


def collect_pages(
    first_url: str,
    next_key: str,
    out_dir: Path,
    delay_s: float,
    sleep=time.sleep,
    extra_headers: dict[str, str] | None = None,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    headers = {"User-Agent": USER_AGENT, **(extra_headers or {})}
    with httpx.Client(headers=headers, timeout=30) as client:
        url = first_url
        while url:
            if written:
                sleep(delay_s)
            text = _fetch(client, url)
            written.append(_write_page(out_dir, len(written) + 1, text))
            url = json.loads(text).get(next_key)
    return written


def _fetch(client: httpx.Client, url: str) -> str:
    response = client.get(url)
    response.raise_for_status()
    return response.text


def _write_page(out_dir: Path, number: int, text: str) -> Path:
    path = out_dir / f"page-{number:04d}.json"
    path.write_text(text)
    return path
