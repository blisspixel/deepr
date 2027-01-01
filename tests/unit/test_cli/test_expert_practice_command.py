"""`deepr expert practice --show` must not mutate disk."""

from __future__ import annotations

import json

from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert


def _patch_home(tmp_path, monkeypatch):
    from deepr.experts import paths

    home = tmp_path / "experts"
    monkeypatch.setattr(paths, "canonical_expert_dir", lambda name: home / name)

    class FakeProfile:
        name = "Subject"

    class FakeStore:
        def __init__(self, **_kwargs):
            pass

        def load(self, name, **_kwargs):
            return FakeProfile() if name == "Subject" else None

    monkeypatch.setattr("deepr.experts.profile.ExpertStore", FakeStore)
    return home / "Subject"


class TestPracticeShowIsReadOnly:
    def test_show_does_not_create_a_file(self, tmp_path, monkeypatch):
        directory = _patch_home(tmp_path, monkeypatch)
        directory.mkdir(parents=True)

        result = CliRunner().invoke(expert, ["practice", "Subject", "--show"])
        assert result.exit_code == 2
        assert "no research practice" in result.output
        assert not (directory / "attend" / "practice.json").exists()

    def test_show_does_not_rewrite_an_existing_file(self, tmp_path, monkeypatch):
        directory = _patch_home(tmp_path, monkeypatch)
        path = directory / "attend" / "practice.json"
        path.parent.mkdir(parents=True)
        original = {
            "expert": "Subject",
            "updated_at": "2026-01-01T00:00:00+00:00",
            "pursuits": [{"question": "Q", "status": "open"}],
            "watches": [],
            "interests": [],
        }
        path.write_text(json.dumps(original), encoding="utf-8")

        result = CliRunner().invoke(expert, ["practice", "Subject", "--show", "--json"])
        assert result.exit_code == 0, result.output
        assert json.loads(path.read_text(encoding="utf-8"))["updated_at"] == "2026-01-01T00:00:00+00:00"

    def test_show_refuses_an_unreadable_file(self, tmp_path, monkeypatch):
        directory = _patch_home(tmp_path, monkeypatch)
        path = directory / "attend" / "practice.json"
        path.parent.mkdir(parents=True)
        path.write_text("{not json", encoding="utf-8")

        result = CliRunner().invoke(expert, ["practice", "Subject", "--show"])
        assert result.exit_code == 2
        assert "unreadable" in result.output
        assert path.read_text(encoding="utf-8") == "{not json"


class TestPracticeRequiresACitedBrief:
    def test_update_refuses_without_a_brief(self, tmp_path, monkeypatch):
        directory = _patch_home(tmp_path, monkeypatch)
        directory.mkdir(parents=True)

        called: list[object] = []
        monkeypatch.setattr(
            "deepr.cli.commands.semantic.expert_practice.build_study_backend",
            lambda **kwargs: called.append(kwargs) or (_ for _ in ()).throw(AssertionError("backend")),
        )

        result = CliRunner().invoke(expert, ["practice", "Subject", "--local"])
        assert result.exit_code == 2
        assert "cannot keep a practice" in result.output
        assert called == []
        assert not (directory / "attend" / "practice.json").exists()


