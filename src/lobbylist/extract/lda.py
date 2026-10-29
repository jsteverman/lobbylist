"""Extract LDA filing pages into flat, source-shaped records.

Values are verbatim from the filing JSON; flattening is the only
transformation here. Normalization is a separate, versioned concern.
"""

EXTRACTOR_VERSION = "lda-extract-0.2.0"  # 0.2.0: + client_description, client_state

TABLES = ("filings", "activities", "activity_lobbyists", "activity_entities")


def extract_page(page: dict) -> dict[str, list[dict]]:
    tables: dict[str, list[dict]] = {name: [] for name in TABLES}
    for filing in page["results"]:
        _extract_filing(filing, tables)
    return tables


def _extract_filing(filing: dict, tables: dict) -> None:
    tables["filings"].append(_filing_row(filing))
    for ordinal, activity in enumerate(filing["lobbying_activities"]):
        _extract_activity(filing["filing_uuid"], ordinal, activity, tables)


def _filing_row(filing: dict) -> dict:
    return {
        "filing_uuid": filing["filing_uuid"],
        "filing_type": filing["filing_type"],
        "filing_type_display": filing["filing_type_display"],
        "filing_year": filing["filing_year"],
        "filing_period": filing["filing_period"],
        "dt_posted": filing["dt_posted"],
        "income": filing["income"],
        "expenses": filing["expenses"],
        "registrant_id": filing["registrant"]["id"],
        "registrant_name": filing["registrant"]["name"],
        "client_id": filing["client"]["id"],
        "client_name": filing["client"]["name"],
        "client_description": filing["client"]["general_description"],
        "client_state": filing["client"]["state"],
    }


def _extract_activity(filing_uuid: str, ordinal: int, activity: dict, tables: dict) -> None:
    activity_id = f"{filing_uuid}:{ordinal}"
    tables["activities"].append(_activity_row(activity_id, filing_uuid, ordinal, activity))
    for entry in activity["lobbyists"]:
        tables["activity_lobbyists"].append(_lobbyist_row(activity_id, entry))
    for entity in activity["government_entities"]:
        tables["activity_entities"].append(
            {"activity_id": activity_id, "entity_id": entity["id"], "entity_name": entity["name"]}
        )


def _activity_row(activity_id: str, filing_uuid: str, ordinal: int, activity: dict) -> dict:
    return {
        "activity_id": activity_id,
        "filing_uuid": filing_uuid,
        "ordinal": ordinal,
        "issue_code": activity["general_issue_code"],
        "issue_display": activity["general_issue_code_display"],
        "description": activity["description"],
    }


def _lobbyist_row(activity_id: str, entry: dict) -> dict:
    lobbyist = entry["lobbyist"]
    return {
        "activity_id": activity_id,
        "lobbyist_id": lobbyist["id"],
        "first_name": lobbyist["first_name"],
        "last_name": lobbyist["last_name"],
        "covered_position": entry["covered_position"],
        "is_new": entry["new"],
    }
