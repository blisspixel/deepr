"""Bounded deterministic exact-ID scholarly alternate-route resolver (#468).

When an ordinary publisher URL fails or returns a navigation shell, exact
explicit identifiers (DOI, PMID, PMCID, arXiv ID) may resolve through public
metadata and authorized OA routes:

- Crossref canonical DOI metadata (``api.crossref.org``)
- Europe PMC DOI->PMID->PMCID & PMID author-abstract leads
- Authorized OA PMC full-text XML only when OA status, permissive license, and
  exact article/edition match are present
- Versioned arXiv metadata (``export.arxiv.org``)

All transport uses ``pinned_http`` (no redirects, no address failover, no
ambient proxies, no credentials, strict byte/time caps). Never guesses DOIs
from titles, never bypasses paywalls, never promotes an abstract or metadata
record to full-text support, and never falls back to paid search.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.scholarly_identifiers import ScholarlyIdentifier, extract_scholarly_identifiers

SCHOLARLY_RESOLVER_SCHEMA_VERSION = "deepr-scholarly-resolution-v1"

_MAX_BYTES = 768 * 1024
_MAX_SECONDS = 30.0
_PERMISSIVE_OA_LICENSES = frozenset({"cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "cc by 4.0", "cc0 1.0"})
_ALLOWED_ENDPOINTS = (
    "https://api.crossref.org/works/",
    "https://www.ebi.ac.uk/europepmc/webservices/rest/",
    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/",
    "https://export.arxiv.org/api/query",
)
_RETRACTION_WORDS = ("retract", "withdrawn", "expression of concern")

FetchFn = Callable[[str], tuple[int, bytes]]


class ResolverLimitError(ValueError):
    """Raised when an upstream response exceeds byte, time, or redirect bounds."""


@dataclass(frozen=True)
class ResolvedScholarlyRecord:
    """Provenance-complete resolution receipt for one scholarly identifier."""

    requested_id: str
    original_doi: str = ""
    alternate_id: str = ""
    original_url: str = ""
    resolved_url: str = ""
    route: str = ""
    title: str = ""
    authors: tuple[str, ...] = ()
    publication_date: str = ""
    version_label: str = ""
    source_relationship: str = "uncertain"
    acquisition_status: str = "not_found"
    read_depth: str = "none"
    rights_scope: str = "unverified"
    content_sha256: str = ""
    observed_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    retraction_or_correction_notice: str = ""
    prior_failed_attempts: tuple[dict[str, Any], ...] = ()
    text: str = ""
    detail: str = ""

    def to_dict(self, *, include_text: bool = False) -> dict[str, Any]:
        payload = asdict(self)
        payload["schema_version"] = SCHOLARLY_RESOLVER_SCHEMA_VERSION
        payload["cost_usd"] = 0.0
        payload["authors"] = list(self.authors)
        payload["prior_failed_attempts"] = list(self.prior_failed_attempts)
        if not include_text:
            payload.pop("text", None)
        return payload


_PMCID_RE = re.compile(r"^PMC[1-9]\d{0,11}$")


def _validate_endpoint(url: str) -> None:
    if not any(url.startswith(prefix) for prefix in _ALLOWED_ENDPOINTS):
        raise ResolverLimitError("URL is outside the fixed public scholarly endpoints.")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or "\\" in url or parsed.fragment:
        raise ResolverLimitError("URL is outside the fixed public scholarly endpoints.")
    path = parsed.path
    if ".." in path.split("/"):
        raise ResolverLimitError("URL path traversal outside fixed scholarly endpoints.")
    if parsed.netloc == "api.crossref.org":
        if not path.startswith("/works/") or path == "/works/":
            raise ResolverLimitError("Invalid Crossref works path.")
    elif parsed.netloc == "www.ebi.ac.uk":
        if path != "/europepmc/webservices/rest/search" and not re.fullmatch(
            r"/europepmc/webservices/rest/PMC[1-9]\d{0,11}/fullTextXML", path
        ):
            raise ResolverLimitError("Invalid Europe PMC endpoint path.")
    elif parsed.netloc == "export.arxiv.org":
        if path != "/api/query":
            raise ResolverLimitError("Invalid arXiv query path.")
    else:
        raise ResolverLimitError("URL host is outside the fixed public scholarly endpoints.")


def _default_fetch(url: str) -> tuple[int, bytes]:
    _validate_endpoint(url)
    from deepr.utils.pinned_http import close_pinned_response, pinned_get

    started = time.monotonic()
    response = pinned_get(
        url,
        address_failover=False,
        redact_request_target=True,
        headers={"Accept": "application/json, application/xml", "User-Agent": "Deepr scholarly resolver/1"},
        timeout=(5, 10),
        allow_redirects=False,
        stream=True,
    )
    try:
        if response.status_code != 200:
            return response.status_code, b""
        body = bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            if len(body) + len(chunk) > _MAX_BYTES or time.monotonic() - started > _MAX_SECONDS:
                raise ResolverLimitError("Response exceeded bounded size or elapsed-time limit.")
            body.extend(chunk)
        return response.status_code, bytes(body)
    finally:
        close_pinned_response(response)


def _normalize_license(raw: str) -> str:
    lowered = raw.strip().lower()
    if "creativecommons.org/licenses/by-sa/" in lowered or lowered in {"cc by-sa", "cc-by-sa"}:
        return "cc by-sa"
    if "creativecommons.org/licenses/by/" in lowered or lowered in {"cc by", "cc-by", "cc by 4.0"}:
        return "cc by"
    if "creativecommons.org/publicdomain/zero/" in lowered or lowered.startswith("cc0"):
        return "cc0"
    return lowered if lowered.startswith("cc ") else "unverified"


def _check_retraction(text: str) -> str:
    lowered = text.lower()
    for word in _RETRACTION_WORDS:
        if word in lowered:
            return f"Source record carries {word!r} notice; treat claims with explicit caution."
    return ""


def _bounded_call(url: str, *, fetch: FetchFn, attempts: list[dict[str, Any]], route: str) -> tuple[bytes, str]:
    try:
        _validate_endpoint(url)
        status, body = fetch(url)
    except ResolverLimitError as exc:
        attempts.append({"route": route, "status": "limit_refused", "detail": str(exc)})
        return b"", "refused_too_large"
    except Exception:
        attempts.append({"route": route, "status": "network_error", "detail": "Request failed without retry."})
        return b"", "refused_network_error"

    if status in (301, 302, 303, 307, 308):
        attempts.append({"route": route, "status": "redirect_blocked", "http_status": status})
        return b"", "refused_redirect"
    if status == 429:
        attempts.append({"route": route, "status": "rate_limited", "http_status": 429})
        return b"", "refused_rate_limited"
    if status != 200:
        attempts.append({"route": route, "status": "http_error", "http_status": status})
        return b"", "not_found"
    if len(body) > _MAX_BYTES:
        attempts.append({"route": route, "status": "oversize", "bytes": len(body)})
        return b"", "refused_too_large"
    return body, ""


def _crossref_failure(
    doi: str, original_url: str, resolved_url: str, status: str, detail: str, attempts: list[dict[str, Any]]
) -> ResolvedScholarlyRecord:
    return ResolvedScholarlyRecord(
        requested_id=f"doi:{doi}",
        original_doi=doi,
        original_url=original_url,
        resolved_url=resolved_url,
        route="crossref_doi",
        acquisition_status=status,
        prior_failed_attempts=tuple(attempts),
        detail=detail,
    )


def _extract_crossref_authors(msg: dict[str, Any]) -> tuple[str, ...]:
    out: list[str] = []
    for author in msg.get("author") or []:
        if isinstance(author, dict):
            name = " ".join(p for p in (author.get("given", ""), author.get("family", "")) if p).strip()
            if name:
                out.append(name)
    return tuple(out)


def _resolve_crossref_doi(
    doi: str,
    *,
    fetch: FetchFn,
    attempts: list[dict[str, Any]],
    original_url: str,
    expected_title: str = "",
) -> ResolvedScholarlyRecord:
    url = f"https://api.crossref.org/works/{quote(doi, safe='')}"
    body, err = _bounded_call(url, fetch=fetch, attempts=attempts, route="crossref_doi")
    if err:
        return _crossref_failure(
            doi, original_url, url, err, f"Crossref lookup stopped ({err}); no retry or paid fallback.", attempts
        )
    try:
        parsed_body = json.loads(body)
        msg = parsed_body.get("message") if isinstance(parsed_body, Mapping) else None
        if not isinstance(msg, Mapping):
            return _crossref_failure(
                doi, original_url, url, "not_found", "Crossref returned malformed message.", attempts
            )
    except (UnicodeError, ValueError):
        return _crossref_failure(doi, original_url, url, "not_found", "Crossref returned malformed JSON.", attempts)

    returned_doi = str(msg.get("DOI") or "").strip().lower()
    if returned_doi != doi:
        return _crossref_failure(
            doi,
            original_url,
            url,
            "refused_ambiguous_mismatch",
            f"Returned DOI {returned_doi!r} did not match requested {doi!r}.",
            attempts,
        )
    titles = msg.get("title") or []
    title = str(titles[0]).strip() if isinstance(titles, list) and titles else ""
    if expected_title and title and expected_title.strip().casefold() not in title.casefold():
        return _crossref_failure(
            doi,
            original_url,
            url,
            "refused_ambiguous_mismatch",
            "Returned Crossref title mismatched expected title; refusing silent merge.",
            attempts,
        )
    licenses = msg.get("license") or []
    first_license = (
        licenses[0] if isinstance(licenses, list) and licenses and isinstance(licenses[0], Mapping) else None
    )
    license_url = str(first_license.get("URL") or "") if first_license is not None else ""
    update_to = msg.get("update-to") or []
    notice = _check_retraction(json.dumps(update_to) + " " + title)
    issued = msg.get("issued")
    date_parts = issued.get("date-parts") if isinstance(issued, Mapping) else None
    raw_parts = date_parts[0] if isinstance(date_parts, list) and date_parts and isinstance(date_parts[0], list) else []
    pub_parts = [part for part in raw_parts[:3] if part is not None]
    pub_date = "-".join(str(p).zfill(2) for p in pub_parts) if pub_parts else ""
    return ResolvedScholarlyRecord(
        requested_id=f"doi:{doi}",
        original_doi=doi,
        alternate_id=f"doi:{returned_doi}",
        original_url=original_url,
        resolved_url=f"https://doi.org/{returned_doi}",
        route="crossref_doi",
        title=title,
        authors=_extract_crossref_authors(msg),
        publication_date=pub_date,
        source_relationship="update" if update_to else "same_work",
        acquisition_status="retracted_or_corrected" if notice else "metadata_only",
        read_depth="metadata",
        rights_scope=_normalize_license(license_url),
        content_sha256=hashlib.sha256(body).hexdigest(),
        retraction_or_correction_notice=notice,
        prior_failed_attempts=tuple(attempts),
        detail="Crossref metadata only; full text was not fetched.",
    )


def _parse_xml_bytes(xml_bytes: bytes) -> ET.Element | None:
    # Reject DTD/entity declarations before parsing bounded external XML responses.
    upper_xml = xml_bytes.upper()
    if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
        return None
    try:
        return ET.fromstring(xml_bytes.decode("utf-8"))  # noqa: S314 - DTD/ENTITY rejected above over bounded public XML
    except (ET.ParseError, UnicodeDecodeError):
        return None


def _strip_xml_text(xml_bytes: bytes) -> str:
    root = _parse_xml_bytes(xml_bytes)
    if root is None:
        return ""
    body = root.find(".//body")
    target = body if body is not None else root
    parts = [re.sub(r"\s+", " ", elem).strip() for elem in target.itertext()]
    return "\n".join(part for part in parts if part)


def _epmc_query(identifier: ScholarlyIdentifier) -> str:
    if identifier.kind == "pmid":
        query = f"(EXT_ID:{identifier.value} AND SRC:MED)"
    elif identifier.kind == "pmcid":
        query = f'PMCID:"{identifier.value}"'
    else:
        query = f'DOI:"{identifier.value}"'
    return "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(
        {"query": query, "resultType": "core", "format": "json", "pageSize": 5}
    )


def _epmc_oa_full_text(
    *,
    identifier: ScholarlyIdentifier,
    doi: str,
    alt_id: str,
    pmcid: str,
    title: str,
    pub_date: str,
    record_url: str,
    is_oa: bool,
    license_code: str,
    body: bytes,
    fetch: FetchFn,
    attempts: list[dict[str, Any]],
) -> ResolvedScholarlyRecord | None:
    if not is_oa or license_code.lower() not in _PERMISSIVE_OA_LICENSES:
        return ResolvedScholarlyRecord(
            requested_id=identifier.canonical,
            original_doi=identifier.value if identifier.kind == "doi" else doi,
            alternate_id=alt_id,
            resolved_url=record_url,
            route="europe_pmc_oa_xml",
            title=title,
            publication_date=pub_date,
            source_relationship="manuscript",
            acquisition_status="refused_license_unclear",
            read_depth="metadata",
            rights_scope=license_code,
            content_sha256=hashlib.sha256(body).hexdigest(),
            prior_failed_attempts=tuple(attempts),
            detail="PMCID found, but OA status or permissive license is absent/unverified; refusing full-text pull.",
        )
    if not _PMCID_RE.fullmatch(pmcid):
        return None
    xml_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    xml_body, xml_err = _bounded_call(xml_url, fetch=fetch, attempts=attempts, route="europe_pmc_oa_xml")
    if xml_err or not xml_body:
        return None
    extracted = _strip_xml_text(xml_body)
    quality = assess_acquired_content(extracted, content_type="application/xml", url=xml_url, min_chars=80)
    if not quality.usable:
        return None
    return ResolvedScholarlyRecord(
        requested_id=identifier.canonical,
        original_doi=identifier.value if identifier.kind == "doi" else doi,
        alternate_id=alt_id,
        resolved_url=xml_url,
        route="europe_pmc_oa_xml",
        title=title,
        publication_date=pub_date,
        version_label=f"pmc:{pmcid}",
        source_relationship="manuscript",
        acquisition_status="resolved_full_text",
        read_depth="full_text",
        rights_scope=license_code,
        content_sha256=hashlib.sha256(xml_body).hexdigest(),
        prior_failed_attempts=tuple(attempts),
        text=extracted,
        detail="Authorized OA PMC full-text XML verified against declared ID and permissive license.",
    )


def _epmc_failure(
    identifier: ScholarlyIdentifier,
    original_url: str,
    search_url: str,
    status: str,
    detail: str,
    attempts: list[dict[str, Any]],
    *,
    route: str = "europe_pmc_core",
) -> ResolvedScholarlyRecord:
    return ResolvedScholarlyRecord(
        requested_id=identifier.canonical,
        original_doi=identifier.value if identifier.kind == "doi" else "",
        original_url=original_url,
        resolved_url=search_url,
        route=route,
        acquisition_status=status,
        prior_failed_attempts=tuple(attempts),
        detail=detail,
    )


def _resolve_europe_pmc(
    identifier: ScholarlyIdentifier,
    *,
    fetch: FetchFn,
    attempts: list[dict[str, Any]],
    original_url: str,
    allow_oa_full_text: bool = True,
) -> ResolvedScholarlyRecord:
    search_url = _epmc_query(identifier)
    body, err = _bounded_call(search_url, fetch=fetch, attempts=attempts, route="europe_pmc_core")
    if err:
        return _epmc_failure(
            identifier,
            original_url,
            search_url,
            err,
            f"Europe PMC lookup stopped ({err}); no retry performed.",
            attempts,
        )
    try:
        rows = (json.loads(body).get("resultList") or {}).get("result") or []
    except (AttributeError, UnicodeError, ValueError):
        rows = []
    if not isinstance(rows, list) or not rows:
        return _epmc_failure(
            identifier, original_url, search_url, "not_found", "No matching Europe PMC record.", attempts
        )
    if len(rows) > 1 or not isinstance(rows[0], dict):
        return _epmc_failure(
            identifier,
            original_url,
            search_url,
            "refused_ambiguous_mismatch",
            f"Multiple or malformed Europe PMC records ({len(rows)}) returned; refusing silent selection.",
            attempts,
        )
    row = rows[0]
    doi = str(row.get("doi") or "").strip().lower()
    pmid = str(row.get("pmid") or "").strip()
    pmcid = str(row.get("pmcid") or "").strip().upper()
    if (
        (identifier.kind == "doi" and doi != identifier.value.lower())
        or (identifier.kind == "pmid" and pmid != identifier.value)
        or (identifier.kind == "pmcid" and pmcid != identifier.value.upper())
    ):
        return _epmc_failure(
            identifier,
            original_url,
            search_url,
            "refused_ambiguous_mismatch",
            f"Returned Europe PMC record did not match requested {identifier.canonical}.",
            attempts,
        )
    title = str(row.get("title") or "").strip()
    pub_date = str(row.get("firstPublicationDate") or "").strip()
    abstract = str(row.get("abstractText") or "").strip()
    license_code = _normalize_license(str(row.get("license") or ""))
    notice = _check_retraction(f"{title} {row.get('pubTypeList', '')}")
    alt_id = f"pmcid:{pmcid}" if pmcid else (f"pmid:{pmid}" if pmid else f"doi:{doi}")
    record_url = (
        f"https://europepmc.org/article/MED/{pmid}" if pmid else (f"https://doi.org/{doi}" if doi else search_url)
    )
    orig_doi = identifier.value if identifier.kind == "doi" else doi

    if notice:
        return ResolvedScholarlyRecord(
            requested_id=identifier.canonical,
            original_doi=orig_doi,
            alternate_id=alt_id,
            original_url=original_url,
            resolved_url=record_url,
            route="europe_pmc_core",
            title=title,
            publication_date=pub_date,
            source_relationship="update",
            acquisition_status="retracted_or_corrected",
            read_depth="metadata",
            rights_scope=license_code,
            content_sha256=hashlib.sha256(body).hexdigest(),
            retraction_or_correction_notice=notice,
            prior_failed_attempts=tuple(attempts),
            detail=notice,
        )

    if allow_oa_full_text and pmcid:
        oa_record = _epmc_oa_full_text(
            identifier=identifier,
            doi=doi,
            alt_id=alt_id,
            pmcid=pmcid,
            title=title,
            pub_date=pub_date,
            record_url=record_url,
            is_oa=row.get("isOpenAccess") == "Y",
            license_code=license_code,
            body=body,
            fetch=fetch,
            attempts=attempts,
        )
        if oa_record is not None:
            return ResolvedScholarlyRecord(**{**asdict(oa_record), "original_url": original_url})

    if abstract:
        return ResolvedScholarlyRecord(
            requested_id=identifier.canonical,
            original_doi=orig_doi,
            alternate_id=f"pmid:{pmid}" if pmid else alt_id,
            original_url=original_url,
            resolved_url=record_url,
            route="europe_pmc_core",
            title=title,
            publication_date=pub_date,
            source_relationship="same_work",
            acquisition_status="resolved_abstract",
            read_depth="abstract",
            rights_scope=license_code,
            content_sha256=hashlib.sha256(abstract.encode("utf-8")).hexdigest(),
            prior_failed_attempts=tuple(attempts),
            text=abstract,
            detail="Author abstract only; supports claims about the abstract, not unseen methods or full-text results.",
        )

    return ResolvedScholarlyRecord(
        requested_id=identifier.canonical,
        original_doi=orig_doi,
        alternate_id=alt_id,
        original_url=original_url,
        resolved_url=record_url,
        route="europe_pmc_core",
        title=title,
        publication_date=pub_date,
        source_relationship="same_work",
        acquisition_status="metadata_only",
        read_depth="metadata",
        rights_scope=license_code,
        content_sha256=hashlib.sha256(body).hexdigest(),
        prior_failed_attempts=tuple(attempts),
        detail="Metadata lead only; no abstract or authorized OA full text returned.",
    )


def _resolve_arxiv(
    identifier: ScholarlyIdentifier,
    *,
    fetch: FetchFn,
    attempts: list[dict[str, Any]],
    original_url: str,
) -> ResolvedScholarlyRecord:
    url = "https://export.arxiv.org/api/query?" + urlencode({"id_list": identifier.value})
    body, err = _bounded_call(url, fetch=fetch, attempts=attempts, route="arxiv_metadata")
    if err:
        return _epmc_failure(
            identifier,
            original_url,
            url,
            err,
            f"arXiv lookup stopped ({err}); no retry performed.",
            attempts,
            route="arxiv_metadata",
        )
    root = _parse_xml_bytes(body)
    if root is None:
        return _epmc_failure(
            identifier,
            original_url,
            url,
            "not_found",
            "arXiv response was malformed XML.",
            attempts,
            route="arxiv_metadata",
        )
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        return _epmc_failure(
            identifier,
            original_url,
            url,
            "not_found",
            "No arXiv entry returned.",
            attempts,
            route="arxiv_metadata",
        )
    title = re.sub(r"\s+", " ", entry.findtext("atom:title", default="", namespaces=ns)).strip()
    summary = re.sub(r"\s+", " ", entry.findtext("atom:summary", default="", namespaces=ns)).strip()
    published = entry.findtext("atom:published", default="", namespaces=ns)[:10]
    raw_id = entry.findtext("atom:id", default="", namespaces=ns)
    doi = entry.findtext("arxiv:doi", default="", namespaces=ns).strip().lower()
    version_match = re.search(r"(v\d+)$", raw_id)
    version_label = version_match.group(1) if version_match else identifier.version
    return ResolvedScholarlyRecord(
        requested_id=identifier.canonical,
        original_doi=doi,
        alternate_id=identifier.canonical,
        original_url=original_url,
        resolved_url=raw_id or url,
        route="arxiv_metadata",
        title=title,
        publication_date=published,
        version_label=version_label,
        source_relationship="preprint",
        acquisition_status="resolved_abstract" if summary else "metadata_only",
        read_depth="abstract" if summary else "metadata",
        rights_scope="arxiv_preprint" if summary else "unverified",
        content_sha256=hashlib.sha256(summary.encode("utf-8") if summary else body).hexdigest(),
        prior_failed_attempts=tuple(attempts),
        text=summary,
        detail=(
            "arXiv preprint abstract only; verify version and peer-reviewed edition separately."
            if summary
            else "arXiv metadata record only."
        ),
    )


def resolve_alternate_scholarly_source(
    source_hint: str,
    *,
    original_url: str = "",
    prior_failure: str = "",
    expected_title: str = "",
    fetch: FetchFn | None = None,
    allow_oa_full_text: bool = True,
) -> ResolvedScholarlyRecord:
    """Resolve an exact DOI/PMID/PMCID/arXiv ID via bounded free public routes."""
    ids = extract_scholarly_identifiers(source_hint or original_url)
    if not ids:
        return ResolvedScholarlyRecord(
            requested_id="",
            original_url=original_url,
            acquisition_status="not_found",
            detail="No exact DOI, PMID, PMCID, or arXiv identifier supplied; never guesses from title.",
        )
    caller_fetch = fetch or _default_fetch
    attempts: list[dict[str, Any]] = (
        [{"route": "primary_url", "url": original_url, "status": "failed", "detail": prior_failure}]
        if original_url or prior_failure
        else []
    )
    primary_id = ids[0]
    if primary_id.kind in ("pmid", "pmcid"):
        return _resolve_europe_pmc(
            primary_id,
            fetch=caller_fetch,
            attempts=attempts,
            original_url=original_url,
            allow_oa_full_text=allow_oa_full_text,
        )
    if primary_id.kind == "arxiv":
        return _resolve_arxiv(primary_id, fetch=caller_fetch, attempts=attempts, original_url=original_url)

    epmc = _resolve_europe_pmc(
        primary_id,
        fetch=caller_fetch,
        attempts=attempts,
        original_url=original_url,
        allow_oa_full_text=allow_oa_full_text,
    )
    if epmc.acquisition_status != "not_found":
        return epmc
    return _resolve_crossref_doi(
        primary_id.value,
        fetch=caller_fetch,
        attempts=attempts,
        original_url=original_url,
        expected_title=expected_title,
    )
