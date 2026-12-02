# Distillr source ingestion

Distillr builds a library of Markdown artifacts from source material. Deepr's
Distillr skill is available for inventory. External skill execution is gated.
Loading this description grants no permission to search, ingest, spend or
write expert state.

## Reading an existing handoff

Start with the question and the source needed to answer it. A
`find_insights` result names an artifact path, a preview, its type and
origin, and the logical Markdown digest of the ranked snapshot. The count is
the number of search hits. A high rank or a repeated recommendation provides
a reason to inspect the source.

When reviewing a supplied `read_insight` response, check which snapshot and
range it describes. A digest conflict, a missing section, or an unavailable
artifact leaves the requested text unavailable. A successful section read
can still be truncated. Keep the original source locator, producer, dates
and qualifications alongside the delivered text. The digest identifies
normalized Markdown. Verification of an original video, paper or quotation
requires a trace to that source.

## Staging and review

The in-memory parser `KnowledgeAbsorber.categorize_distillr_response`
retains search previews as discovery records, explicit ingestion counts and
errors as metadata, and supplied excerpts as material for review. Original
response fields remain available for inspection. A declared source kind is
copied when present. Claim confidence is unassessed.

For a question about a recommendation, cite the comment and identify whose
view it represents. For a claim about the speaker, inspect a retained passage
and its locator. A missing transcript leaves that attribution unresolved.
Keep duplicate recommendations traceable to their common origin.

Canonical admission belongs to Deepr's explicit verification and application
paths. A stage record confers no write authority. External discovery,
ingestion, refresh and synthesis remain subject to capacity and spend controls.
