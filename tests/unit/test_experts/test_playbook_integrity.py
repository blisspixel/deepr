"""Approval belongs to one expert and the procedure that was actually reviewed."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from deepr.experts.playbooks import PlaybookError, PlaybookStore, PlaybookUnreadableError


def _propose(store, name="Retry"):
    return store.propose(
        title=name,
        applicability="Lost acknowledgement",
        steps=["Inspect receipt", "Check deduplication"],
        counterexamples=["Unrelated response timeout"],
        source_refs=["doc:case"],
    )


@pytest.mark.parametrize(
    "damage", ["steps", "owner", "review", "duplicates", "transition", "history", "identity", "format", "note", "text"]
)
def test_invalid_review_record_is_never_overwritten(tmp_path, damage):
    store = PlaybookStore("Kiosk", directory=tmp_path)
    draft = _propose(store)
    store.approve(draft.playbook_id, review_note="Checked")
    data = json.loads(store.path.read_text(encoding="utf-8"))
    item = data["playbooks"][0]
    if damage == "steps":
        item["steps"][0] = "A different step"
    elif damage == "owner":
        data["expert_name"] = "Another expert"
    elif damage == "review":
        item["revision_history"].pop()
    elif damage == "duplicates":
        data["playbooks"].append(item)
    elif damage == "transition":
        item["revision_history"][-1]["from_status"] = "deprecated"
    elif damage == "history":
        item["revision_history"] = []
    elif damage == "identity":
        item["title"] = "Other"
    elif damage == "format":
        data["schema_version"] = "unknown"
    elif damage == "note":
        item["review_note"] = "different"
    else:
        item["steps"] = "ab"
    store.path.write_text(json.dumps(data), encoding="utf-8")
    before = store.path.read_bytes()
    with pytest.raises(PlaybookUnreadableError):
        store.list_all()
    with pytest.raises(PlaybookUnreadableError):
        store.deprecate(draft.playbook_id, reason="Retire")
    assert before == store.path.read_bytes()


def test_legacy_review_history_still_reads_without_changing_it(tmp_path):
    store = PlaybookStore("Kiosk", directory=tmp_path)
    draft = _propose(store)
    store.approve(draft.playbook_id, review_note="Checked")
    data = json.loads(store.path.read_text(encoding="utf-8"))
    for change in data["playbooks"][0]["revision_history"]:
        change.pop("content_sha256")
    store.path.write_text(json.dumps(data), encoding="utf-8")
    before = store.path.read_bytes()
    assert store.get(draft.playbook_id).status == "reviewed"
    assert store.path.read_bytes() == before
    retired = store.deprecate(draft.playbook_id, reason="New guarantees")
    assert retired.revision_history[-1].content_sha256
    assert store.get(draft.playbook_id) == retired


def test_concurrent_proposals_and_approvals_survive_restart(tmp_path):
    def propose(i):
        return _propose(PlaybookStore("Kiosk", directory=tmp_path), f"Procedure {i}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        proposed = list(pool.map(propose, range(8)))
    store = PlaybookStore("Kiosk", directory=tmp_path)
    assert {p.playbook_id for p in store.list_all()} == {p.playbook_id for p in proposed}

    def approve():
        try:
            return PlaybookStore("Kiosk", directory=tmp_path).approve(proposed[0].playbook_id).status
        except PlaybookError:
            return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(approve) for _ in range(2)]
    assert sorted(f.result() for f in futures) == ["refused", "reviewed"]
    assert len(store.list_all(status="reviewed")) == 1
    assert len(store.get(proposed[0].playbook_id).revision_history) == 2


def test_draft_can_be_retired_without_approval(tmp_path):
    store = PlaybookStore("Kiosk", directory=tmp_path)
    draft = _propose(store)
    store.deprecate(draft.playbook_id, reason="Out of scope")
    assert store.get(draft.playbook_id).status == "deprecated"
    assert not store.list_all(status="reviewed")


def test_a_later_revision_cannot_drop_the_reviewed_procedure(tmp_path):
    """Removing only the approval's digest let the steps change after review."""
    store = PlaybookStore("Kiosk", directory=tmp_path)
    draft = _propose(store)
    store.approve(draft.playbook_id, review_note="Checked")
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["playbooks"][0]["revision_history"][-1].pop("content_sha256")
    store.path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(PlaybookUnreadableError):
        store.list_all()


def test_revisions_must_be_in_the_order_they_were_recorded(tmp_path):
    store = PlaybookStore("Kiosk", directory=tmp_path)
    draft = _propose(store)
    store.approve(draft.playbook_id, review_note="Checked")
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["playbooks"][0]["revision_history"][-1]["at"] = "2000-01-01T00:00:00+00:00"
    store.path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(PlaybookUnreadableError):
        store.list_all()