def _episode_fixture(tmp_path, monkeypatch):
    from importlib import import_module

    cmd = import_module("deepr.cli.commands.semantic.expert_practice")
    from deepr.experts.brief_contracts import ExpertBrief, Position
    from deepr.experts.evidence_graph import build_graph
    from deepr.experts.profile import ExpertProfile

    directory = _patch_home(tmp_path, monkeypatch)
    directory.mkdir(parents=True)
    path = directory / "attend" / "practice.json"
    path.parent.mkdir()
    (directory / "profile.json").write_text(
        json.dumps(ExpertProfile(name="Subject", vector_store_id="").to_dict()), encoding="utf-8"
    )
    brief = directory / "brief.json"
    brief.write_text(
        json.dumps(
            ExpertBrief(
                expert_name="Subject",
                orientation="Material A",
                positions=[
                    Position(question="Q", stance="A", reasoning="B", would_change_my_mind="C", supported_by=["f"])
                ],
            ).to_dict()
        ),
        encoding="utf-8",
    )
    graph = directory / "graph.json"
    from types import SimpleNamespace

    graph.write_text(
        json.dumps(
            build_graph(
                expert_name="Subject",
                brief=ExpertBrief.from_dict(json.loads(brief.read_bytes())),
                study=SimpleNamespace(findings=[SimpleNamespace(finding_id="f", title="F", corpus_shas=["a" * 64])]),
                corpus_entries=[SimpleNamespace(sha256="a" * 64, title="example.org")],
            ).to_dict()
        ),
        encoding="utf-8",
    )
    card = directory / "card.json"
    card.write_text(
        json.dumps({"expert_name": "Subject", "open_questions": ["Q"], "chosen_name": "Subject"}), encoding="utf-8"
    )
    monkeypatch.setattr(cmd, "canonical_expert_dir", lambda name: directory)
    monkeypatch.setattr(cmd, "canonical_practice_path", lambda name: path)
    monkeypatch.setattr(cmd, "hold_current_path", lambda name: brief)
    monkeypatch.setattr(cmd, "self_path", lambda name: card)
    monkeypatch.setattr(cmd, "evidence_graph_in", lambda root: graph)
    monkeypatch.setattr(cmd, "part_in", lambda root, name: directory / "viva.json")
    return cmd, path, brief, graph, directory


def test_episode_same_material_skips_model_and_no_raw_prompt(tmp_path, monkeypatch):
    cmd, path, _brief, graph, _directory = _episode_fixture(tmp_path, monkeypatch)
    calls = []

    class FakeBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            calls.append(prompt)
            return json.dumps(
                {
                    "reviewed": [{"question": "Q", "verdict": "answered", "resolution": "Proposed answer."}],
                    "new_pursuits": [],
                    "interests": [],
                }
            )

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: FakeBackend())
    runner = CliRunner()
    result = runner.invoke(expert, ["practice", "Subject", "--local", "--json"])
    assert result.exit_code == 0, result.output
    first = path.read_bytes()
    stored = json.loads(first)
    assert stored["pursuits"][0]["status"] == "open"
    assert stored["pursuits"][0]["proposed_answers"][0]["resolution"] == "Proposed answer."
    assert len(stored["episodes"]) == 1
    episode = stored["episodes"][0]
    assert episode["prior_sha"] is None and episode["artifact_hashes"]["viva"] is None
    assert stored["pursuits"][0]["proposed_answers"][0]["material_sha"] == episode["material_sha"]
    assert episode["material_sha"] != episode["input_sha"]
    assert episode["status"] == "practice_changed" and episode["model_changed"] is True
    assert "prompt" not in stored["episodes"][0] and "response" not in stored["episodes"][0]
    # A changing graph timestamp is not a new evidence revision.
    revised = json.loads(graph.read_bytes())
    revised["built_at"] = "later"
    graph.write_text(json.dumps(revised), encoding="utf-8")
    result = runner.invoke(expert, ["practice", "Subject", "--local", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["practice_update_status"] == "no_new_material"
    assert len(calls) == 1 and path.read_bytes() == first


def test_corrupt_and_stale_practice_cannot_be_replaced(tmp_path, monkeypatch):
    cmd, path, _brief, _graph, _directory = _episode_fixture(tmp_path, monkeypatch)
    path.write_bytes(b"{bad")
    called = []
    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: called.append(1))
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local"])
    assert result.exit_code == 2 and called == [] and path.read_bytes() == b"{bad"
    old = {"expert": "Subject", "pursuits": [{"question": "Old"}]}
    path.write_text(json.dumps(old), encoding="utf-8")
    replacement = {"expert": "Subject", "pursuits": [{"question": "Concurrent"}]}

    class RacingBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            path.write_text(json.dumps(replacement), encoding="utf-8")
            return json.dumps({"reviewed": [], "new_pursuits": [], "interests": []})

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: RacingBackend())
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local"])
    assert result.exit_code == 2
    assert json.loads(path.read_bytes()) == replacement


