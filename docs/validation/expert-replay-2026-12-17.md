# Is historical replay a reason to add Rust?

**Keep the Python implementation.** A comparison previously decoded the
same log four times and could report a removal when an earlier-sorting
relationship pushed an existing one off the first page. One request now
uses one event snapshot and compares the full membership before limiting
the details. An exact lookup reconstructs only the requested endpoints.
Both changes preserve a single owner for evidence.

## Reproducing the comparison

Use the [benchmark](../../scripts/benchmark_expert_history.py) from this
revision with each wheel installed into its own clean environment.
Run it outside the source checkout. Compare
[baseline](https://github.com/blisspixel/deepr/commit/892bd9e8) and
[replay change](https://github.com/blisspixel/deepr/commit/2236f914).
Both identify as 2.51.26. These measurements isolate the replay change
before the subsequent wiki checks. They are not timings of a published wheel.

~~~bash
python benchmark_expert_history.py --owners 1 --runs 100
python benchmark_expert_history.py --owners 6 --runs 100
~~~

December 17, 2026 Pacific time. One AMD Ryzen 9 5950X workstation with 32
logical processors, Windows 11 and Ubuntu under WSL2 with its own Linux
filesystem. Both used CPython 3.15.2. Each disposable expert has eight
4,096-byte documents, 256 claims and four dated versions per claim. Each
visit verifies all eight sources, checks one earlier claim, retrieves four
passages and rebuilds an unchanged wiki with no model findings. The six
experts run sequentially. Model wait and API cost are zero.

Each sample starts a new Python worker, then repeats the visit in the
same process. The cold total includes worker launch, imports and first
use. The OS file cache was not flushed. The initial wiki creation is
outside timing. One separate control compares the two earlier dates for
all 256 claims of the first owner. The same control runs once per sample
at both fleet sizes. Digests of the returned history packet, passages and
wiki identity match across both platforms and revisions for each fleet size.
Regression tests separately cover changes outside the first 200 edges.

## Results

All times are p95 milliseconds, baseline to revised. The final column
is the estimated maximum warm improvement left if exact history took zero
time. It subtracts the stage from each revised sample before recomputing
p95. It is not a forecast of a native implementation.

| Host | Experts | Cold visit | Warm visit | Exact history | One expert diff | Warm history bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | 1 | 1466.5 to 569.5 | 128.9 to 63.3 | 23.4 to 11.4 | 133.7 to 41.1 | 20.1% |
| Windows | 6 | 1685.4 to 1136.2 | 582.0 to 400.9 | 136.5 to 78.9 | 102.8 to 38.5 | 20.2% |
| Linux | 1 | 268.7 to 357.8 | 27.9 to 30.0 | 16.0 to 12.7 | 53.8 to 39.7 | 43.7% |
| Linux | 6 | 615.8 to 408.5 | 243.8 to 137.8 | 134.6 to 57.0 | 93.9 to 29.1 | 41.7% |

The [machine-readable results](artifacts/expert-replay-2026-12-17.json)
include nearest-rank p50, p95 and p99 timings for wall clock, process CPU,
worker startup, verification, retrieval, serialization, replay and wiki
work. Time is in milliseconds. Peak resident memory is in KiB and is a
process high-water mark, so the warm measurement can include the cold peak.
See [Python clocks](https://docs.python.org/3/library/time.html),
[Windows process counters](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters)
and [Linux resource usage](https://man7.org/linux/man-pages/man2/getrusage.2.html).

## Limits and decision

The measured comparison got faster in each cell. The whole visit did not
always improve. A single Linux expert had worse cold and warm p95 despite
faster lookup. Worker launch and unrelated stages also moved. Both systems
share a machine, with background development work. The one-expert runs
measured baseline first and the six-expert runs reversed that order.
Repeated processes and warmups help expose variation as described in
[the benchmark guidance](https://pyperf.readthedocs.io/en/latest/run_benchmark.html).
These are diagnostics, not a controlled estimate of a speedup.

The unmodified log read, native SHA-256, JSON decoding and a scratch
[SQLite indexed lookup](https://www.sqlite.org/queryplanner.html) are
separate, overlapping controls on the first expert. A point lookup fetches
four rows. It omits index construction, synchronization, crash recovery,
visibility rules and replay. It cannot replace the event log on this
evidence. Reuse decoded events within a comparison. Do not cache them
across requests without an invalidation and consistency design.

Prioritize a larger workload if users report long waits. Measure the
affected operation with actual findings and longer histories before
proposing a language change. The candidate remains deterministic replay,
after the reference and shadow paths exist. A native proposal still
needs the [adoption tests](../design/evidence-gated-polyglot-evolution.md)
at 100,000 and 1,000,000 events with process transfer, differential,
malformed input, recovery and rollback costs. No such prototype or adoption
claim is part of this measurement.
