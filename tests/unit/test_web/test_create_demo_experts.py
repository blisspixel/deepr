"""Regression tests for scripts/create_demo_experts.py ($0, idempotent v2 seeding)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from deepr.experts.beliefs import BeliefStore
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import canonical_expert_dir, evidence_graph_in, part_in
from deepr.experts.outcomes import ExpertOutcomeStore
from deepr.experts.playbooks import STATUS_REVIEWED, PlaybookStore
from deepr.observability.cost_ledger import CostLedger

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "create_demo_experts.py"


def _isolated_env(tmp_path: Path, monkeypatch) -> Path:
    data_dir = tmp_path / "data"
    experts_dir = tmp_path / "experts"
    reports_dir = tmp_path / "reports"
    costs_dir = tmp_path / "costs"
    for p in (data_dir, experts_dir, reports_dir, costs_dir):
        p.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("DEEPR_ENV_FILE", str(tmp_path / "absent.env"))
    monkeypatch.setenv("DEEPR_DATA_DIR", str(data_dir))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_dir))
    monkeypatch.setenv("DEEPR_REPORTS_PATH", str(reports_dir))
    monkeypatch.setenv("DEEPR_COST_DATA_DIR", str(costs_dir))
    monkeypatch.setenv("DEEPR_QUEUE_DB_PATH", str(tmp_path / "queue.db"))
    monkeypatch.setenv("DEEPR_BUDGET_FILE", str(tmp_path / "budget.json"))
    for window in ("JOB", "DAY", "WEEK", "MONTH"):
        monkeypatch.setenv(f"DEEPR_MAX_COST_PER_{window}", "0")
    return experts_dir


def test_create_demo_experts_seeds_rich_v2_state_idempotently_at_zero_cost(tmp_path: Path, monkeypatch) -> None:
    _isolated_env(tmp_path, monkeypatch)

    first = subprocess.run([sys.executable, str(SCRIPT_PATH)], capture_output=True, text=True, check=False)
    assert first.returncode == 0, first.stderr or first.stdout

    # Zero cost-ledger events on seeding.
    ledger = CostLedger()
    assert ledger.get_events() == []
    assert not ledger.ledger_path.exists()

    expected_names = ("Climate Science", "Rust Systems Programming", "Behavioral Economics")
    snapshots: dict[str, tuple[int, int, int, int]] = {}
    for name in expected_names:
        exp_dir = canonical_expert_dir(name)
        assert exp_dir.is_dir()

        # Corpus + Study + Brief + Evidence graph + Self account
        corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
        assert len(corpus.entries) >= 2
        assert part_in(exp_dir, "noticed").is_file()
        assert part_in(exp_dir, "hold_current").is_file()
        assert evidence_graph_in(exp_dir).is_file()
        assert (exp_dir / "knowledge" / "INDEX.md").is_file()
        self_data = json.loads(part_in(exp_dir, "self").read_text(encoding="utf-8"))
        assert self_data["chosen_name"]
        assert len(self_data["shifts"]) >= 1

        # Canonical TKG beliefs + edges
        belief_store = BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True)
        assert len(belief_store.beliefs) >= 2
        assert len(belief_store.edges) >= 1

        # Operator outcomes + reviewed playbooks with counterexamples
        outcomes = ExpertOutcomeStore(base_path=exp_dir.parent).load_all(name)
        assert len(outcomes) >= 2
        playbooks = PlaybookStore(name, directory=exp_dir).list_all()
        reviewed = [pb for pb in playbooks if pb.status == STATUS_REVIEWED]
        assert len(reviewed) >= 1
        assert all(pb.counterexamples for pb in reviewed)

        snapshots[name] = (
            len(corpus.entries),
            len(belief_store.beliefs),
            len(outcomes),
            len(playbooks),
        )

    # Re-run must be cleanly idempotent and still incur $0.00 ledger spend.
    second = subprocess.run([sys.executable, str(SCRIPT_PATH)], capture_output=True, text=True, check=False)
    assert second.returncode == 0, second.stderr or second.stdout
    assert CostLedger().get_events() == []
    for name in expected_names:
        exp_dir = canonical_expert_dir(name)
        assert snapshots[name] == (
            len(CorpusStore(name, storage_dir=exp_dir / "corpus").entries),
            len(BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True).beliefs),
            len(ExpertOutcomeStore(base_path=exp_dir.parent).load_all(name)),
            len(PlaybookStore(name, directory=exp_dir).list_all()),
        )
