"""Exact scholarly discovery is a receipt, never retained source material."""

import json
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from deepr.experts.scholarly_lookup import AcquisitionLimit, _fetch_core, lookup_identifiers

_ABSTRACT = "ABSTRACT MUST NOT BE IN THE RECEIPT"


def _record(pmid="12345", doi="10.1234/example", **changes):
    row = {
        "source": "MED",
        "id": pmid,
        "pmid": pmid,
        "doi": doi,
        "pmcid": "PMC12345",
        "abstractText": _ABSTRACT,
        "isOpenAccess": "Y",
        "firstPublicationDate": "2024-10-01",
    }
    row.update(changes)
    return row


def _body(*rows, count=None):
    return json.dumps({"hitCount": len(rows) if count is None else count, "resultList": {"result": rows}}).encode()


class TestScholarlyLookup(unittest.TestCase):
    def test_one_exact_match_receipt_never_contains_abstract_or_claims_licence(self):
        fetch = Mock(return_value=(200, _body(_record())))
        receipt = lookup_identifiers(("12345",), ("10.1234/EXAMPLE",), fetch=fetch)
        self.assertEqual(receipt.exit_code, 0)
        self.assertEqual(receipt.request_count, 1)
        self.assertEqual(receipt.records[0].read_depth, "metadata")
        self.assertTrue(receipt.records[0].open_access_reported)
        self.assertEqual(receipt.records[0].reported_license, "unverified")
        self.assertEqual(receipt.records[0].abstract_character_count, len(_ABSTRACT))
        data = receipt.to_dict()
        self.assertNotIn(_ABSTRACT, json.dumps(data))
        self.assertFalse(data["full_text_fetched"])
        self.assertFalse(data["corpus_mutated"])
        self.assertFalse(data["abstract_text_retained"])
        self.assertEqual(len(receipt.response_sha256), 64)
        fetch.assert_called_once()
        url = urlsplit(fetch.call_args.args[0])
        self.assertEqual(url.netloc, "www.ebi.ac.uk")
        self.assertEqual(url.path, "/europepmc/webservices/rest/search")
        query = parse_qs(url.query)
        self.assertEqual(query["query"], ['(EXT_ID:12345 AND SRC:MED) OR DOI:"10.1234/example"'])
        self.assertEqual(query["resultType"], ["core"])

    def test_non_med_pmid_and_wrong_doi_are_not_matches(self):
        fetch = Mock(return_value=(200, _body(_record(source="PPR", doi="10.1234/wrong"))))
        receipt = lookup_identifiers(("12345",), ("10.1234/example",), fetch=fetch)
        self.assertEqual(receipt.exit_code, 2)
        self.assertEqual([r.status for r in receipt.records], ["not_found", "not_found"])

    def test_multiple_same_doi_editions_are_not_silently_selected(self):
        fetch = Mock(return_value=(200, _body(_record(), _record("98765", source="PPR"))))
        receipt = lookup_identifiers(("12345",), ("10.1234/example",), fetch=fetch)
        self.assertEqual(receipt.exit_code, 1)
        self.assertEqual([r.status for r in receipt.records], ["matched", "ambiguous"])

    def test_reported_licence_is_not_independently_verified(self):
        receipt = lookup_identifiers(("12345",), (), fetch=lambda _: (200, _body(_record(license="CC BY"))))
        self.assertEqual(receipt.records[0].reported_license, "cc by")
        self.assertFalse(receipt.to_dict()["full_text_fetched"])
        self.assertTrue(receipt.records[0].detail.endswith("licence not independently verified."))

    def test_invalid_or_excess_ids_refuse_before_request(self):
        fetch = Mock()
        for pmids, dois in (
            ((), ()),
            (("0",), ()),
            (("1", "2", "3", "4", "5"), ()),
            ((), ('10.1234/x" OR *',)),
            ((), ("https://doi.org/10.1234/example",)),
        ):
            with self.subTest(pmids=pmids, dois=dois), self.assertRaises(ValueError):
                lookup_identifiers(pmids, dois, fetch=fetch)
        fetch.assert_not_called()

    def test_non_200_malformed_truncated_and_oversize_responses_fail_closed(self):
        for status, body in (
            (203, _body(_record())),
            (302, b"redirect"),
            (429, b"slow down"),
            (500, b"error"),
            (200, b"nav shell"),
            (200, _body(_record(), count=2)),
            (200, b"x" * 800_000),
        ):
            with self.subTest(status=status, body=body[:40]):
                fetch = Mock(return_value=(status, body))
                receipt = lookup_identifiers(("12345",), (), fetch=fetch)
                self.assertEqual(receipt.status, "failed")
                self.assertEqual(receipt.records[0].status, "unverified")
                fetch.assert_called_once()

    def test_transport_failure_does_not_reflect_exception_detail_or_retry(self):
        fetch = Mock(side_effect=RuntimeError(_ABSTRACT))
        receipt = lookup_identifiers(("12345",), (), fetch=fetch)
        self.assertNotIn(_ABSTRACT, json.dumps(receipt.to_dict()))
        self.assertEqual(receipt.exit_code, 2)
        fetch.assert_called_once()

    def test_pinned_transport_is_called_once_no_redirect_or_address_fallback(self):
        # Mock only the transport module. No real requests, DNS or API keys.
        transport = ModuleType("deepr.utils.pinned_http")
        response = SimpleNamespace(status_code=200, iter_content=Mock(return_value=[b"abc"]))
        transport.pinned_get = Mock(return_value=response)
        transport.close_pinned_response = Mock()
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=fixture"
        with patch.dict(sys.modules, {transport.__name__: transport}):
            self.assertEqual(_fetch_core(url), (200, b"abc"))
            with self.assertRaises(ValueError):
                _fetch_core("https://example.invalid/search?query=fixture")
            response.iter_content.return_value = [b"x" * 800_000]
            with self.assertRaises(AcquisitionLimit):
                _fetch_core(url)
        self.assertEqual(transport.pinned_get.call_count, 2)
        self.assertEqual(transport.close_pinned_response.call_count, 2)
        self.assertFalse(transport.pinned_get.call_args.kwargs["address_failover"])
        self.assertFalse(transport.pinned_get.call_args.kwargs["allow_redirects"])
        self.assertTrue(transport.pinned_get.call_args.kwargs["redact_request_target"])


if __name__ == "__main__":
    unittest.main()
