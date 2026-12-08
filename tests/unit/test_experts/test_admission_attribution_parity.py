"""Offline fixture tests for attribution and locator preservation through admission (#315)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from deepr.experts.beliefs import BeliefStore
from deepr.experts.maker_checker import CheckAssurance, CheckVerdict
from deepr.experts.profile import ExpertProfile
from deepr.experts.report_absorber import ReportAbsorber
from deepr.experts.semantic_model_gate import _mark_zero_dollar_client

ORIEL_PASSAGE = (
    "Workshop W4 Transcript (Oriel Studio)\n"
    "[03:12] Mira (W4): Use K6 Linen for indoor samples only; do not use it for outdoor exposure.\n"
)


class _StubClient:
    """Zero-dollar extraction stub returning one structured attributed claim."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs: Any) -> Any:
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(self._payload)))],
            usage=None,
        )


@pytest.mark.asyncio
async def test_oriel_admission_preserves_speaker_timestamp_locator_and_checker_trace(tmp_path: Path) -> None:
    expert = ExpertProfile(name="Oriel Fixture", vector_store_id="vs_fixture", domain="textile conservation")
    store = BeliefStore("Oriel Fixture", storage_dir=tmp_path / "beliefs")
    extraction_payload = {
        "claims": [
            {
                "statement": "K6 Linen is specified for indoor samples only.",
                "confidence": 0.9,
                "evidence": ["[03:12] Mira (W4): Use K6 Linen for indoor samples only."],
                "attribution": {
                    "speaker": "Mira",
                    "timestamp": "03:12",
                    "locator": "W4",
                    "source_kind": "transcript",
                },
            }
        ]
    }
    client = _mark_zero_dollar_client(_StubClient(extraction_payload), capacity_source="local")

    checker_inputs: list[tuple[str, str]] = []

    async def _checker(claim: str, evidence: str) -> CheckVerdict:
        checker_inputs.append((claim, evidence))
        return CheckVerdict(
            supported=True,
            assurance=CheckAssurance.CROSS_VENDOR,
            checker_vendor="fixture-checker",
            reason="Supported by transcript line from Mira at 03:12 in W4.",
        )

    absorber = ReportAbsorber(
        expert,
        client=client,
        model="local-fixture",
        belief_store=store,
        grounding_checker=_checker,
        estimated_cost=0.0,
    )
    result = await absorber.absorb(
        "file:Oriel Workshop W4.md",
        ORIEL_PASSAGE,
        min_confidence=0.6,
        verify_contradictions=False,
        verify_dedup=False,
    )

    assert result.added_count == 1
    assert len(result.checker_trace) == 1
    trace = result.checker_trace[0]
    assert trace.supported is True
    assert trace.attribution == {
        "speaker": "Mira",
        "timestamp": "03:12",
        "locator": "W4",
        "source_kind": "transcript",
    }
    assert "Mira" in checker_inputs[0][1]
    assert "03:12" in checker_inputs[0][1]
    assert "W4" in checker_inputs[0][1]
    assert "checker_trace" in result.to_dict()

    # Reopen persisted belief store and confirm attribution survives alongside file ref.
    reopened = BeliefStore("Oriel Fixture", storage_dir=tmp_path / "beliefs")
    (admitted,) = list(reopened.beliefs.values())
    # Attribution line must never lift the single-source tertiary trust ceiling.
    assert admitted._independent_source_count() <= 1
    assert admitted._trust_ceiling() == pytest.approx(0.60)
    joined_refs = "\n".join(admitted.evidence_refs)
    assert "report:file:Oriel Workshop W4.md" in admitted.evidence_refs
    assert "speaker=Mira" in joined_refs
    assert "timestamp=03:12" in joined_refs
    assert "locator=W4" in joined_refs
    assert "indoor samples only" in admitted.claim

    # Parity check against fresh passage reader: every attribution cue present in the
    # raw passage is preserved in the admitted belief's delivered evidence refs.
    for required_cue in ("K6 Linen", "indoor samples only", "Mira", "03:12", "W4"):
        assert required_cue in ORIEL_PASSAGE
        assert required_cue in f"{admitted.claim}\n{joined_refs}"
    assert "W5" not in ORIEL_PASSAGE
    assert "W5" not in f"{admitted.claim}\n{joined_refs}"


@pytest.mark.asyncio
async def test_refuted_candidate_still_records_checker_trace_without_writing_belief(tmp_path: Path) -> None:
    expert = ExpertProfile(name="Oriel Refuted", vector_store_id="vs_fixture", domain="textile conservation")
    store = BeliefStore("Oriel Refuted", storage_dir=tmp_path / "beliefs")
    extraction_payload = {
        "claims": [
            {
                "statement": "Workshop W5 recommends K6 Linen outdoors.",
                "confidence": 0.8,
                "evidence": ["[03:12] Mira (W4): Use K6 Linen for indoor samples only."],
                "attribution": {"speaker": "Mira", "timestamp": "03:12", "locator": "W4"},
            }
        ]
    }
    client = _mark_zero_dollar_client(_StubClient(extraction_payload), capacity_source="local")

    async def _refuting_checker(claim: str, evidence: str) -> CheckVerdict:
        return CheckVerdict(
            supported=False,
            assurance=CheckAssurance.UNVERIFIED,
            checker_vendor="fixture-checker",
            reason="W5 and outdoor use are unsupported by the supplied W4 excerpt.",
        )

    absorber = ReportAbsorber(
        expert,
        client=client,
        model="local-fixture",
        belief_store=store,
        grounding_checker=_refuting_checker,
        estimated_cost=0.0,
    )
    result = await absorber.absorb(
        "file:Oriel Workshop W4.md",
        ORIEL_PASSAGE,
        min_confidence=0.6,
        verify_contradictions=False,
        verify_dedup=False,
    )

    assert result.added_count == 0
    assert len(result.rejected) == 1
    assert len(result.checker_trace) == 1
    assert result.checker_trace[0].refuted is True
    assert "W5" in result.checker_trace[0].reason
    assert len(BeliefStore("Oriel Refuted", storage_dir=tmp_path / "beliefs").beliefs) == 0
