"""Offline replay of specialist continuity across a correction and a peer handoff."""

import hashlib
import json
from pathlib import Path

from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_profile_card import ExpertProfile, parse_profile
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.perspective_graph import build_perspective_graph
from deepr.experts.research_team import build_isolated_lane_input
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult

EARLY = "2026-10-01T10:00:00Z"
LATE = "2026-10-10T10:00:00Z"


def _visit(root, owner, at, passage, reply):
    """Use a supplied reading and one verbatim finding per source. No model required."""
    directory = root / owner
    corpus = CorpusStore(owner, storage_dir=directory / "corpus")
    entry, _ = corpus.add(passage, origin_key=f"{owner}/{at}", title=at, fetched_at=at)
    card_path = directory / "self.json"
    prior = ExpertProfile.from_dict(json.loads(card_path.read_text(encoding="utf-8"))) if card_path.exists() else None
    card = parse_profile(reply, expert_name=owner, at=at, prior=prior, sources_read=len(corpus.active_entries()))
    card_path.write_text(json.dumps(card.to_dict()), encoding="utf-8")
    findings = [
        StudyFinding(
            lens="mechanism",
            axis="interrogation",
            kind="concepts",
            title=source.title,
            finding_id=source.sha256,
            payload={"mechanism": corpus.read_verified(source.sha256)},
            corpus_shas=[source.sha256],
        )
        for source in corpus.active_entries()
    ]
    index = write_knowledge_view(
        directory,
        study=StudyResult(
            expert_name=owner,
            started_at=at,
            outcomes=[LensOutcome(lens="mechanism", axis="interrogation", status="ok", findings=findings)],
        ),
        brief=ExpertBrief(expert_name=owner, orientation=card.standpoint),
        entries=corpus.active_entries(),
    )
    return card, index.parent, entry.sha256


def _pages(directory):
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def test_reprofiling_one_specialist_keeps_earlier_wiki_and_peer_separate(tmp_path):
    original = "Oak guest parcels may weigh up to 32 kg."
    amendment = "From October 5 the Oak guest limit is 8 kg."
    observation = "A resend at a different kiosk produced two labels."
    first, early, old_sha = _visit(
        tmp_path, "Policy", EARLY, original, {"chosen_name": "Hazel", "standpoint": original}
    )
    peer, other, peer_sha = _visit(
        tmp_path, "Kiosks", EARLY, observation, {"chosen_name": "Silas", "standpoint": observation}
    )
    before = _pages(early)
    peer_before = _pages(tmp_path / "Kiosks")
    current, late, new_sha = _visit(
        tmp_path,
        "Policy",
        LATE,
        amendment,
        {
            "chosen_name": peer.chosen_name,
            "standpoint": amendment,
            "shift_from_prior": first.standpoint,
            "shift_because": "A scoped amendment arrived.",
        },
    )

    assert current.chosen_name == first.chosen_name == "Hazel"
    assert peer.chosen_name == "Silas"
    graph = build_perspective_graph(expert_name="Policy", profile=current, at=LATE)
    assert graph.current is not None and graph.current.text == amendment
    assert [node.text for node in graph.standpoints] == [original, amendment]
    assert current.shifts[0].because == "A scoped amendment arrived."
    assert early != late and _pages(early) == before
    assert _pages(tmp_path / "Kiosks") == peer_before
    original_view = b"".join(before.values())
    updated_view = b"".join(_pages(late).values())
    peer_view = b"".join(_pages(other).values())
    assert old_sha.encode() in original_view and new_sha.encode() not in original_view
    assert old_sha.encode() in updated_view and new_sha.encode() in updated_view
    assert peer_sha.encode() in peer_view and peer_sha.encode() not in updated_view
    assert old_sha.encode() not in peer_view and new_sha.encode() not in peer_view

    policy = CorpusStore("Policy", storage_dir=tmp_path / "Policy" / "corpus")
    assert policy.read_verified(old_sha) == original
    assert policy.read_verified(new_sha) == amendment
    assert policy.read_verified(peer_sha) is None


def test_model_switch_packets_replay_the_recorded_observation_cutoff(tmp_path):
    """Check input delivery and the reported exact pairs, without calling or grading a model."""
    base = Path(__file__).resolve().parents[3] / "docs/validation/artifacts/returning-specialists-2026-12-17"
    study = json.loads((base / "model-switch.json").read_bytes())
    prompts = json.loads((base / "profile-recheck.json").read_bytes())
    plan = study["design"]
    calls = {row["call_id"]: row for row in study["calls"]}
    assert len(calls) == len(study["calls"]) == 17
    assert all(hashlib.sha256(row["prompt"].encode()).hexdigest() == row["prompt_hash"] for row in calls.values())
    for i in (0, 1):
        assert calls[f"switch{i}"]["prompt"] == prompts[i]["prompt"]
    for arm, expected in (("fresh", 5), ("focused", 7), ("returning", 6)):
        matches = 0
        for order in (0, 1):
            answers = json.loads(calls[f"{order}-{arm}"]["answer"])["answers"]
            matches += sum(pair == answer[:2] for pair, answer in zip(plan["target"], answers, strict=True))
        assert matches == expected

    corpus = CorpusStore("Diagnostic", storage_dir=tmp_path)
    lines = plan["evidence"]["policy"] + plan["evidence"]["retry"]
    for line, day in zip(lines, (1, 10, 14, 1, 10, 14, 12), strict=True):
        corpus.add(line, title=line[:2], origin_key=line[:2], fetched_at=f"2026-10-{day:02}T09:00:00Z")
    assigned = build_isolated_lane_input(
        handle_id="followup",
        lane_id="one",
        role="confirming",
        question=plan["cases"][0],
        as_of="2026-10-07T23:59:59Z",
        scope="records",
        entries=corpus.active_entries(),
    )
    # The manifest breaks observation-time ties by hash. The experiment
    # kept the original evidence order when filtering to that assignment.
    allowed = {corpus.read_verified(row["sha256"]) for row in assigned.source_manifest}
    assert allowed == {lines[0], lines[3]}
    delivered = [line for line in lines if line in allowed]
    assert delivered == [lines[0], lines[3]]
    assert calls["afull"]["prompt"].replace("\n".join(lines), "\n".join(delivered)) == calls["acut"]["prompt"]
    assert all((line in calls["acut"]["prompt"]) == (line in delivered) for line in lines)
