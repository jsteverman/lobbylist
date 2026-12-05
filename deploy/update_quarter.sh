#!/usr/bin/env bash
# Quarterly update, run on the build machine (laptop or bsmt1), suitable
# for cron a couple of weeks after each LDA filing deadline:
#   bash deploy/update_quarter.sh <ssh-host>
# Collect scripts skip complete quarters, extraction upserts, and
# assembly rebuilds derived tables, so extending the year ranges in
# scripts/collect_4y_*.py is the only edit a new year needs.
set -euo pipefail

HOST="${1:?usage: update_quarter.sh <ssh-host>}"
cd "$(dirname "$0")/.."

uv run python scripts/collect_4y_lda.py
uv run python scripts/collect_4y_fr.py
uv run python scripts/collect_4y_crec.py
uv run python scripts/extract_4y.py
uv run python scripts/embed_chunked_4y.py
uv run python scripts/build_fts.py
uv run python scripts/assemble_links.py
uv run python scripts/mine_bill_gold.py

bash deploy/push_db.sh "$HOST"
