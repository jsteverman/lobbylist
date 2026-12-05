# LobbyList

Who lobbies, for whom, on what — and which Federal Register rulemakings
and Congressional Record debates their disclosures point to.

This is a 2026 rebuild of a class project from my 2009 MSI (Information
Analysis and Retrieval concentration): a search engine over lobbyists and
their disclosure filings whose real point was tying Federal Register
entries to particular lobbyists and vice versa, using tf\*idf cosine
similarity. The rebuild keeps the idea, adds the Congressional Record as
a third corpus, and measures seventeen years of IR progress against the
original approach — which holds up better than you'd think.

**Corpus (2021–2024):** 376,563 lobbying filings (728,534 activities,
Senate LDA API) · 114,892 Federal Register documents with full text ·
110,365 Congressional Record granules · all in one SQLite file.

## How linking works

Two tiers, with provenance on every link:

1. **Cited** — explicit citation joins. A disclosure that names a bill
   (H.R. 788) links to every Congressional Record item on that bill,
   scoped by Congress (bill numbers reset every two years); one that
   names a RIN links to that rulemaking. Precise by construction:
   749k activity–bill citations covering 27% of activities.
2. **Suggested** — ranked leads for everything else: reciprocal-rank
   fusion of BM25 over full text and chunked dense embeddings
   (passage retrieval: ~200-word windows, document scored by its best
   chunk; local `bge-small` model). Candidates are temporally bounded —
   FR documents to the filing quarter −2y..+1y, Record items to the
   filing's Congress.

## Did 2026 beat 2009?

Evaluated on explicit-citation gold (20,000 sampled activities whose
cited bills appear in the Record; citations masked from queries so
rankers must match on meaning, not the citation itself). success@k =
share of activities with a relevant document in the top k:

| ranker | succ@1 | succ@10 | MRR |
|---|---|---|---|
| tf\*idf cosine (the 2009 system) | .15 | .42 | .24 |
| BM25 | .24 | .53 | .34 |
| dense embeddings, one vector/doc | .24 | .49 | .32 |
| dense embeddings, chunked | .26 | .57 | .36 |
| **RRF fusion of BM25 + chunked dense** (shipped) | **.29** | **.59** | **.39** |

Findings worth the price of admission: modern term weighting beats raw
tf decisively, but *architecture* choices (field selection, temporal
scoping, chunking) moved the numbers more than any engine swap; flat
document embeddings lose to BM25 and only win after classic
passage-retrieval chunking — the 2009 architecture with learned vectors;
rank fusion of lexical and semantic beats both; and explicit citations
beat every ranker, so they're the primary linker and ranking is the
fallback. Full methodology, corrections included, in
[docs/design-notes.md](docs/design-notes.md).

## Running it

```sh
uv sync
uv run pytest                     # 70+ tests, labels-first fixtures
# build the corpus (hours; every script is resumable):
uv run python scripts/collect_4y_lda.py    # + _fr, _crec
uv run python scripts/extract_4y.py
uv run python scripts/embed_chunked_4y.py
uv run python scripts/build_fts.py && uv run python scripts/assemble_links.py
# serve:
uv run uvicorn --factory lobbylist.serve.app:create_app --port 8741
```

Pipeline: `collect → extract → index → link → serve`, hard boundaries —
collectors are dumb hoovers writing verbatim API responses; extraction
is verbatim flattening into SQLite; the serve layer is read-only. Data
sources: Senate LDA REST API, Federal Register API, govinfo CREC bulk
metadata (all public; LDA key optional for faster collection).
