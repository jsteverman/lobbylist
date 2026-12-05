# Design notes

Settled decisions and the reasoning behind them. CLAUDE.md is operational
rules; this file is the why. Later entries override earlier ones.

## Lexical linking: weighting vs. scoring are orthogonal (2026-10)

Josh's directive, recorded verbatim in spirit: **BM25 is a term-weighting
improvement over basic tf\*idf, not a replacement for tf\*idf cosine.**
The vector-space model has two independent choices — how terms are
weighted (tf\*idf, BM25-saturated tf × idf, ...) and how two weighted
representations are compared (cosine between document vectors, or an
asymmetric query→document scoring sum). Conflating them produces
strawman comparisons.

Context: the literature (and Lucene ≥6, Elasticsearch, SQLite FTS5) uses
"BM25" to mean the full asymmetric query→document scoring function — sum
over *query* terms of idf × saturated document-side tf with a length
penalty; no vector norms, no cosine anywhere. Both senses are legitimate;
name which one you mean.

Naming correction (Josh, 2026-10): "Okapi" and "BM25" are **one name for
one algorithm** — BM25 was developed in the Okapi retrieval system; never
use the two halves of "Okapi BM25" as labels for different things. The
distinction that matters is *scoring shape*: `bm25` = the algorithm
proper (asymmetric sum); `bm25-weighted-cosine` = the BM25 weighting
formula transplanted into the vector-space model and scored by cosine (no
standard name in the literature).

