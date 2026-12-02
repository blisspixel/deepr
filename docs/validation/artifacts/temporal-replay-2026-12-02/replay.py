"""Replay an earlier cutoff before and after a restatement and a revision."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.perspective import temporal_edges
from deepr.experts.position_ledger import PositionLedger, record_brief

CUTOFF = "2026-04-04T00:00:00+00:00"
WRITE_TIMES = [f"2026-04-{day:02}T00:00:00+00:00" for day in (1, 8, 10)]


def snapshot(store: BeliefStore, ledger: PositionLedger) -> dict:
    (edge,) = temporal_edges(store, observed_until=CUTOFF, valid_at=CUTOFF)["edges"]
    (position,) = ledger.as_of(CUTOFF)
    fields = position.to_dict()
    return {
        "edge": {key: edge[key] for key in ("provenance", "temporal_contexts")},
        "position": {
            key: fields[key]
            for key in (
                "stance",
                "recorded_at",
                "superseded_at",
                "supersession_reason",
                "corpus_fingerprint",
                "corroborated_over",
            )
        },
    }


def replay(root: Path) -> dict:
    store = BeliefStore("Fixture", storage_dir=root)
    endpoints = []
    for claim in ("Catalog reading", "Dated bulletin"):
        belief, _ = store.add_belief(Belief(claim=claim, domain="fixture", confidence=0.5), check_conflicts=False)
        endpoints.append(belief.id)

    ledger = PositionLedger("Fixture")
    for count, (stamp, stance) in enumerate(
        zip(WRITE_TIMES, ("First edition", "First edition", "Revised edition"), strict=True), 1
    ):
        position = SimpleNamespace(question="Which catalog edition?", stance=stance)
        record_brief(ledger, [position], at=stamp, corpus_fingerprint=f"fixture-snapshot-{count}")
        if count <= 2:
            store.add_edge(
                *endpoints,
                "derived_from",
                provenance=f"fixture-source-{count}",
                temporal_context={"valid_from": "2026-04-01", "observed_at": stamp},
            )
        if count == 1:
            before = snapshot(store, ledger)
    reloaded_store = BeliefStore("Fixture", storage_dir=root)
    after = snapshot(reloaded_store, PositionLedger.from_dict(ledger.to_dict()))
    return {"cutoff": CUTOFF, "write_times": WRITE_TIMES, "before": before, "after": after}


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        print(json.dumps(replay(Path(temp)), indent=2))
