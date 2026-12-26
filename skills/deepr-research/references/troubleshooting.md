# Troubleshooting reference

## Start with read-only diagnostics

```bash
deepr --version
deepr doctor --skip-connectivity --json
deepr capacity --json
deepr costs doctor
```

Do not print credentials, raw vendor CLI output, private paths, or full provider
responses.

## Capacity and accounting errors

| Condition | Action |
|-----------|--------|
| Provider key missing | Configure the explicitly selected provider or stop |
| Budget insufficient | Return the required hard envelope and ask before changing it |
| Metered expert accounting unavailable | Use `$0` local read-only consultation or stop |
| Parent budget unavailable | Report the block; do not split into metered jobs to bypass it |
| Hosted context unavailable | Use local source packs; do not upload or attach vectors |
| Reservation/ledger unavailable | Keep the job queued or blocked; do not dispatch |
| Ambiguous provider failure | Do not resubmit automatically; reconcile settlement first |

Never switch providers or capacity classes silently. Each attended metered
attempt requires its own explicit `budget authorize` confirmation and reservation.

## Local Ollama / pinned llama.cpp

A scheduled local `busy` result is expected defensive behavior. Report the
retry time and stop. The bounded cadence is 30 minutes, then 2 hours, then 6
hours. Do not sleep for that interval inside the current process and do not
fall through to plan or paid API capacity.

For `unknown` local capacity or missing local executables, report that
readiness could not be proven and stop rather than falling back.

## Plan-quota CLIs

- All production plan-quota adapters are execution-blocked.
- Treat CLI presence as inventory visibility only, never proof of quota.
- Reject API-key-authenticated children and blocked adapters cleanly.

## Research jobs

Use the job id returned by an existing accepted job. A provider job can take
longer than an estimate. Inspect status or returned resource URIs; do not
declare failure from elapsed time alone. Cancellation may still settle nonzero
cost.

If a job reports a malformed result or invalid usage, keep the typed failure
and conservative accounting. Do not fabricate a report from partial metadata.

## Expert state

If an expert answer is stale or low-confidence, surface the gap. Suggest an
explicit `--local` sync or absorb workflow when local hardware is available.
Do not enable agentic mode or claim that conversation updated beliefs.

If a derived digest or handoff is inconsistent, regenerate it from canonical
structured state. Never hand-edit the derived file as authority.

## Reporting a defect

Include the version, typed error code, sanitized trace/job id, operating system,
and exact read-only diagnostic output needed to reproduce. Keep secrets and
private content out of issues and logs.
