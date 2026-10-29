# LDA filings fixtures — provenance

Fetched 2026-10-26 from
`https://lda.senate.gov/api/v1/filings/?filing_year=2024&filing_period=first_quarter`
(301-redirects to `https://lda.gov/...`; followed). Real API response,
trimmed from 25 results/page to 2, re-paginated as two pages (4 filings
total, `count` adjusted to match; page-1 `next` rewritten to point at the
fixture's page 2). Filing bodies are verbatim. Selected the first four
filings on the live page that had non-empty lobbying-activity
descriptions: two RR registrations and two Q1 quarterly reports.

Live corpus at fetch time: 24,797 filings for 2024 / first_quarter.