The first FTS5-based linker ranked FR docs with `bm25()` over an
OR-of-deduped-terms query built from the disclosure text. Three structural
handicaps, all absent from the 2009 hand-rolled system: the disclosure
side degenerates to binary term presence (its tf and length are ignored;
FTS5 omits Okapi's query-tf k₃ factor because it assumes short queries),
queries were capped at 100 unique terms (caused a verified miss), and the
FR side was title+abstract+action only (full text not yet fetched).

## The lexical evaluation grid (2026-10)

Every ranker is scored on the identical gold scoreboard (RIN-citation
pairs; recall@1/10/100 and MRR; 46 pairs / 35 activities on the 2024 Q1
slice). The grid:

1. **tf\*idf weights + cosine, full FR text** — the faithful
   reconstruction of 2009 LobbyList: all-pairs disclosure × FR cosine.
   The true baseline. (Confirmed: the original also used stopword
   removal and a Porter stemmer; the reconstruction currently does
   neither — deferred, affects all lexical rows equally.)
2. **BM25 weights + cosine, full text** — the one-for-one weighting
   upgrade, geometry untouched.
3. **BM25 proper (asymmetric scoring), full text** — the algorithm as
   published, implemented properly: no term cap, query-side tf included.
4. **FTS5 abstract-only OR-query** — what naive modern plumbing gives
   you; kept on the board only as a cautionary row.
5. **Dense embeddings + cosine, local model** — the 2026 entrant.

Mechanics: build term–document matrices once (scipy sparse), weighting
pluggable; the symmetric variants are one sparse matrix multiply
(47,798 activities × 6,835 documents all-pairs is trivial in 2026 —
it was the expensive part in 2009). FTS5 keeps its real job: the search
UI, where queries actually are three words typed by a human.

Known gold-set caveats: activities that cite a RIN tend to quote rule
titles nearly verbatim, so the gold set flatters term matching — treat
absolute scores skeptically, comparisons between rankers less so.
Temporal spill (Q1 disclosures citing rules published other quarters)
trims the in-slice gold set; it grows faster than linearly as quarters
accumulate. The observed BM25 misses were pure vocabulary mismatch
(e.g. "boyfriend loophole / domestic violence survivors" ↔ "VOCA Victim
Compensation Grant Program") — the cases embeddings exist for.

## First grid results: field dominates engine (2026-10)

Full results in `data/eval/lexical-grid.json` (scripts/eval_grid_2024q1.py);
46 gold pairs / 35 activities. Masked rows drop RIN-shaped tokens from
queries so rankers can't match on the citation that mined the gold —
masking moved scores slightly *up*, so citation leak is not material.

Masked-query highlights (recall@1 / recall@10 / recall@100 / MRR):

| ranker | field | r@1 | r@10 | r@100 | MRR |
|---|---|---|---|---|---|
| tfidf-cosine (2009) | full text | .26 | .67 | .89 | .44 |
| bm25-weighted-cosine | full text | .23 | .77 | .99 | .48 |
| bm25 | full text | .28 | .89 | **1.00** | .56 |
| tfidf-cosine (2009) | title+abstract | .55 | .74 | .81 | .66 |
| bm25-weighted-cosine | title+abstract | **.58** | .80 | .97 | .69 |
| bm25 | title+abstract | .56 | .77 | .91 | **.70** |

Findings:

1. **Field choice dominates engine choice.** Title+abstract roughly
   doubles recall@1 for every engine vs. full text. Curated summaries
   concentrate signal; 10k-token GPO full texts (addresses, boilerplate,
   contact blocks) dilute it. The FTS5 row-4 "handicap" of
   abstract-only turned out to be its advantage.
2. **Full text buys deep recall.** bm25-fulltext puts 100% of gold in
   the top 100 (abstract fields top out at .81–.97). Full text knows
   things abstracts omit.
3. **Engine ranking on long documents matches the literature**:
   bm25 > bm25-weighted cosine > raw-tf tf*idf cosine. Raw tf's
   pathology is long documents. On short abstracts the three engines
   converge (.55–.58 r@1) and the 2009 design is fully competitive.
4. Implication for the linker: fielded lexical scoring (abstract field
   for precision + full-text bm25 for deep-recall candidates, or a
   proper BM25F) before any fusion with embeddings.

## Gold-set bias audit — finding 1 above is largely an artifact (2026-10)

Josh's challenge: RIN-citing disclosures are "weird" (35 of 47,798
activities, 0.07%). Audit confirmed, decisively:

- RIN-citers are ~10× longer than typical activities (median 173 tokens
  vs 15; p95 2,326 vs 106).
- **24 of 46 gold pairs contain the FR document's full title verbatim**
  in the activity text (median title-token coverage 1.00).
- Topically concentrated: 17/35 labor, 6/35 financial. 21 distinct
  registrants — a few firms' meticulous house drafting style.

Rescoring split by verbatim-title vs non-verbatim pairs (masked queries):

| ranker | subset | r@1 | r@10 | r@100 | MRR |
|---|---|---|---|---|---|
| bm25, abstract | verbatim (24) | .67 | .87 | .96 | .77 |
| bm25, abstract | non-verbatim (22) | .28 | .52 | .80 | .47 |
| bm25, full text | verbatim (24) | .22 | .83 | 1.00 | .47 |
| bm25, full text | non-verbatim (22) | **.35** | **.87** | **1.00** | **.59** |

**Corrected finding: the abstract field's precision win came almost
entirely from verbatim-quoted titles.** On the non-verbatim pairs — the
closest thing to realistic difficulty — full-text BM25 wins every metric
and the abstract field collapses. The 2009 full-text instinct is
vindicated on the hard cases. (The non-verbatim subset is still biased —
long, detailed, two policy domains, n=15 activities — so treat it as
directional, not definitive.)

Consequences:
- The RIN gold set is a **smoke test**, not a model-selection instrument.
  Nothing gets tuned against it; grid results on it are qualified by this
  section.
- A representative evaluation set is required before linker decisions:
  TREC-style pooling — stratified random sample of activities (stratify
  by description length, the dominant skew), pool top-k candidates from
  several diverse rankers, hand-judge the pool. Judgments must allow
  "no FR link exists" — many disclosures lobby only on bills, and the
  linker must be allowed to abstain.
- Scalable behavioral gold for later: regulations.gov public comments
  (org-name match between commenters and clients/registrants) — a trace
  of lobbying-on-rules independent of disclosure wording, with its own
  (different) bias.

## Grid row 5 first results: dense embeddings (2026-10)

Local model `BAAI/bge-small-en-v1.5` (384-dim, query-prefixed, documents
as title+abstract+action), cached under `data/embeddings/`. On the RIN
gold smoke test (masked): r@1 .55, r@10 .76, r@100 .77, MRR .67 —
comparable to abstract-field lexical at the top, weaker tail. But the
gold set favors lexical (verbatim titles), so the probe that matters is
the two vocabulary-mismatch pairs no lexical ranker reached at rank 100:

- "boyfriend loophole / domestic violence" → VOCA grant program:
  **dense rank 10**. The promised win.
- CBAI 2,000-token policy laundry list → declined-transaction fees:
  dense rank 454. Long queries exceed the model's 512-token window and
  dilute into topic soup. Known fix, deferred: chunk long disclosures
  (per segment), score by max over chunks.

Judging pool rebuilt with dense included (same seed, same 50 activities):
mean pool size grew 24.7 → 31.7 of a possible 40 — dense contributes ~7
novel candidates per activity, i.e. it genuinely searches elsewhere.

## Links are temporally bounded (Josh, 2026-10)

Josh's directive: a disclosure is unlikely to concern an FR document or
bill more than a year or two away, with some lag in both directions — and
it can never concern a bill ten years prior. Linking at multi-year scale
must be time-scoped, not all-pairs:

- **Bills: Congress-scoped, which is also the disambiguator.** Bill
  numbers reset every Congress and a bill cannot outlive its Congress, so
  the citation join key becomes (congress, bill), with congress derived
  from the filing period. This makes `hr788`-in-2024 vs `hr788`-in-2017
  collisions impossible and enforces the temporal bound for free. CREC
  linking inherits the same scope: floor activity on a bill happens
  within its Congress.
- **FR: windowed, asymmetric.** Rulemakings live for years (NPRM →
  comments → final → implementation) and lobbying often precedes
  publication. Candidate window on document publication date of roughly
  filing-quarter −2..3 years to +1 year; aggregating documents by
  RIN/docket extends reach across a rulemaking's lifecycle without
  widening the per-document window.
- **Compute consequence**: windowing turns 10-year linking from
  all-pairs O(T²) into O(T·w) — each quarter's activities score against
  ~2–3 years of candidates, not the whole decade. The window is a hard
  scope for candidate generation; date *proximity* within the window
  remains a soft prior for ranking.

Not yet implemented — single-quarter slices are trivially within any
window. Required before multi-quarter assembly.

## 4-year grid results (2026-11, data/eval/crec-grid-2021-2024.json)

20,000 sampled gold activities (seed recorded), candidates congress-scoped
(~55k granules per Congress). Gold sets are dense (median 52 granules per
activity, p95 1,136 — mega-bills), so recall@k is meaningless and
success@k is the headline:

| ranker (masked) | succ@1 | succ@10 | succ@100 | MRR |
|---|---|---|---|---|
| tfidf-cosine (2009) | .15 | .42 | .68 | .24 |
| bm25-weighted-cosine | .24 | .54 | .75 | .34 |
| bm25 | .24 | .53 | .76 | .34 |
| dense (bge-small, flat) | .24 | .49 | .67 | .32 |
| dense chunked (0.2.0) | .26 | .57 | .79 | .36 |
| **rrf(bm25, dense chunked)** | **.29** | **.59** | **.79** | **.39** |
| bm25 unmasked (leak ref) | .42 | .68 | .87 | .51 |

RRF fusion (added 2026-12, the shipped production tier): beats both of
its components on succ@1/succ@10/MRR, ties the succ@100 ceiling.
Agreement between lexical and semantic rankers is worth ~3pp over the
best single ranker — the fusion choice for linker 0.3.0 is vindicated by
measurement, not just component strength.

Chunked dense (added 2026-11): both sides split into ~200-word windows
with 40-word overlap (granules → 700k chunks), document scored by its
best (query chunk, doc chunk) pair. Beats every masked lexical ranker on
every metric — the first time dense leads. Confirms the diagnosis that
flat dense was handicapped by 512-token truncation + topic-soup
averaging, not by the model. Cost: ~6× more vectors, ~2h one-time
embedding on the laptop (cached). Suggestion-tier candidates should move
to chunked dense (or chunked-dense + bm25 fusion) when next assembled.

Findings:

1. **Cross-scale score improvements are mostly gold-density artifact.**
   Everything scores higher than the single-quarter grid despite 8×
   more candidates, because denser gold makes success@k easier (median
   52 gold granules vs 8). Compare rankers within a scale, not scores
   across scales.
2. **bm25-weighted-cosine ties bm25 proper at this scale** (within
   noise), and dense closes most of its gap with lexical (succ@1 ties at
   .24). The 2009 raw-tf cosine stays clearly last. Engine choice among
   the modern three matters less than corpus/field/scoping choices.
3. **The citation leak grows with scale**: unmasked bm25 gains +17pp
   succ@1 over masked (vs +5pp at single-quarter) — more granules repeat
   each bill token. Confirms the architecture: the exact citation join is
   the primary linker and gets more valuable as the corpus grows; ranked
   suggestion quality (masked numbers) is what the other ~73% of
   activities get.

## Never materialize the citation cross product (2026-11)

The first 4-year assembly stored cited-bill links as (activity, granule)
pairs: 51M rows, 20GB db. Mega-bills are cross-product bombs — hr5376
(117th) alone is cited by 17,740 activities and discussed in hundreds of
granules. Fixed by storing the two sides of the bipartite join
(`activity_bills` 749k rows, `bill_granules` 321k rows) and joining at
query time; db back to 9.2GB, UI caps fan-out per bill/granule with true
counts. The rule, now in assemble.py's docstring: citation links are
stored as the join's two sides, never its product. (The links table keeps
only RIN citations and ranked suggestions.)

