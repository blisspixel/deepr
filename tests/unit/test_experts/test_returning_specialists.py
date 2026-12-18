"""Offline replay of specialist continuity across a correction and a peer handoff."""

import json

from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_profile_card import ExpertProfile, parse_profile
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.perspective_graph import build_perspective_graph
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
