"""Offline acceptance tests for #468 scholarly acquisition, PDF guards, and search budget."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from deepr.experts.acquisition_plan import ARMS, AcquisitionPlan, AcquisitionQuery, plan_queries
from deepr.experts.corpus_acquire import acquire_sources
from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.corpus_search import run_search_plan
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.scholarly_identifiers import extract_scholarly_identifiers, summarize_work_editions
from deepr.experts.scholarly_resolver import resolve_alternate_scholarly_source

_READABLE_PROSE = (
    "Controlled empirical measurement of neural timing models shows significant variance across benchmarks. "
    "Global neuronal workspace predictions diverge from integrated information predictions in posterior cortex. "
) * 3

_PDF_OBJECT_DUMP = """%PDF-1.5
1 0 obj
<< /Type /Annot /Subtype /Link /Rect [10 20 100 40] /Border [0 0 0] /Dest [2 0 R /XYZ 0 700 0] >>
endobj
3 0 obj
<< /Type /Annot /Subtype /Link /Rect [15 50 120 70] /URI (https://example.org/ref) >>
endobj
xref
0 4
0000000000 65535 f
trailer
<< /Size 4 >>
startxref
210
"""


class TestPdfAndContentQualityGuard:
    def test_raw_pdf_object_dump_is_rejected_while_readable_page_passes(self):
        bad = assess_acquired_content(_PDF_OBJECT_DUMP, content_type="application/pdf", url="https://ex.org/paper.pdf")
        assert not bad.usable
        assert bad.status == "unusable_content"
        assert bad.reason == "pdf_object_syntax"
        assert bad.read_depth == "none"
        assert "unextracted_pdf_objects" in bad.coverage_gaps

        good = assess_acquired_content(_READABLE_PROSE, content_type="text/html", url="https://ex.org/article")
        assert good.usable
        assert good.status == "usable"
        assert good.read_depth == "full_text"

    @pytest.mark.asyncio
    async def test_acquire_sources_never_retains_pdf_object_links_as_corpus_prose(self, tmp_path):
        store = CorpusStore("PDF Guard Expert", storage_dir=tmp_path / "corpus")
        pages = {
            "https://ex.org/paper.pdf": SimpleNamespace(
                text=_PDF_OBJECT_DUMP, title="Paper PDF", status_code=200, content_type="application/pdf"
            ),
            "https://ex.org/readable": SimpleNamespace(
                text=_READABLE_PROSE, title="Readable Article", status_code=200, content_type="text/html"
            ),
        }

        async def fetch(url):
            return pages[url]

        result = await acquire_sources(expert_name="PDF Guard Expert", urls=list(pages), corpus=store, fetch_page=fetch)
        assert len(store.active_entries()) == 1
        assert result.to_dict()["totals"]["unusable_content"] == 1
        pdf_row = next(row for row in result.sources if row.url.endswith(".pdf"))
        assert pdf_row.status == "unusable_content"
        assert pdf_row.extraction_representation == "raw_pdf_bytes"
        assert "unreadable/non-prose" in " ".join(result.limitations).lower()


class TestRoundRobinBudgetAndWorkRoots:
    @pytest.mark.asyncio
    async def test_six_arm_plan_with_12_url_cap_reaches_all_six_arms(self):
        plan = AcquisitionPlan(
            topic="consciousness theories",
            queries=[AcquisitionQuery(text=f"{arm} q{idx}", arm=arm, rationale=arm) for idx in (1, 2) for arm in ARMS],
        )

        class _StubClient:
            def __init__(self):
                self.calls = []

            async def post(self, url, data=None, headers=None):
                q = data["q"]
                self.calls.append(q)
                arm = q.split()[0]
                links = "".join(f'<a href="https://{arm}-{i}.example.org/p{i}">link</a>' for i in range(4))
                return SimpleNamespace(status_code=200, text=links)

            async def aclose(self):
                return None

        client = _StubClient()
        result = await run_search_plan(plan, per_query=4, max_urls=12, client=client, min_interval_s=0)
        payload = result.to_dict()
        assert len(result.hits) == 12
        assert set(payload["attempted_arms"]) == set(ARMS)
        for arm in ARMS:
            assert payload["per_arm_summary"][arm]["urls_selected"] == 2
            assert payload["per_arm_summary"][arm]["complete"] is False  # 2 planned, 1 attempted
        assert payload["partial"] is True

    @pytest.mark.asyncio
    async def test_reallocation_from_empty_arm_never_exceeds_max_urls_or_max_queries(self):
        plan = plan_queries("neural timing", alternates=("cortical oscillation timing",))
        assert len(plan.queries) > 8

        class _StubClient:
            async def post(self, url, data=None, headers=None):
                q = data["q"]
                if "cortical" in q or "systematic review" in q:
                    return SimpleNamespace(status_code=200, text="")
                slug = abs(hash(q)) % 10000
                return SimpleNamespace(
                    status_code=200,
                    text=f'<a href="https://host-{slug}.org/a">a</a><a href="https://host-{slug}.org/b">b</a>',
                )

            async def aclose(self):
                return None

        result = await run_search_plan(
            plan, per_query=2, max_urls=12, max_queries=8, client=_StubClient(), min_interval_s=0
        )
        assert len(result.hits) <= 12
        assert sum(s["queries_attempted"] for s in result.per_arm_summary().values()) <= 8
        assert result.unsupported_arms if hasattr(result, "unsupported_arms") else result.arms_that_found_nothing()

    def test_same_work_editions_collapse_explicitly_without_title_guessing(self):
        records = [
            {"url": "https://arxiv.org/abs/2308.08708", "title": "Paper A"},
            {"url": "https://arxiv.org/abs/2212.14787v1", "title": "IIT 4.0 preprint"},
            {
                "url": "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011465",
                "title": "IIT 4.0",
            },
            {"url": "https://arxiv.org/abs/2604.11482v1", "title": "IIT critique"},
            {"url": "https://arxiv.org/abs/2510.25998", "title": "IIT follow-up"},
            {"url": "https://en.wikipedia.org/wiki/Integrated_information_theory", "title": "Wikipedia IIT"},
        ]
        summary = summarize_work_editions(
            records,
            declared_links={"arxiv:2212.14787": "doi:10.1371/journal.pcbi.1011465"},
        )
        assert summary["total_items"] == 6
        assert summary["distinct_work_roots"] == 5
        assert summary["dedup_collapsed_count"] == 1
        assert len(summary["same_work_edition_groups"]["work:doi:10.1371/journal.pcbi.1011465"]) == 2
        ids = extract_scholarly_identifiers("See arXiv:2212.14787v2 and https://doi.org/10.1371/journal.pcbi.1011465.")
        assert {(i.kind, i.value) for i in ids} == {
            ("arxiv", "2212.14787v2"),
            ("doi", "10.1371/journal.pcbi.1011465"),
        }


class TestAlternateScholarlyResolver:
    def test_no_identifier_refuses_without_title_guessing(self):
        fetch = Mock()
        rec = resolve_alternate_scholarly_source("Consciousness landmark paper without ID", fetch=fetch)
        assert rec.acquisition_status == "not_found"
        assert rec.read_depth == "none"
        fetch.assert_not_called()

    def test_doi_redirect_failure_resolves_pmid_abstract_lead(self):
        epmc_body = json.dumps(
            {
                "hitCount": 1,
                "resultList": {
                    "result": [
                        {
                            "source": "MED",
                            "pmid": "41219038",
                            "doi": "10.1234/target",
                            "title": "Empirical test",
                            "firstPublicationDate": "2025-05-01",
                            "abstractText": "Measured baseline outcomes differ under condition B.",
                            "isOpenAccess": "N",
                        }
                    ]
                },
            }
        ).encode("utf-8")
        fetch = Mock(return_value=(200, epmc_body))
        rec = resolve_alternate_scholarly_source(
            "10.1234/target",
            original_url="https://publisher.example/redirect-failed",
            prior_failure="HTTP 403 publisher challenge",
            fetch=fetch,
        )
        assert rec.acquisition_status == "resolved_abstract"
        assert rec.read_depth == "abstract"
        assert rec.alternate_id == "pmid:41219038"
        assert rec.prior_failed_attempts[0]["status"] == "failed"
        assert "Measured baseline" in rec.text

    def test_oa_pmc_manuscript_and_unclear_license_refusal(self):
        epmc_oa = json.dumps(
            {
                "resultList": {
                    "result": [
                        {
                            "pmid": "32830051",
                            "pmcid": "PMC12137136",
                            "doi": "10.1234/oa",
                            "title": "Open study",
                            "isOpenAccess": "Y",
                            "license": "CC BY",
                            "abstractText": "Short abstract.",
                        }
                    ]
                }
            }
        ).encode("utf-8")
        pmc_xml = f"<article><body><p>{_READABLE_PROSE}</p></body></article>".encode()

        def fetch_oa(url):
            if "fullTextXML" in url:
                return 200, pmc_xml
            return 200, epmc_oa

        ok = resolve_alternate_scholarly_source("10.1234/oa", fetch=fetch_oa)
        assert ok.acquisition_status == "resolved_full_text"
        assert ok.read_depth == "full_text"
        assert ok.version_label == "pmc:PMC12137136"
        assert ok.rights_scope == "cc by"

        epmc_no_lic = json.dumps(
            {
                "resultList": {
                    "result": [
                        {
                            "pmid": "32830051",
                            "pmcid": "PMC12137136",
                            "doi": "10.1234/oa",
                            "title": "Unclear rights",
                            "isOpenAccess": "Y",
                            "license": "",
                        }
                    ]
                }
            }
        ).encode("utf-8")
        refused = resolve_alternate_scholarly_source("10.1234/oa", fetch=Mock(return_value=(200, epmc_no_lic)))
        assert refused.acquisition_status == "refused_license_unclear"
        assert refused.read_depth == "metadata"
        assert refused.text == ""

    def test_crossref_metadata_mismatch_retraction_and_transport_bounds(self):
        cr_mismatch = json.dumps({"message": {"DOI": "10.1234/other", "title": ["Different"]}}).encode("utf-8")
        rec = resolve_alternate_scholarly_source(
            "10.1234/want", fetch=Mock(side_effect=[(200, b'{"resultList":{"result":[]}}'), (200, cr_mismatch)])
        )
        assert rec.acquisition_status == "refused_ambiguous_mismatch"

        cr_retracted = json.dumps(
            {
                "message": {
                    "DOI": "10.1234/ret",
                    "title": ["Retracted: Study X"],
                    "update-to": [{"type": "retraction", "doi": "10.1234/ret"}],
                }
            }
        ).encode("utf-8")
        rec_ret = resolve_alternate_scholarly_source(
            "10.1234/ret", fetch=Mock(side_effect=[(200, b'{"resultList":{"result":[]}}'), (200, cr_retracted)])
        )
        assert rec_ret.acquisition_status == "retracted_or_corrected"
        assert "retract" in rec_ret.retraction_or_correction_notice.lower()

        for status, expected in ((429, "refused_rate_limited"), (302, "refused_redirect")):
            out = resolve_alternate_scholarly_source("PMID:12345", fetch=Mock(return_value=(status, b"")))
            assert out.acquisition_status == expected

        oversize = resolve_alternate_scholarly_source("PMID:12345", fetch=Mock(return_value=(200, b"x" * 900_000)))
        assert oversize.acquisition_status == "refused_too_large"

    def test_arxiv_versioned_metadata_and_abstract(self):
        atom = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">'
            b"<entry>"
            b"<id>http://arxiv.org/abs/2212.14787v2</id>"
            b"<published>2023-10-12T00:00:00Z</published>"
            b"<title>Integrated Information Theory 4.0</title>"
            b"<summary>Preprint abstract comparing formulations.</summary>"
            b"<arxiv:doi>10.1371/journal.pcbi.1011465</arxiv:doi>"
            b"</entry>"
            b"</feed>"
        )
        rec = resolve_alternate_scholarly_source("arXiv:2212.14787v2", fetch=Mock(return_value=(200, atom)))
        assert rec.acquisition_status == "resolved_abstract"
        assert rec.version_label == "v2"
        assert rec.original_doi == "10.1371/journal.pcbi.1011465"
        assert rec.source_relationship == "preprint"

        # XML containing <!ENTITY / <!DOCTYPE is ignored cleanly without parsing entities
        xxe_atom = (
            b'<?xml version="1.0"?><!DOCTYPE feed [<!ENTITY xxe "secret">]>'
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><summary>&xxe;</summary></entry></feed>'
        )
        rec_xxe = resolve_alternate_scholarly_source("arXiv:2212.14787v2", fetch=Mock(return_value=(200, xxe_atom)))
        assert rec_xxe.text == ""

    def test_resolver_security_and_edition_identifier_regressions(self):
        from deepr.experts.scholarly_identifiers import extract_scholarly_identifiers, summarize_work_editions

        # 1. Path traversal / backslash / query / fragment DOIs are refused
        assert extract_scholarly_identifiers("10.1234/../../members") == []
        assert extract_scholarly_identifiers("10.1234/abc\\def") == []

        # 2. Bare pmid and arxiv_id metadata rows resolve in summarize_work_editions
        edition_summary = summarize_work_editions([{"pmid": "38123456"}, {"arxiv_id": "2212.14787"}])
        assert edition_summary["unknown_work_root_count"] == 0
        assert edition_summary["distinct_work_roots"] == 2

        # 3. Europe PMC row mismatch & invalid PMCID refused; Crossref [[None]] / malformed JSON handled; arXiv route set
        wrong_epmc = json.dumps(
            {
                "resultList": {
                    "result": [{"doi": "10.9999/wrong-paper", "pmcid": "PMC../../evil", "abstractText": "Wrong"}]
                }
            }
        ).encode("utf-8")
        mismatch = resolve_alternate_scholarly_source("10.1234/wanted", fetch=Mock(return_value=(200, wrong_epmc)))
        assert mismatch.acquisition_status == "refused_ambiguous_mismatch"

        cr_none_date = json.dumps(
            {
                "message": {
                    "DOI": "10.1234/valid",
                    "title": ["Valid Article"],
                    "license": ["plain-string-not-dict"],
                    "issued": {"date-parts": [[None]]},
                }
            }
        ).encode("utf-8")
        cr_ok = resolve_alternate_scholarly_source(
            "10.1234/valid",
            fetch=Mock(side_effect=[(200, b'{"resultList":{"result":[]}}'), (200, cr_none_date)]),
        )
        assert cr_ok.publication_date == ""
        assert cr_ok.acquisition_status == "metadata_only"

        arxiv_err = resolve_alternate_scholarly_source("arXiv:2212.14787", fetch=Mock(return_value=(503, b"")))
        assert arxiv_err.route == "arxiv_metadata"
