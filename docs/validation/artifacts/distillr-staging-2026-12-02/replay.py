"""Replay the offline Distillr staging comparison with the installed Deepr parser."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from deepr.experts.skills.knowledge_absorber import KnowledgeAbsorber


def main() -> None:
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "protocol.json").read_text(encoding="utf-8"))
    producer = json.loads((root / "producer.json").read_text(encoding="utf-8"))
    expected = json.loads((root / "staging.json").read_text(encoding="utf-8"))["candidate"]
    for hit in producer["search"]["results"]:
        path = hit["path"].removeprefix("topics/nacre/")
        source = protocol["world"][path]
        assert hashlib.sha256(source.encode()).hexdigest() == hit["content_sha256"], path

    digest = producer["read"]["delivered"]["whole_artifact_sha256"]
    assert producer["conflict"]["expected_content_sha256"] == digest
    assert producer["conflict"]["content_sha256"] != digest
    assert "content" not in producer["conflict"] and "content" not in producer["missing"]
    for operation, payload in producer.items():
        tool = "distillr/find_insights" if operation == "search" else "distillr/read_insight"
        rows = KnowledgeAbsorber().categorize_distillr_response(payload, tool=tool)
        projected = [
            {"text": row.text, "category": row.category, "source_type": row.source_type, "confidence": row.confidence}
            for row in rows
        ]
        assert projected == expected[operation], operation
        if operation == "search":
            assert [row.raw_data["entry"] for row in rows] == payload["results"]
        else:
            assert rows[0].raw_data == payload
    print("Replayed two discovery hits, one section read and two unavailable reads.")


if __name__ == "__main__":
    main()
