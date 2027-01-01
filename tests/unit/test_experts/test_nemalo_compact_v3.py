"""Synthetic compact V3 controls. No actual token, source, or replay authority."""

import base64
import copy
import hashlib
import json
import unittest
from dataclasses import replace

from deepr.experts.nemalo_compact_v3 import (
    CompactSelection,
    CompactV3Error,
    compare_compact_v3_replay,
    parse_compact_v3_specimen,
    plan_compact_v3_replay,
)


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def fixture(mode="selected", unit=0, offset=0, partial=False):
    # Synthetic structurally valid reference; retrieval digest is NOT computed or trusted.
    a, library_id, rep, extractor = (
        "sha256:" + "a" * 64,
        "library:" + "b" * 32,
        "sha256:" + "c" * 64,
        "nemalo.pdf.text/1",
    )
    token = dict(
        schema_version=3,
        asset_id=a,
        library_id=library_id,
        holding_sha256="d" * 64,
        metadata_sha256="e" * 64,
        extractor=extractor,
        representation_id=rep,
        retrieval_sha256="f" * 64,
    )
    ref = "nemaloevidence3:" + base64.urlsafe_b64encode(dump(token)).decode().rstrip("=")
    quote = "A synthetic excerpt: é漢\r\nnot normalized."
    end = offset + len(quote.encode("utf-8"))
    selection = {"representation": "pdf-text/1", "max_bytes": 4096, "units": mode}
    if unit:
        selection["unit"] = unit
    if offset:
        selection["text_offset"] = offset
    loc = dict(
        schema_version=1,
        asset_id=a,
        extractor=extractor,
        representation_id=rep,
        unit=unit,
        start=offset,
        end=end,
        offset_unit="utf8_bytes",
    )
    extraction = dict(
        text="bounded_selected_range" if partial else "complete_selected_range",
        known_gaps=[],
        referenced_outside_range=[],
        unknown=["Column reading order, layout, and text inside images are not established."],
    )
    meta = dict(
        schema="holding-metadata/1",
        library_id=library_id,
        asset_id=a,
        holding_sha256="d" * 64,
        format="pdf",
        recorded_bytes=150779,
        recorded_status="checked",
        byte_status="not_revalidated",
        titles=["Synthetic"],
        languages=[],
        identities_recorded=False,
        identifiers_omitted=0,
        identities=None,
        sources=[
            {"kind": "packet", "source_id": "synthetic", "source_file": "doc.pdf", "declared_licenses": ["CC-BY-4.0"]}
        ],
        recordings=[],
        user_declarations=[],
    )
    cov = dict(
        scope="single_returned_range",
        returned_units=[unit],
        unsupported_units=[],
        gaps=[],
        extraction=copy.deepcopy(extraction),
        has_continuation=True,
        end_of_unit=not partial,
        end_of_source=False,
    )
    e = dict(
        schema="nemalo-evidence/1",
        kind="source_text",
        metadata=meta,
        metadata_sha256="e" * 64,
        extractor=extractor,
        representation="pdf-text/1",
        representation_id=rep,
        selection=selection,
        quotation=quote,
        locator=copy.deepcopy(loc),
        retrieval_sha256="f" * 64,
        reference=ref,
        coverage=cov,
        limitations=["synthetic"],
    )
    d = dict(
        schema_version=1,
        status="partial_range" if partial else "complete_range",
        asset_id=a,
        catalog_id=library_id,
        library="/private/source",
        source_path="/private/source/book.pdf",
        extractor=extractor,
        representation_id=rep,
        text=quote,
        locator=loc,
        end_of_unit=not partial,
        end_of_source=False,
        limitations=["synthetic"],
        representation="pdf-text/1",
        coverage=extraction,
        evidence=e,
        continuation="b3BhcXVl",
    )
    if mode == "selected":
        d["units"] = [
            dict(
                index=unit,
                kind="pdf_page",
                package="",
                member="",
                linear="yes",
                text_bytes=end + (1 if partial else 0),
                extraction="supported_text",
            )
        ]
    return dict(schema_version=1, command="content", action="read", status="ok", data=d)


