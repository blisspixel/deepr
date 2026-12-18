"""Timeline helpers for historical-evidence fixtures.

A fixture builds weeks of history in one test run. Belief events are written
with explicit past timestamps. Relationships are written through the store,
which stamps the real clock as their record time. A historical read answers
"what had this store recorded by the cutoff", so a fixture has to say when
each relationship was recorded, or every one of them looks like a write made
after the cutoff.
"""

from __future__ import annotations

from datetime import datetime

from deepr.experts.beliefs import BeliefStore
from deepr.experts.edge_temporal import parse_iso_temporal


def record_edges_when_observed(store: BeliefStore) -> None:
    """Declare that each relationship was recorded at the time it reports observing.

    This is the fixture's statement of its own timeline. It is not something
    production code may do: a writer cannot choose its record time.
    """
    for edge in store.edges.values():
        observed: list[datetime] = []
        for record in edge.observation_records:
            when = parse_iso_temporal(record["temporal_context"].get("observed_at", ""))
            if when is not None:
                record["recorded_at"] = when.isoformat()
                observed.append(when)
        for context in edge.temporal_contexts:
            when = parse_iso_temporal(context.get("observed_at", ""))
            if when is not None:
                observed.append(when)
        if observed:
            edge.created_at = min(observed)
