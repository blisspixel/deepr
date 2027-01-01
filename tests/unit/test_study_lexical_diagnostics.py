"""Study proposals diagnose lexical evidence without certifying meaning."""

from types import SimpleNamespace

from deepr.experts.study import _absorb, build_findings
from deepr.experts.study_contracts import StudyFinding


def _lens():
    return SimpleNamespace(key="mechanism", axis="interrogation", output_field="concepts")


def _build(items, text, sha="a" * 64):
    return build_findings(_lens(), {"concepts": items}, [(SimpleNamespace(sha256=sha), text)])


def test_anchor_classes_and_semantic_unknown():
    exact = "pondus corporis duplo vel triplo minoris"
    greek = "κατὰ παντὸς κατηγορεῖσθαι"
    prefix = "a" * 400
    anchors = [
        exact,
        greek,
        "A source\nwith capitals",
        prefix + "incorrect tail",
        "missing quotation",
        "short",
        "κατὰ παντὸς κατηγορεῖσθαι extra",
    ]
    import unicodedata

    text = exact + "\n" + unicodedata.normalize("NFD", greek) + "\n" + "a SOURCE with capitals" + "\n" + prefix
    item = {
        "anchors": anchors,
        "id": "opaque",
        "mechanism": "The smaller body weighs more.",
        "semantic_status": "verified",
    }
    finding = _build([item], text)[0]
    assert finding.anchors == anchors
    assert finding.payload["semantic_status"] == "verified"  # literal untrusted payload, not authoritative
    assert finding.semantic_status == finding.to_dict()["semantic_status"] == "unknown"
    assert finding.title == item["mechanism"]
    assert finding.grounded_anchor_count == 3  # exact, normalized, prefix; NFC remains diagnostic
    assert finding.ungrounded_anchor_count == 4
    assert finding.is_grounded
    actual = [row["matches"][0]["kind"] if row["matches"] else row["status"] for row in finding.anchor_diagnostics]
    assert actual == ["literal", "nfc_equivalent", "normalized", "legacy_prefix_only", "absent", "too_short", "absent"]
    assert StudyFinding.from_dict(finding.to_dict()).to_dict() == finding.to_dict()
    assert (
        StudyFinding.from_dict({"semantic_status": "verified", "grounded_anchor_count": 1}).semantic_status == "unknown"
    )


def test_semantic_disagreement_does_not_change_lexical_status():
    anchor = "pondus corporis duplo vel triplo minoris"
    claims = ["Half or third mass", "Double or triple mass", "Not half or third mass"]
    findings = _build([{"anchors": [anchor], "mechanism": claim} for claim in claims], anchor)
    assert len({f.finding_id for f in findings}) == 3
    assert all(f.is_grounded and f.semantic_status == "unknown" for f in findings)
    anchor = "κατὰ παντὸς κατηγορεῖσθαι"
    findings = _build(
        [{"anchors": [anchor], "mechanism": claim} for claim in ["All cats are animals", "All animals are cats"]],
        anchor,
    )
    assert all(f.is_grounded and f.semantic_status == "unknown" for f in findings)


def test_absorb_does_not_transfer_collision_evidence():
    quote = "shared source quote"
    left = _build([{"concept": "Common title", "mechanism": "A", "anchors": [quote]}], quote)[0]
    right = _build([{"concept": "Common title", "mechanism": "Not A", "anchors": [quote]}], quote, "b" * 64)[0]
    assert left.finding_id == right.finding_id
    findings = [left]
    _absorb(findings, [right])
    assert len(findings) == 2
    assert left.corpus_shas == ["a" * 64]
    assert right.corpus_shas == ["b" * 64]
    assert left.anchor_diagnostics[0]["matches"][0]["source_sha256"] == "a" * 64
    same = _build([{"concept": "Common title", "mechanism": "A", "anchors": [quote]}], quote, "c" * 64)[0]
    _absorb(findings, [same])
    assert len(left.anchor_diagnostics) == 2
    assert left.corpus_shas == ["a" * 64, "c" * 64]


def test_canonical_casefold_and_short_boundaries():
    import unicodedata

    quote = "κατὰ παντὸς κατηγορεῖσθαι"
    text = unicodedata.normalize("NFD", quote + " SOURCE")
    findings = _build([{"anchors": [quote + " source", quote.replace("ὰ", "ά", 1), "αἱ δὲ ἐν"]}], text)
    rows = findings[0].anchor_diagnostics
    assert rows[0]["matches"][0]["kind"] == "nfc_normalized"
    # Canonical equivalence does not license a distinct accent.
    distinct = _build([{"anchors": [quote.replace("ὰ", "ά", 1)]}], quote)[0]
    assert distinct.anchor_diagnostics[0]["status"] == "absent"
    assert rows[2]["status"] == "too_short"
