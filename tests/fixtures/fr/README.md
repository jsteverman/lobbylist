# Federal Register documents fixtures — provenance

Fetched 2026-10-26 from
`https://www.federalregister.gov/api/v1/documents.json` with
`conditions[publication_date][gte]=2024-01-01`,
`conditions[publication_date][lte]=2024-03-31`, `per_page=20`, and an
explicit `fields[]` list (the API's default field set omits
`raw_text_url`, `docket_ids`, and `regulation_id_numbers`).

Real API response, trimmed from 20 results/page to 2, re-paginated as two
pages (4 documents total, `count`/`total_pages` adjusted). Page-1
`next_page_url` is the live response's real cursor URL, verbatim; page 2
omits the key, matching the API's last-page behavior. Document bodies are
verbatim. Selected the first four documents with a non-null abstract and
at least one docket ID or RIN.

Live corpus at fetch time: 6,835 documents for 2024-01-01..2024-03-31.

## fulltext-2024-06765-trimmed.txt

Fetched 2026-10-27 from the document's `raw_text_url`
(`.../full_text/text/2024/03/29/2024-06765.txt`). The endpoint serves
HTML-wrapped `<pre>` text (GPO format), 11,630 bytes; trimmed here to the
first ~2,100 bytes, cut at a complete tag boundary. Body is otherwise
verbatim. Note the truncation removes the closing `</pre>`.
