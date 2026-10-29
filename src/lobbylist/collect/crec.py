"""Collector for Congressional Record (CREC) daily-issue metadata — a
dumb hoover.

govinfo serves per-day MODS metadata without an API key. Non-session days
302-redirect to an error page; we don't follow the redirect and record
the date as skipped. Granule bodies are fetched separately via
collect.texts using URLs the extract stage derives from the MODS.
"""

import time
from pathlib import Path

import httpx

from lobbylist.collect.pages import USER_AGENT

MODS_URL = "https://www.govinfo.gov/metadata/pkg/CREC-{date}/mods.xml"
POLITE_DELAY_S = 1.0


def collect_mods(
    dates: list[str],
    out_dir: Path,
    delay_s: float = POLITE_DELAY_S,
    sleep=time.sleep,
) -> tuple[list[Path], list[str]]:
    """dates: ISO yyyy-mm-dd. Returns (written paths, skipped dates)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    skipped: list[str] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as client:
        for date in dates:
            path = out_dir / f"CREC-{date}.xml"
            if path.exists():
                continue
            if written or skipped:
                sleep(delay_s)
            _fetch_day(client, date, path, written, skipped)
    return written, skipped


def _fetch_day(client, date: str, path: Path, written: list, skipped: list) -> None:
    response = client.get(MODS_URL.format(date=date))
    if response.is_redirect:
        skipped.append(date)
        return
    response.raise_for_status()
    path.write_text(response.text)
    written.append(path)