def test_stale_material_cannot_publish(tmp_path, monkeypatch):
    cmd, path, brief, _graph, _directory = _episode_fixture(tmp_path, monkeypatch)

    class RacingBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            current = json.loads(brief.read_bytes())
            current["orientation"] = "Changed during call."
            brief.write_text(json.dumps(current), encoding="utf-8")
            return json.dumps({"reviewed": [], "new_pursuits": [], "interests": []})

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: RacingBackend())
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local"])
    assert result.exit_code == 2
    assert not path.exists()


def test_no_change_receipt_and_exact_snapshot_presence(tmp_path, monkeypatch):
    cmd, path, brief, _graph, directory = _episode_fixture(tmp_path, monkeypatch)
    absent = directory / "absent.json"
    assert cmd._snapshot(absent) == (None, None)
    absent.write_text('{"state":"absent"}', encoding="utf-8")
    assert cmd._snapshot(absent)[1] is not None

    class QuietBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            return json.dumps({"reviewed": [], "new_pursuits": [], "interests": []})

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: QuietBackend())
    runner = CliRunner()
    assert runner.invoke(expert, ["practice", "Subject", "--local"]).exit_code == 0
    raw = json.loads(brief.read_bytes())
    raw["orientation"] = "Material B"
    brief.write_text(json.dumps(raw), encoding="utf-8")
    assert runner.invoke(expert, ["practice", "Subject", "--local"]).exit_code == 0
    last = json.loads(path.read_bytes())["episodes"][-1]
    assert last["status"] == "no_change"
    # A changed brief with the same watches can update the watch material
    # fingerprint, without changing any of the actual decisions.
    assert last["seeded_changed"] is False and last["model_changed"] is False
    assert not any(last["changes"].values())


def test_invalid_present_optional_artifacts_and_captured_stage_hold(tmp_path, monkeypatch):
    cmd, path, brief, graph, directory = _episode_fixture(tmp_path, monkeypatch)
    called = []
    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: called.append(1))
    runner = CliRunner()
    for candidate in ({}, {"expert": "Other", "nodes": [], "edges": [], "load_bearing_sources": []}):
        graph.write_text(json.dumps(candidate), encoding="utf-8")
        assert runner.invoke(expert, ["practice", "Subject", "--local"]).exit_code == 2
        assert called == [] and not path.exists()
    graph.unlink()
    for file, candidate in (
        ("card.json", {"expert_name": "Other", "open_questions": []}),
        ("viva.json", {"expert": "Other", "reading_queue": []}),
    ):
        file_path = directory / file
        file_path.write_text(json.dumps(candidate), encoding="utf-8")
        assert runner.invoke(expert, ["practice", "Subject", "--local"]).exit_code == 2
        assert called == [] and not path.exists()
        file_path.unlink()
    raw = json.loads(brief.read_bytes())
    raw["positions"] = []
    brief.write_text(json.dumps(raw), encoding="utf-8")
    assert runner.invoke(expert, ["practice", "Subject", "--local"]).exit_code == 2
    assert called == [] and not path.exists()


def test_output_cap_preserves_state(tmp_path, monkeypatch):
    cmd, path, _brief, _graph, _directory = _episode_fixture(tmp_path, monkeypatch)
    prior = {"expert": "Subject", "pursuits": [{"question": "Q"}]}
    path.write_text(json.dumps(prior), encoding="utf-8")
    old = path.read_bytes()

    class LongBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            return json.dumps(
                {
                    "reviewed": [],
                    "new_pursuits": [{"question": "New", "why_it_matters": "x" * 6000}],
                    "interests": [],
                }
            )

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: LongBackend())
    monkeypatch.setattr(cmd, "_MAX_SNAPSHOT_BYTES", 6500)
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local"])
    assert result.exit_code == 2 and path.read_bytes() == old