## The client is the signal when the text is terse (Josh, 2026-10)

Josh's observation, from the first judging-sheet entry: the activity said
only "Issues related to cross-border trade," and candidates that "make
basic sense" topically (a cross-border rail construction exemption) are
implausible once you know the client is H-E-B, a grocery chain.
Consequences, recorded as directives:

- **Relevance is client-conditional.** A "related (1)" judgment requires
  plausibility for *this* client's business/mission, not topical
  adjacency. Documents that merely affect the client's industry are 0
  unless the activity text points at them.
- **Client metadata belongs in the pipeline.** LDA filings carry
  `client.general_description` and client state; extract them (dropped in
  extractor 0.1.0, added in 0.2.0) and surface them in judging sheets and
  pre-screen bundles.
- **Future ranker row: client-enriched queries** — represent a disclosure
  as activity text + client name/description (and registrant context),
  not activity text alone. Terse disclosures are near-information-free
  without it.

## Third corpus: the Congressional Record — now active (Josh, 2026-10)

Bill citations dwarf rulemaking citations in disclosures (11,885
activities cite an H.R./S. number vs ~94 citing a RIN in 2024 Q1) — the
legislative side is where most disclosure text actually points. The
Congressional Record gives the legislative analog of FR linking:
disclosure ↔ floor debate/remarks on the bills being lobbied, with bill
numbers as a *much* richer explicit-citation gold set than RINs. Same
pipeline shape: collect → extract → index → link. Slice: CREC daily
issues for 2024 Q1, matching the existing slice.

