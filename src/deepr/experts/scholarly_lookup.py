"""Read-only exact-ID scholarly discovery via Europe PMC, never corpus evidence.

The public core endpoint may return copyrighted abstracts. Keep them transient;
return only bounded identifiers and availability metadata. No full text is
requested and no source is admitted to a corpus by this module.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode, urlsplit

_ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
_MAX_IDS = 4
_PAGE_SIZE = 20
_MAX_BYTES = 768 * 1024
_MAX_SECONDS = 30
_PMID = re.compile(r"[1-9][0-9]{0,11}")
_PMCID = re.compile(r"PMC[1-9][0-9]{0,11}")
_DOI = re.compile(r"10\.[0-9]{4,9}/[a-z0-9._;()/:-]{1,180}")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_LICENSE_CODES = frozenset({"cc0", "cc by", "cc by-sa", "cc by-nd", "cc by-nc", "cc by-nc-sa", "cc by-nc-nd"})


@dataclass(frozen=True)
class Identifier:
    kind: str
    value: str


@dataclass(frozen=True)
class Discovery:
    requested: Identifier
    status: str
    doi: str = ""
    pmid: str = ""
    pmcid: str = ""
    record_url: str = ""
    first_publication_date: str = ""
    read_depth: str = "none"
    abstract_available: bool = False
    abstract_character_count: int = 0
    open_access_reported: bool = False
    reported_license: str = "unverified"
    detail: str = ""


@dataclass(frozen=True)
class LookupReceipt:
    observed_at: str
    status: str
    records: list[Discovery]
    request_count: int = 0
    http_status: int | None = None
    response_sha256: str = ""
    detail: str = ""

    @property
    def exit_code(self) -> int:
        matched = sum(row.status == "matched" for row in self.records)
        return 0 if matched == len(self.records) and matched else 1 if matched else 2

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "deepr-scholarly-lookup-v1",
            "provider": "europe_pmc_core",
            "cost_usd": 0.0,
            "full_text_fetched": False,
            "abstract_text_retained": False,
            "corpus_mutated": False,
            **asdict(self),
        }


class AcquisitionLimit(ValueError):
    """The response exceeded the bounded acquisition envelope."""


def explicit_identifiers(pmids: tuple[str, ...], dois: tuple[str, ...]) -> list[Identifier]:
    """Accept explicit identifiers only, not free-form syntax or query text."""
    if not 1 <= len(pmids) + len(dois) <= _MAX_IDS:
        raise ValueError(f"Pass between 1 and {_MAX_IDS} explicit PMID/DOI identifiers.")
    result: list[Identifier] = []
    for kind, values, pattern in (("pmid", pmids, _PMID), ("doi", dois, _DOI)):
        for raw in values:
            value = raw.strip().lower()
            if not pattern.fullmatch(value):
                raise ValueError(f"Invalid or unsupported {kind.upper()} identifier; use a bare identifier.")
            identifier = Identifier(kind, value)
            if identifier not in result:
                result.append(identifier)
    return result


def _query_url(ids: list[Identifier]) -> str:
    terms = [f"(EXT_ID:{item.value} AND SRC:MED)" if item.kind == "pmid" else f'DOI:"{item.value}"' for item in ids]
    return (
        _ENDPOINT
        + "?"
        + urlencode({"query": " OR ".join(terms), "resultType": "core", "format": "json", "pageSize": _PAGE_SIZE})
    )


def _fetch_core(url: str) -> tuple[int, bytes]:
    """One pinned public GET, with neither redirects nor address fallback."""
    parsed = urlsplit(url)
    if parsed._replace(query="").geturl() != _ENDPOINT:
        raise ValueError("Only the fixed Europe PMC core endpoint is permitted.")
    from deepr.utils.pinned_http import close_pinned_response, pinned_get

    started = time.monotonic()
    response = pinned_get(
        url,
        address_failover=False,
        redact_request_target=True,
        headers={"Accept": "application/json", "User-Agent": "Deepr scholarly lookup"},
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
                raise AcquisitionLimit("Europe PMC response exceeded the byte or elapsed-time limit.")
            body.extend(chunk)
        return response.status_code, bytes(body)
    finally:
        close_pinned_response(response)


def _field(record: dict[str, Any], key: str, pattern: re.Pattern[str], *, lower: bool = False) -> str:
    value = record.get(key)
    if not isinstance(value, str):
        return ""
    value = value.lower() if lower else value
    return value if pattern.fullmatch(value) else ""


def _match(item: Identifier, record: dict[str, Any]) -> bool:
    if item.kind == "pmid":
        return record.get("source") == "MED" and record.get("id") == item.value and record.get("pmid") == item.value
    return _field(record, "doi", _DOI, lower=True) == item.value


def _discovery(item: Identifier, rows: list[dict[str, Any]]) -> Discovery:
    matches = [row for row in rows if _match(item, row)]
    if not matches:
        return Discovery(item, "not_found", detail="No exact identifier match in the bounded response.")
    if len(matches) != 1:
        return Discovery(item, "ambiguous", detail="Multiple matching records; do not silently choose an edition.")
    row = matches[0]
    pmid = _field(row, "pmid", _PMID)
    doi = _field(row, "doi", _DOI, lower=True)
    pmcid = _field(row, "pmcid", _PMCID)
    abstract = row.get("abstractText")
    abstract_chars = len(abstract.strip()) if isinstance(abstract, str) else 0
    license_value = row.get("license")
    license_code = license_value.lower().strip() if isinstance(license_value, str) else ""
    return Discovery(
        item,
        "matched",
        doi=doi,
        pmid=pmid,
        pmcid=pmcid,
        record_url=f"https://europepmc.org/article/MED/{pmid}" if pmid else f"https://doi.org/{doi}" if doi else "",
        first_publication_date=_field(row, "firstPublicationDate", _DATE),
        read_depth="metadata",
        abstract_available=abstract_chars > 0,
        abstract_character_count=abstract_chars,
        open_access_reported=row.get("isOpenAccess") == "Y",
        reported_license=license_code if license_code in _LICENSE_CODES else "unverified",
        detail="Availability metadata only; abstract and full text not retained, licence not independently verified.",
    )


def lookup_identifiers(
    pmids: tuple[str, ...],
    dois: tuple[str, ...],
    *,
    fetch: Callable[[str], tuple[int, bytes]] | None = None,
) -> LookupReceipt:
    """One finite lookup for explicitly supplied identifiers, no corpus write."""
    ids = explicit_identifiers(pmids, dois)
    observed_at = datetime.now(UTC).isoformat()

    def failure(reason: str, *, http_status: int | None = None) -> LookupReceipt:
        return LookupReceipt(
            observed_at,
            "failed",
            [Discovery(item, "unverified", detail=reason) for item in ids],
            1,
            http_status,
            detail=reason,
        )

    try:
        status, body = (fetch or _fetch_core)(_query_url(ids))
    except AcquisitionLimit:
        return failure("Response exceeded the acquisition envelope; no retry performed.")
    except Exception:
        # Never reflect response bodies, transport exception strings or secrets.
        return failure("Europe PMC request failed; no retry performed.")
    if status != 200:
        return failure(f"Europe PMC returned HTTP {status}; no retry performed.", http_status=status)
    if len(body) > _MAX_BYTES:
        return failure("Response exceeded byte limit; no retry performed.", http_status=status)
    try:
        payload = json.loads(body)
    except (UnicodeError, ValueError):
        return failure("Europe PMC response was not valid JSON.", http_status=status)
    result_list = payload.get("resultList") if isinstance(payload, dict) else None
    rows = result_list.get("result") if isinstance(result_list, dict) else None
    count = payload.get("hitCount") if isinstance(payload, dict) else None
    if (
        not isinstance(rows, list)
        or type(count) is not int
        or count != len(rows)
        or count > _PAGE_SIZE
        or not all(isinstance(row, dict) for row in rows)
    ):
        return failure("Europe PMC records malformed or incomplete; no paging or implicit retry.", http_status=status)
    records = [_discovery(item, rows) for item in ids]
    matched = sum(row.status == "matched" for row in records)
    return LookupReceipt(
        observed_at,
        "matched" if matched == len(records) else "partial" if matched else "unresolved",
        records,
        1,
        status,
        hashlib.sha256(body).hexdigest(),
        "A record is a discovery lead, not source review, a licensed copy, or scientific evidence.",
    )
