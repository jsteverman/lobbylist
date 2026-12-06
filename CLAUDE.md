# CLAUDE.md

lobbylist links federal lobbying disclosures to Federal Register documents,
and serves search over both. It is a modern rebuild of Josh's 2009 MSI
Information Retrieval class project (the original used tf*idf cosine
similarity for disclosure ↔ FR proximity; it survives here as the baseline
to beat). Side quest of `../gridl` — shares its development discipline, not
its schema or data.

**Read before linker work:** `docs/design-notes.md` is the settled
reasoning (weighting vs. scoring orthogonality, the five-row lexical
evaluation grid) and overrides anything here that conflicts.

## Settled decisions

- **Sources:** Senate LDA REST API (`lda.gov/api/v1/` — the old
  `lda.senate.gov` host 301-redirects there as of 2026-10) for LD-2
  quarterly reports; Federal Register API (`federalregister.gov/api/v1/`)
  for documents. Starting slice: **2024 Q1** (Q1 2024 LD-2 filings + FR
  docs published Jan–Mar 2024). Ultimate ambition: ~10 years.
- **Pipeline:** collect → extract → index → link → serve. Collectors are
  dumb hoovers writing raw JSON to `data/`; extract normalizes into
  SQLite; everything downstream reads only the normalized store. Serve is
  read-only.
- **Storage:** SQLite. FTS5 for BM25 lexical search; vector storage for
  embeddings alongside.
- **Linking:** layered scorer — (1) candidate generation from the best
  lexical + dense rankers per the evaluation grid in
  `docs/design-notes.md` (all-pairs matrix scoring, not FTS queries),
  (2) structured priors (agency contacted ↔ issuing agency, date
  proximity, explicit RIN/docket/bill citations), (3) rerank over top
  candidates, fused. FTS5 serves the search UI, not the linker.
- **Embeddings:** local open-weight model by default, behind a pluggable
  interface so API models can be benchmarked on the slice. Model name +
  version recorded with every embedding run.
- **Evaluation:** explicit RIN/docket citations in disclosure text are
  mined as free gold positives; hand-labeled sample for fuzzy pairs;
  recall@k and MRR. Every linker layer is scored against the tf*idf/BM25
  baseline.

## Development practices (inherited from gridl)

- **Always `uv run`** (`uv run pytest`, `uv run python ...`).
- **TDD, labels-first, real fixtures.** Hand-labeled ground truth from
  real documents before writing extractors; HTTP mocked via pytest-httpx
  with real fixture bodies; large fixtures get trimmed slices with
  provenance notes.
- **Verbatim extraction**; normalization is a separate, versioned concern.
- **Functions longer than ~10 lines are a code smell** (soft guideline).
- `data/` is gitignored and reproducible from the APIs.
- Version everything that embodies a method (extractors, embedding runs,
  linkers); bump on method change.
- Split `git add` from `git commit`; commit only when asked.

## Environment

- Dev installs need the ML extras: `uv sync --extra pipeline`
  (sentence-transformers/scipy/numpy). A plain `uv sync` is the lean
  server install — the serve layer imports none of them.

## Running the app

- `uv run uvicorn --factory lobbylist.serve.app:create_app --port 8741`
  serves the read-only UI over `data/db/2021-2024.sqlite` (FTS indexes via
  `scripts/build_fts.py`, links via `scripts/assemble_links.py`; both take
  an optional db path).

## Production: lobbylist.org (deployed 2026-12)

Served from the bsmt1 home server through the existing Cloudflare Tunnel
(`gridl`, locally-managed config.yml style), NOT the EC2/Caddy path the
rest of deploy/ describes (AWS account verification stalled; Terraform
remnants may still exist — destroy when convenient):

- bsmt1: `~/lobbylist` checkout, lean `uv sync --no-dev`, user systemd
  unit `lobbylist.service` (lingering enabled) on 127.0.0.1:8741,
  `LOBBYLIST_DB=~/lobbylist-data/db.sqlite`.
- Tunnel ingress in `~/.cloudflared/config.yml`: lobbylist.org → :8741,
  ahead of the 404 fallback; gridl.com rule untouched. Apex DNS is a
  manual proxied CNAME to `<tunnel-id>.cfargotunnel.com` in the
  lobbylist.org zone — the tunnel cert is scoped to gridl.com only, so
  `cloudflared tunnel route dns` CANNOT write lobbylist.org records
  (it silently creates `lobbylist.org.gridl.com` junk instead).
- DB updates: rsync the new file to `~/lobbylist-data/db.sqlite.new`,
  mv over, `systemctl --user restart lobbylist`.

## API etiquette

- LDA API: anonymous requests are rate-limited (15/min); a registered
  key raises this to 120/min. Paginated JSON.
- Federal Register API: no key required; be polite. Full text via each
  document's `raw_text_url`.
- User-Agent for both: `lobbylist-dev josh@steverman.org`.