def test_markdown_symlink_held_before_dispatch(tmp_path, monkeypatch):
    import pytest

    cmd, path, _brief, _graph, directory = _episode_fixture(tmp_path, monkeypatch)
    sentinel = directory / "untouched.txt"
    sentinel.write_text("original", encoding="utf-8")
    try:
        path.with_suffix(".md").symlink_to(sentinel)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    calls = []
    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: calls.append(1))
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local", "--markdown"])
    assert result.exit_code == 2 and calls == [] and not path.exists()
    assert sentinel.read_text(encoding="utf-8") == "original"


def test_absent_graph_and_valid_empty_graph_are_distinct(tmp_path, monkeypatch):
    from deepr.experts.evidence_graph import EvidenceGraph

    cmd, _path, _brief, graph, _directory = _episode_fixture(tmp_path, monkeypatch)
    graph.unlink()
    _data, absent_hashes, _material, absent_input, absent_watch = cmd._capture_inputs("Subject")
    graph.write_text(json.dumps(EvidenceGraph(expert_name="Subject").to_dict()), encoding="utf-8")
    _data, present_hashes, _material, present_input, present_watch = cmd._capture_inputs("Subject")
    assert absent_hashes["graph"] is None and present_hashes["graph"] is not None
    # An empty graph cannot match the cited brief position, so both are deferred.
    assert absent_input != present_input and absent_watch is None and present_watch is None


def test_markdown_failure_reports_json_commit(tmp_path, monkeypatch):
    cmd, path, _brief, _graph, _directory = _episode_fixture(tmp_path, monkeypatch)

    class QuietBackend:
        cost_note = "$0 fixture"

        async def completion(self, prompt):
            return json.dumps({"reviewed": [], "new_pursuits": [], "interests": []})

    def failed_markdown(*args, **kwargs):
        raise OSError("synthetic")

    monkeypatch.setattr(cmd, "build_study_backend", lambda **kw: QuietBackend())
    monkeypatch.setattr(cmd, "atomic_write_text", failed_markdown)
    result = CliRunner().invoke(expert, ["practice", "Subject", "--local", "--markdown"])
    assert result.exit_code == 2 and "JSON was committed" in result.output
    assert len(json.loads(path.read_bytes())["episodes"]) == 1


