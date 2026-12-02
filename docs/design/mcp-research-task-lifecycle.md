# Durable research handles for external harnesses

Design decision for [#367](https://github.com/blisspixel/deepr/issues/367),
2026-12-02. Target the Tasks extension for clients that negotiate it. The
current release offers Deepr job tools. The implementation gate below
precedes any new capability advertisement. [Pinned Tasks specification](https://github.com/modelcontextprotocol/ext-tasks/blob/cc9aaac1047a9440b07486e38f37060bbebeef4c/specification/2026-07-28/tasks.md)

A host needs to reconnect to work, inspect the original result, or respond to
a waiting request. Deepr owns the bounded research episode, its accounting and
its admitted evidence. The host owns the enclosing workflow. Distinguish
completion of the episode, acceptance of its result as evidence and admission
of a revised expert position. Each has a different owner and receipt.

| Transition or read | Required behavior and acceptance test |
| --- | --- |
| Submit | After request validation and admission, durably bind task, authoritative job, submitting principal, accepted bounds and request identity before returning the handle. Recover after process death on either side of the acknowledgment. A replay with uncertain submission must reconcile against the original job before dispatch. |
| Poll or reconnect | Reauthorize each get, update and cancellation against the server-derived identity and current scopes. Return the stored result or typed error for a terminal task. Test restart, expiry, unknown handles and a different principal. A shared credential cannot establish distinct individuals. |
| Request input | Persist the pending input key, original question, bounds and consumed resources. Repeated polls return the same request. Accept a response once, reject stale or conflicting responses, and preserve a decline across restart. Resume through normal admission with the original cumulative accounting. |
| Cancel or race with completion | Cooperate with the job owner. Report the winning durable terminal transition. Acknowledging cancellation intent and observing the worker stop are distinct events. Test cancellation before dispatch, after dispatch and concurrently with completion. |
| Release the result | Bind trace, source snapshot and artifact reference to the terminal result. Verify a reconnecting host receives the same conventional result as the existing job tool. An expired task conveys no ongoing authority. |

The [SQLite checkpoint manager](../../src/deepr/mcp/state/task_durability.py)
can recover job-linked state. Its row schema has no owner column, its lookup
uses a task ID, and its internal states include pending and paused. The
[request identity](../../src/deepr/mcp/request_context.py) already represents
transport authority. The [elicitation manager](../../src/deepr/mcp/state/elicitation.py)
tracks requests and responses in process. In a two-process local check on
v2.51.14, a fresh process recovered the committed fixture checkpoint and
could not recover its pending elicitation. Joining these pieces requires an
explicit durable link and transition semantics. Preserve old rows for their
existing callers. Require trustworthy provenance before exposing any existing
row externally. A configurable timeout on a checkpoint has different semantics
from a client-visible task retention TTL.

Three alternatives were considered. A job-ID alias loses the origin and
pending-input guarantees. A second general scheduler would duplicate the
queue and its spend boundaries. Advertising Tasks with polling only would
invite clients to rely on lifecycle operations that fail after restart.
Use the existing owners and an explicit mapping, first exercised with a
synthetic worker, two principals, an interrupted process and zero provider
charges. Keep legacy clients and modern clients without Tasks on the existing
return shape. Reading an artifact, answering an elicitation or resuming a task
grants no metered dispatch or canonical write. [Harness boundary](agentic-harness-boundary.md)

## Independent read-only skill publication

[#366](https://github.com/blisspixel/deepr/issues/366) has a different proof.
The [pinned Skills specification](https://github.com/modelcontextprotocol/ext-skills/blob/c040fe23ec084fbb540390f994a50c8c75e72f7b/specification/beta/skills.mdx)
requires complete frontmatter and a file manifest with byte sizes and
`sha256:` digests. Skill identity includes both the server and the SKILL.md
URI. Loading instructions confers no execution authority. Directory reads are
optional. Publish only the packaged plugin skill and its capability reference.

An installed v2.51.14 stdio probe saw no extension in modern discovery,
method-not-found for skills/list, skills/get and tasks/get, and invalid params
for a read of the proposed skill URI. Neither canonical plugin file matched
any member of the public wheel by SHA-256. Prove identity across the plugin,
sdist-built wheel and bytes returned over stdio before advertising Skills.
Keep verified package bytes available without the checkout or a network.
