"""Extract Federal Register document pages into flat, source-shaped records.

Values are verbatim from the API JSON; flattening is the only
transformation here.
"""

EXTRACTOR_VERSION = "fr-extract-0.1.0"

TABLES = ("documents", "document_agencies", "document_dockets", "document_rins")

DOCUMENT_FIELDS = (
    "document_number",
    "type",
    "title",
    "abstract",
    "publication_date",
    "action",
    "comments_close_on",
    "effective_on",
    "significant",
    "raw_text_url",
    "html_url",
)


def extract_page(page: dict) -> dict[str, list[dict]]:
    tables: dict[str, list[dict]] = {name: [] for name in TABLES}
    for document in page["results"]:
        _extract_document(document, tables)
    return tables


def _extract_document(document: dict, tables: dict) -> None:
    number = document["document_number"]
    tables["documents"].append({field: document[field] for field in DOCUMENT_FIELDS})
    for agency in document["agencies"]:
        tables["document_agencies"].append(_agency_row(number, agency))
    for docket in document["docket_ids"]:
        tables["document_dockets"].append({"document_number": number, "docket_id": docket})
    for rin in document["regulation_id_numbers"]:
        tables["document_rins"].append({"document_number": number, "rin": rin})


def _agency_row(document_number: str, agency: dict) -> dict:
    # unmatched agencies can arrive as bare {"raw_name": ...}, hence .get
    return {
        "document_number": document_number,
        "agency_id": agency.get("id"),
        "name": agency.get("name"),
        "raw_name": agency.get("raw_name"),
        "slug": agency.get("slug"),
        "parent_id": agency.get("parent_id"),
    }