def test_watch_projection_uses_current_brief_and_deterministic_full_graph(monkeypatch):
    from copy import deepcopy
    from importlib import import_module
    from types import SimpleNamespace

    from deepr.experts.evidence_graph import build_graph

    cmd = import_module("deepr.cli.commands.semantic.expert_practice")
    ids = [f"{i:064x}" for i in range(1, 7)]
    position = SimpleNamespace(question="Q", stance="A", likelihood="likely", confidence="high", supported_by=["f"])
    brief = SimpleNamespace(positions=[position])
    study = SimpleNamespace(findings=[SimpleNamespace(finding_id="f", title="F", corpus_shas=ids)])
    entries = [SimpleNamespace(sha256=key, title=f"Source {i}") for i, key in enumerate(ids)]
    graph = build_graph(expert_name="Subject", study=study, brief=brief, corpus_entries=entries).to_dict()
    captured = {"positions": [vars(position)]}
    revision, rows = cmd._qualified_watch_projection(graph, captured)
    assert revision is not None and rows == [(f"Source {i}", 1) for i in range(5)]
    # Both cached subsets are valid canonical top-five ties.
    alternate = deepcopy(graph)
    alternate["load_bearing_sources"] = [{"source": f"Source {i}", "positions": 1} for i in range(1, 6)]
    assert cmd._qualified_watch_projection(alternate, captured) == (revision, rows)
    assert cmd._qualified_watch_projection(graph, {**captured, "orientation": "new prose"}) == (revision, rows)
    wrong = {"positions": [{**vars(position), "stance": "revised"}]}
    assert cmd._qualified_watch_projection(graph, wrong) == (None, [])
    wrong = {"positions": [{**vars(position), "supported_by": ["other"]}]}
    assert cmd._qualified_watch_projection(graph, wrong) == (None, [])
    entries[1].title = entries[0].title
    duplicate = build_graph(expert_name="Subject", study=study, brief=brief, corpus_entries=entries).to_dict()
    assert cmd._qualified_watch_projection(duplicate, captured) == (None, [])
    # A genuine support-path revision, not just a refresh, changes the watch identity.
    study.findings[0].corpus_shas = ids[:4]
    entries[1].title = "Source 1"
    revised = build_graph(expert_name="Subject", study=study, brief=brief, corpus_entries=entries).to_dict()
    assert cmd._qualified_watch_projection(revised, captured)[0] != revision
    # Exactly six actual support paths are accepted at the injected cap.
    # Reducing the cap by one refuses before path materialization.
    import pytest

    monkeypatch.setattr(cmd, "_MAX_WATCH_SUPPORT_PATHS", 6)
    assert cmd._qualified_watch_projection(graph, captured) == (revision, rows)
    monkeypatch.setattr(cmd, "_MAX_WATCH_SUPPORT_PATHS", 5)
    with pytest.raises(cmd.PracticeHeld, match="watch_support_path_limit"):
        cmd._qualified_watch_projection(graph, captured)
    # Two positions share one finding; the budget counts the aggregate.
    study.findings[0].corpus_shas = ids
    second_position = SimpleNamespace(**{**vars(position), "question": "Q2"})
    brief.positions.append(second_position)
    shared = build_graph(expert_name="Subject", study=study, brief=brief, corpus_entries=entries).to_dict()
    both = {"positions": [vars(position), vars(second_position)]}
    monkeypatch.setattr(cmd, "_MAX_WATCH_SUPPORT_PATHS", 12)
    assert cmd._qualified_watch_projection(shared, both)[0] is not None
    monkeypatch.setattr(cmd, "_MAX_WATCH_SUPPORT_PATHS", 11)
    with pytest.raises(cmd.PracticeHeld, match="watch_support_path_limit"):
        cmd._qualified_watch_projection(shared, both)
    # A compact graph cannot repeat giant or noncanonical identifiers into
    # an unbounded canonical path digest, even below the path-count cap.
    monkeypatch.setattr(cmd, "_MAX_WATCH_SUPPORT_PATHS", 100_000)
    for invalid_id in ("x" * 129, "source\ncontrol", "source-漢", "source space"):
        invalid = deepcopy(graph)
        old_id = ids[0]
        for node in invalid["nodes"]:
            if node["id"] == old_id:
                node["id"] = invalid_id
        for edge in invalid["edges"]:
            if edge["to"] == old_id:
                edge["to"] = invalid_id
        with pytest.raises(cmd.PracticeHeld, match="invalid_graph_id"):
            cmd._qualified_watch_projection(invalid, captured)
        invalid_edge = deepcopy(graph)
        invalid_edge["edges"][0]["to"] = invalid_id
        with pytest.raises(cmd.PracticeHeld, match="invalid_graph_id"):
            cmd._qualified_watch_projection(invalid_edge, captured)
    boundary = deepcopy(graph)
    for node in boundary["nodes"]:
        if node["id"] == ids[0]:
            node["id"] = "x" * 128
    for edge in boundary["edges"]:
        if edge["to"] == ids[0]:
            edge["to"] = "x" * 128
    assert cmd._qualified_watch_projection(boundary, captured)[0] is not None


def test_completion_accepts_noncoroutine_awaitable():
    import asyncio
    from importlib import import_module

    cmd = import_module("deepr.cli.commands.semantic.expert_practice")

    class BackendResult:
        def __await__(self):
            async def resolve():
                return "ok"

            return resolve().__await__()

    assert asyncio.run(cmd._await_completion(BackendResult())) == "ok"
