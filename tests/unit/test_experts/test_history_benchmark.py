"""The performance study measures offline reads with fixed outputs."""

import pytest

from scripts.benchmark_expert_history import describe, probes, seed, visit


def test_replay_measurement_has_a_fixed_semantic_result(tmp_path):
    seed(tmp_path, 1)
    cold = visit(tmp_path, 1)
    warm = visit(tmp_path, 1)
    assert cold["digest"] == warm["digest"]
    assert set(warm["stages"]) == {"open", "verify", "history", "retrieve", "wiki", "serialize"}
    assert all(value >= 0 for value in probes(tmp_path).values())
    path = next((tmp_path / "owner0" / "corpus" / "sources").rglob("*.md"))
    path.write_text("Substituted text", encoding="utf-8")
    with pytest.raises(RuntimeError, match="verification"):
        visit(tmp_path, 1)


def test_nearest_rank_does_not_interpolate_tail_samples():
    assert describe(list(range(100, 0, -1))) == {"p50": 50, "p95": 95, "p99": 99}
