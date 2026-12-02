# Distillr source handoff

A search on a retained library returns ranked artifact previews. Deepr v2.51.16
used the result count to report newly ingested sources. It also labeled
recommendations as papers. This can change a reader's interpretation before
the reader sees a passage.

Keep the existing in-memory parser and return shape. Distinguish discovery
previews, operation metadata and supplied material in the category field.
Copy an unambiguous declared source kind. Conflicting labels remain in the raw entry. Preserve the producer's
artifact type, path, origin, logical Markdown digest and read range as separate
metadata. The whole-artifact digest also accompanies section reads. Computing
a digest of a section cannot authenticate the original media.

A parser can report which text arrived and whether the producer reported an
error. It lacks the question, underlying source and review needed to assign
claim confidence. Distillr records therefore carry an unassessed confidence
value. Keep the sanitizer on the display text and keep original data available
for inspection. A preview, ingestion receipt or changed-snapshot response must
never be described as a delivered source passage.

Connecting this parser to automatic canonical writes would bypass the existing
admission decision. Adding another importer would duplicate Distillr's job.
Instead, exercise an explicitly selected artifact through the existing local
maintenance and consultation paths in an isolated expert. Retain any failure
to recover the original passage or to attribute a claim. The experiment in
[#315](https://github.com/blisspixel/deepr/issues/315) remains bounded to fixtures.

Upstream contracts were inspected at commit 58fd4860.
[Search and range reads](https://github.com/pueo-labs/distillr/blob/58fd4860530e95a0b751aa0b65453454d39ca226/distill/mcp/tools/find.py)
and [snapshot metadata](https://github.com/pueo-labs/distillr/blob/58fd4860530e95a0b751aa0b65453454d39ca226/distill/mcp/tools/evidence.py).
