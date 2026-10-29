"""Generic text-document collector — a dumb hoover.

Takes explicit (id, url) pairs and writes each body verbatim as {id}.txt
(GPO endpoints serve HTML-wrapped <pre> text; unwrapping is the extract
stage's concern). Already-fetched ids are skipped, so an interrupted run
resumes by rerunning. Used for FR full texts and CREC granules.
"""

import time
from pathlib import Path

import httpx

from lobbylist.collect.pages import USER_AGENT

POLITE_DELAY_S = 0.5  # no published rate limit; don't hammer


def collect_texts(
    targets: list[tuple[str, str]],
    out_dir: Path,
    delay_s: float = POLITE_DELAY_S,
    sleep=time.sleep,
) -> tuple[list[Path], list[tuple[str, int]]]:
    """Fetch each target's text; return (written paths, (doc, status) errors)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    errors: list[tuple[str, int]] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as client:
        for document_number, url in targets:
            path = out_dir / f"{document_number}.txt"
            if path.exists():
                continue
            if written or errors:
                sleep(delay_s)
            _fetch_one(client, document_number, url, path, written, errors)
    return written, errors


def _fetch_one(client, document_number, url, path, written, errors) -> None:
    response = client.get(url)
    if response.status_code != 200:
        errors.append((document_number, response.status_code))
        return
    path.write_text(response.text)
    written.append(path)