def mutate(v, path, value):
    x = v
    for k in path[:-1]:
        x = x[k]
    x[path[-1]] = value


class CompactV3Tests(unittest.TestCase):
    def test_accepted_bounded_shapes_untrusted_and_exact_raw(self):
        for mode in ("selected", "none"):
            for unit, offset, partial in ((0, 0, False), (2, 17, True)):
                f = fixture(mode, unit, offset, partial)
                p = parse_compact_v3_specimen(dump(f))
                self.assertEqual(p.byte_status, "not_revalidated")
                self.assertEqual(p.reference_version, 3)
                self.assertEqual(p.selection.original(), f["data"]["evidence"]["selection"])
                self.assertEqual(p.delivered_sha256, hashlib.sha256(p.quotation.encode()).hexdigest())
                self.assertEqual(p.end - p.start, len(p.quotation.encode()))
                self.assertIn("\r\n", p.quotation)
                self.assertNotIn("/private/", repr(p))

    def test_single_field_rejections(self):
        E = ("data", "evidence")
        controls = [
            (("status",), "error"),
            (("command",), "wrong"),
            (("schema_version",), True),
            (("data", "status"), "stale_reference"),
            (("data", "schema_version"), True),
            (
                (
                    *E,
                    "kind",
                ),
                "original_audio_bytes",
            ),
            (
                (
                    *E,
                    "schema",
                ),
                "other",
            ),
            ((*E, "selection", "cursor"), "opaque"),
            ((*E, "selection", "cross_units"), False),
            ((*E, "selection", "end_at"), "break"),
            ((*E, "selection", "part"), "a"),
            ((*E, "selection", "unit"), 0),
            ((*E, "selection", "text_offset"), False),
            ((*E, "selection", "max_bytes"), True),
            ((*E, "selection", "max_bytes"), 65537),
            ((*E, "selection", "units"), "all"),
            ((*E, "selection", "representation"), "pdf-layout/1"),
            (("data", "ranges"), []),
            (("data", "resource"), None),
            ((*E, "metadata", "recorded_status"), "review"),
            ((*E, "metadata", "byte_status"), "verified"),
            ((*E, "metadata", "library_id"), "library:" + "c" * 32),
            ((*E, "metadata", "holding_sha256"), "a" * 64),
            (
                (
                    *E,
                    "metadata_sha256",
                ),
                "a" * 64,
            ),
            (
                (
                    *E,
                    "retrieval_sha256",
                ),
                "a" * 64,
            ),
            (
                (
                    *E,
                    "representation_id",
                ),
                "sha256:" + "a" * 64,
            ),
            (("data", "catalog_id"), "library:" + "c" * 32),
            (("data", "text"), "changed"),
            (
                (
                    *E,
                    "quotation",
                ),
                "changed",
            ),
            ((*E, "locator", "end"), 99),
            ((*E, "coverage", "returned_units"), [False]),
            ((*E, "coverage", "gaps"), [{}]),
            ((*E, "coverage", "has_continuation"), False),
            ((*E, "coverage", "end_of_unit"), False),
            ((*E, "coverage", "end_of_source"), True),
            ((*E, "coverage", "extraction", "text"), "known_extraction_gaps"),
            (("data", "continuation"), ""),
            (("data", "units"), []),
            (("data", "units", 0, "index"), False),
            (("data", "units", 0, "text_bytes"), 1),
        ]
        for path, value in controls:
            f = fixture()
            mutate(f, path, value)
            with self.subTest(path=path), self.assertRaises(CompactV3Error):
                parse_compact_v3_specimen(dump(f))

    def test_pdf_native_unit_and_metadata_narrowness(self):
        U = ("data", "units", 0)
        M = ("data", "evidence", "metadata")
        S = (*M, "sources", 0)
        controls = [
            (
                (
                    *U,
                    "package",
                ),
                "wrong",
            ),
            (
                (
                    *U,
                    "package",
                ),
                None,
            ),
            (
                (
                    *U,
                    "member",
                ),
                {},
            ),
            (
                (
                    *U,
                    "linear",
                ),
                "no",
            ),
            (
                (
                    *U,
                    "linear",
                ),
                False,
            ),
            (
                (
                    *U,
                    "language",
                ),
                "en",
            ),
            (
                (
                    *U,
                    "direction",
                ),
                "ltr",
            ),
            (
                (
                    *U,
                    "parts",
                ),
                1,
            ),
            (
                (
                    *U,
                    "parts",
                ),
                False,
            ),
            (
                (
                    *U,
                    "known_gaps",
                ),
                1,
            ),
            (
                (
                    *U,
                    "known_gaps",
                ),
                0,
            ),
            (
                (
                    *U,
                    "known_gaps",
                ),
                True,
            ),
            (
                (
                    *U,
                    "known_gaps",
                ),
                -1,
            ),
            (
                (
                    *U,
                    "known_gaps",
                ),
                None,
            ),
            (
                (
                    *U,
                    "page_label",
                ),
                {},
            ),
            (
                (
                    *M,
                    "identities",
                ),
                [{}],
            ),
            (
                (
                    *M,
                    "identities",
                ),
                [],
            ),
            (
                (
                    *M,
                    "identities_recorded",
                ),
                True,
            ),
            (
                (
                    *M,
                    "identities_recorded",
                ),
                0,
            ),
            (
                (
                    *M,
                    "identifiers_omitted",
                ),
                1,
            ),
            (
                (
                    *M,
                    "identifiers_omitted",
                ),
                False,
            ),
            (
                (
                    *M,
                    "recordings",
                ),
                [{}],
            ),
            (
                (
                    *M,
                    "user_declarations",
                ),
                [{}],
            ),
            (
                (
                    *M,
                    "titles",
                ),
                [""],
            ),
            (
                (
                    *M,
                    "languages",
                ),
                [None],
            ),
            (
                (
                    *M,
                    "sources",
                ),
                [],
            ),
            (
                (
                    *M,
                    "sources",
                ),
                [1],
            ),
            (
                (
                    *S,
                    "kind",
                ),
                "untrusted",
            ),
            (
                (
                    *S,
                    "source_id",
                ),
                "",
            ),
            (
                (
                    *S,
                    "source_file",
                ),
                None,
            ),
            (
                (
                    *S,
                    "declared_licenses",
                ),
                [],
            ),
            (
                (
                    *S,
                    "declared_licenses",
                ),
                [""],
            ),
            (
                (
                    *S,
                    "declared_rights",
                ),
                [1],
            ),
            (
                (
                    *S,
                    "identities",
                ),
                [{}],
            ),
            (
                (
                    *S,
                    "recording",
                ),
                {},
            ),
            (
                (
                    *S,
                    "narration",
                ),
                {},
            ),
            (
                (
                    *S,
                    "path",
                ),
                "/untrusted/path",
            ),
        ]
        for path, value in controls:
            f = fixture()
            mutate(f, path, value)
            with self.subTest(path=path), self.assertRaises(CompactV3Error):
                parse_compact_v3_specimen(dump(f))
        # Gap may be outside a partial excerpt, but this initial lane deliberately
        # refuses any selected inventory carrying nonzero known_gaps.
        f = fixture("selected", 1, 17, True)
        f["data"]["units"][0]["known_gaps"] = 1
        with self.assertRaises(CompactV3Error):
            parse_compact_v3_specimen(dump(f))
        # An explicitly declared printed label is not a page identity claim.
        f = fixture()
        for x in (f["data"]["locator"], f["data"]["evidence"]["locator"], f["data"]["units"][0]):
            x["page_label"] = "iii"
        self.assertEqual(parse_compact_v3_specimen(dump(f)).byte_status, "not_revalidated")
        f["data"]["coverage"]["unknown"] = []
        f["data"]["evidence"]["coverage"]["extraction"]["unknown"] = []
        with self.assertRaises(CompactV3Error):
            parse_compact_v3_specimen(dump(f))

    def test_json_token_canonical_and_legacy_refusal(self):
        f = fixture()
        raw = dump(f)
        for bad in (
            b"",
            b"\xff",
            raw.replace(b'"command":"content"', b'"command":"content","command":"content"'),
            raw.replace(b'"schema_version":1', b'"schema_version":NaN', 1),
            b" " * ((1 << 20) + 4097),
        ):
            with self.assertRaises(CompactV3Error):
                parse_compact_v3_specimen(bad)
        ref = f["data"]["evidence"]["reference"]
        body = base64.urlsafe_b64decode(ref.split(":", 1)[1] + "=" * (-len(ref.split(":", 1)[1]) % 4))
        j = json.loads(body)
        changed = [
            ref.replace("evidence3", "evidence2"),
            ref + "=",
            ref + " ",
            "nemaloevidence3:" + base64.urlsafe_b64encode(b" " + body).decode().rstrip("="),
            "nemaloevidence3:" + base64.urlsafe_b64encode(dump(dict(reversed(list(j.items()))))).decode().rstrip("="),
            "nemaloevidence3:" + base64.urlsafe_b64encode(body[:-1] + b',"schema_version":3}').decode().rstrip("="),
            "nemaloevidence3:" + base64.urlsafe_b64encode(dump(dict(j, schema_version=2))).decode().rstrip("="),
            "nemaloevidence3:" + base64.urlsafe_b64encode(dump(dict(j, extractor="bad"))).decode().rstrip("="),
        ]
        for bad in changed:
            f = fixture()
            f["data"]["evidence"]["reference"] = bad
            with self.assertRaises(CompactV3Error):
                parse_compact_v3_specimen(dump(f))

    def test_replay_plan_and_only_untrusted_match(self):
        f = fixture("none", 2, 17, True)
        p = parse_compact_v3_specimen(dump(f))
        kw = dict(
            executable="/approved/bin/nemalo",
            managed_library="/approved/library",
            expected_asset_id=p.asset_id,
            expected_library_id=p.library_id,
            expected_holding_sha256=p.holding_sha256,
            expected_reference=p.reference,
            expected_selection=p.selection,
        )
        argv = plan_compact_v3_replay(p, **kw)
        self.assertEqual(argv[argv.index("--units") + 1], "none")
        self.assertEqual(argv[argv.index("--unit") + 1], "2")
        self.assertEqual(argv[argv.index("--text-offset") + 1], "17")
        self.assertIn(p.reference, argv)
        self.assertNotIn("--cursor", argv)
        self.assertNotIn("--cross-units", argv)
        self.assertNotIn("/private/source", argv)
        for key, value in (
            ("expected_reference", "v2"),
            ("expected_asset_id", "wrong"),
            ("expected_selection", CompactSelection("pdf-text/1", 8192, "none", 2, 17)),
            ("managed_library", "../untrusted"),
            ("executable", "/a/../b"),
        ):
            with self.assertRaises(CompactV3Error):
                plan_compact_v3_replay(p, **dict(kw, **{key: value}))
        with self.assertRaises(CompactV3Error):
            plan_compact_v3_replay(replace(p, asset_id="--decode"), **kw)
        f["data"]["library"] = "/other/local"
        f["data"]["source_path"] = "/other/local/book.pdf"
        self.assertEqual(compare_compact_v3_replay(p, dump(f)), p)
        # Same quote and token, changed max: shape alone cannot authenticate token
        # digest. Native replay must be run under explicit authority, not simulated.
        f["data"]["evidence"]["selection"]["max_bytes"] = 8192
        self.assertEqual(parse_compact_v3_specimen(dump(f)).byte_status, "not_revalidated")
        with self.assertRaises(CompactV3Error):
            compare_compact_v3_replay(p, dump(f))

    def test_coordinated_wrong_locator_and_multibyte_length(self):
        f = fixture()
        f["data"]["locator"]["end"] += 1
        f["data"]["evidence"]["locator"]["end"] += 1
        with self.assertRaises(CompactV3Error):
            parse_compact_v3_specimen(dump(f))
        f = fixture("none")
        f["data"]["units"] = [{}]
        with self.assertRaises(CompactV3Error):
            parse_compact_v3_specimen(dump(f))


if __name__ == "__main__":
    unittest.main()
