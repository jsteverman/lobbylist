"""Extract CREC daily-issue MODS metadata into granule records.

Fields are verbatim from the MODS; the html_url is derived mechanically
from the govinfo content URL pattern. Granule body text is unwrapped by
extract.fr_text.unwrap_gpo_text (same GPO <pre> format as FR full texts).
"""

import xml.etree.ElementTree as ET

EXTRACTOR_VERSION = "crec-extract-0.2.0"  # 0.2.0: + congress (package-level)

NS = {"m": "http://www.loc.gov/mods/v3"}
CONTENT_URL = "https://www.govinfo.gov/content/pkg/{package_id}/html/{granule_id}.htm"


def extract_granules(mods_xml: str) -> list[dict]:
    root = ET.fromstring(mods_xml)
    package_id = _package_id(root)
    congress = _package_congress(root)
    return [
        _granule_row(item, package_id, congress)
        for item in root.findall('m:relatedItem[@type="constituent"]', NS)
    ]


def _package_id(root: ET.Element) -> str:
    return root.find("m:recordInfo/m:recordIdentifier", NS).text


def _package_congress(root: ET.Element) -> int | None:
    for extension in root.findall("m:extension", NS):
        found = extension.find("m:congress", NS)
        if found is not None:
            return int(found.text)
    return None


def _granule_row(item: ET.Element, package_id: str, congress: int | None) -> dict:
    granule_id = _first_text(item, ".//m:accessId")
    return {
        "granule_id": granule_id,
        "package_id": package_id,
        "congress": congress,
        "granule_date": _first_text(item, ".//m:granuleDate"),
        "granule_class": _first_text(item, ".//m:granuleClass"),
        "sub_class": _first_text(item, ".//m:subGranuleClass"),
        "title": _first_text(item, ".//m:searchTitle"),
        "citation": _citation(item),
        "html_url": CONTENT_URL.format(package_id=package_id, granule_id=granule_id),
    }


def _first_text(item: ET.Element, path: str) -> str | None:
    found = item.find(path, NS)
    return found.text if found is not None else None


def _citation(item: ET.Element) -> str | None:
    for identifier in item.findall(".//m:identifier", NS):
        if identifier.get("type") == "preferred citation":
            return identifier.text
    return None
