"""Extract GPO full-text bodies into the normalized store.

The Federal Register raw_text_url serves HTML-wrapped <pre> text with
inline anchor tags. This strips the wrapper and tags, keeping the body
(including anchor display text) verbatim otherwise.
"""

import html
import re

EXTRACTOR_VERSION = "fr-text-extract-0.1.0"

PRE_BODY = re.compile(r"<pre>(.*?)(?:</pre>|\Z)", re.S)
TAG = re.compile(r"<[^>]+>")


def unwrap_gpo_text(raw: str) -> str:
    match = PRE_BODY.search(raw)
    body = match.group(1) if match else raw
    return html.unescape(TAG.sub("", body)).strip()