Status change (Josh, 2026-10): **human judging of the FR pool is
shelved** — 1,583 judgments is out of scope for a demo-scale project.
The v2 machine suggestions (`data/eval/suggested-2024q1.json`) remain
available as *silver* labels — machine-only, client-conditional, never
human-verified; anything scored against them must say so. Priority moves
to the CR corpus, where explicit bill citations make a large gold set
cheaply.

### CREC 2024 Q1 corpus and bill gold (measured)

Corpus: 54 session days, 6,664 granules (HOUSE/SENATE/EXTENSIONS/
DAILYDIGEST), zero fetch errors; bodies share the FR GPO <pre> format so
`unwrap_gpo_text` is reused. No API key required (public mods.xml;
non-session days 302).

Bill-citation gold (`data/eval/bill-gold-2024q1.json`): 11,968 activities
cite a bill; 4,391 bills are cited by both an activity and a CREC
granule; **10,544 gold activities, ~362k (activity, granule) pairs** —
~300× the RIN gold's activity count. Known structure to respect:

- **Mega-bill skew**: appropriations/supplemental vehicles dominate
  (hr815: 273 granules; hr2882: 157; hr4366: 108). Gold granules per
  activity: median 8, p95 164. Per-activity recall@k handles this better
  than pair-level metrics; consider class-weighted or
  procedural-granule-filtered variants.
- **Mention quality varies**: Daily Digest listings and roll-call pages
  cite dozens of bills each; substantive debate is a subset. "Mentions
  the bill" is recall-grade relevance, right for candidate-generation
  eval.
- **Same citation leak as RINs, bigger**: bill tokens appear verbatim on
  both sides, so unmasked lexical rankers win trivially. Mask bill-shaped
  citations from queries (per the RIN precedent) to measure semantic
  matching; the unmasked variant measures the exact-citation join, which
  the linker gets for free anyway as a structured prior.

### CREC grid results (2026-10, data/eval/crec-grid-2024q1.json)

10,544 masked-citation gold activities vs 6,664 granules. success@k =
share of activities with ≥1 gold granule in the top k (recall@k is
ceiling-limited here: median gold set 8, p95 164).

| ranker (masked) | succ@1 | succ@10 | succ@100 | MRR |
|---|---|---|---|---|
| tfidf-cosine (2009) | .13 | .33 | .53 | .20 |
| bm25-weighted-cosine | .21 | .41 | .63 | .28 |
| **bm25** | **.23** | **.46** | **.67** | **.31** |
| dense (bge-small) | .19 | .36 | .49 | .25 |
| bm25 unmasked (leak ref) | .28 | .52 | .73 | .36 |

Findings:

1. From topic text alone (citations masked), BM25 surfaces a relevant
   floor-activity granule in the top 10 for ~46% of all 10,544
   activities. Given much of the gold is procedural mentions with no
   semantic trace (roll calls, digests), this is a strong semantic
   baseline, not a weak one.
2. **The citation leak is modest here** (+5–6 pp success@10), unlike the
   RIN case: tokenized bill numbers ("788") are noisy page-number-like
   tokens, where "aa43" was nearly unique. Masking stays the convention;
   the gap measures what the explicit join adds lexically.
3. Engine ordering on long documents replicates a third time:
   bm25 > bm25-weighted cosine > dense > raw-tf tf*idf (2009 last).
   Dense trails lexical here — 512-token truncation on long granules and
   procedural text both hurt; chunked embeddings remain the known fix.
4. Architecture consequence: the **exact-citation join is the primary
   linker** for the 22% of activities that cite bills (perfect precision
   by construction — it *is* the gold); rankers are the fallback for
   everything else. Eval measures the fallback.
