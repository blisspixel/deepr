"""Knowledge absorption from external tool outputs.

Parses structured tool responses into categorized findings with
confidence levels for integration into expert belief states.

Feature: mcp-client-agent-interop
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from deepr.utils.prompt_security import sanitize_untrusted_content

logger = logging.getLogger(__name__)

# Confidence thresholds for the generic compatibility parser
_CONFIDENCE_THRESHOLDS: dict[str, float] = {
    "infrastructure": 0.8,
    "academic": 0.7,
    "strategic": 0.5,
}

# Source type to category mapping
_SOURCE_CATEGORY_MAP: dict[str, str] = {
    "DNS": "infrastructure",
    "dns": "infrastructure",
    "whois": "infrastructure",
    "network": "infrastructure",
    "paper": "academic",
    "citation": "academic",
    "journal": "academic",
    "corpus": "academic",
    "synthesis": "academic",
    "scrape": "strategic",
    "api": "strategic",
    "market": "strategic",
    "financial": "strategic",
}


def _finding_text(entry: Any, *keys: str) -> str:
    """Safely extract display text from a list entry.

    Entries from tool responses may be strings, dicts (preferred keys tried
    in order), or other scalars (ints, floats, bools). This never raises on
    non-dict, non-str input - e.g. an ``insights: [5, 7]`` list - which a bare
    ``entry.get(...)`` would crash on.
    """
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in keys:
            value = entry.get(key)
            if value:
                return str(value)
    return str(entry)


@dataclass
class AbsorbedFinding:
    """A single finding extracted from external tool output."""

    text: str
    category: str
    confidence: float | None  # None when the parser has no assessment of claim support.
    source_type: str  # e.g., "DNS", "paper", "scrape", "api"
    source_tool: str  # e.g., "recon/domain_lookup"
    raw_data: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)
    lineage: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        label = self.source_tool or self.source_type or "tool output"
        sanitized = sanitize_untrusted_content(self.text, source_label=label)
        self.text = sanitized.sanitized
        if sanitized.patterns_detected:
            self.raw_data = {**self.raw_data, "prompt_security": sanitized.to_metadata()}


def _clean_str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _str_list(value: Any) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return []


def _extract_artifact_digest(record: Mapping[str, Any], parent: Mapping[str, Any] | None = None) -> str:
    """Locate an exact producer artifact digest without computing one over partial text."""
    for source in (record, parent or {}):
        for key in ("whole_artifact_sha256", "content_sha256", "artifact_digest", "artifact_sha256"):
            digest = _clean_str(source.get(key))
            if digest:
                return digest
        for nested_key in ("delivered", "evidence"):
            nested = source.get(nested_key)
            if isinstance(nested, Mapping):
                for key in ("whole_artifact_sha256", "content_sha256", "artifact_digest", "artifact_sha256"):
                    digest = _clean_str(nested.get(key))
                    if digest:
                        return digest
    return ""


def _find_verification_receipt(
    record: Mapping[str, Any], parent: Mapping[str, Any] | None = None
) -> Mapping[str, Any] | None:
    for source in (record, parent or {}):
        for key in ("verification_receipt", "check_receipt", "verification", "checks"):
            candidate = source.get(key)
            if isinstance(candidate, Mapping) and candidate:
                return candidate
        evidence = source.get("evidence")
        if isinstance(evidence, Mapping):
            for key in ("verification_receipt", "check_receipt", "verification", "checks"):
                candidate = evidence.get(key)
                if isinstance(candidate, Mapping) and candidate:
                    return candidate
    return None


def _receipt_digest_binding(artifact_digest: str, receipt_digest: str) -> tuple[bool | None, list[str]]:
    if not receipt_digest:
        return None, ["receipt_missing_artifact_digest"]
    if not artifact_digest:
        return None, ["artifact_missing_digest_for_receipt_binding"]
    if receipt_digest != artifact_digest:
        return False, ["receipt_bound_to_different_artifact_digest"]
    return True, []


def _verification_status(
    *,
    digest_match: bool | None,
    result: str,
    mode: str,
    has_unsupported: bool,
    has_omissions: bool,
) -> str:
    lower_result = result.lower()
    if digest_match is False:
        return "digest_mismatch"
    if lower_result in {"fail", "failed", "error"}:
        return "failed"
    if has_unsupported or lower_result in {"warn", "warning", "unsupported", "flagged"}:
        return "warning"
    if has_omissions or mode.lower() == "warn":
        return "partial"
    return "recorded"


def _extract_verification_limits(
    record: Mapping[str, Any],
    parent: Mapping[str, Any] | None = None,
    *,
    artifact_digest: str = "",
) -> dict[str, Any]:
    """Preserve producer verification scope, result, digest binding, and omissions.

    Missing or partial checks never become a blanket verified verdict, and
    unverified or warning-mode material is retained for operator review rather
    than silently discarded.
    """
    receipt = _find_verification_receipt(record, parent)
    if receipt is None:
        return {
            "present": False,
            "status": "unknown",
            "mode": "unknown",
            "coverage": [],
            "result": "unknown",
            "omissions": ["producer_verification_receipt_missing"],
            "artifact_digest": "",
            "digest_match": None,
            "blanket_verified": False,
            "grants_local_authority": False,
        }

    mode = _clean_str(receipt.get("mode")) or "unknown"
    result = _clean_str(receipt.get("result") or receipt.get("status")) or "unknown"
    coverage = _str_list(receipt.get("coverage") or receipt.get("checked") or receipt.get("scopes"))
    omissions = _str_list(receipt.get("omissions") or receipt.get("skipped") or receipt.get("unchecked"))
    prose_omitted = receipt.get("prose_checked") is False or (
        bool(coverage) and all("numeric" in item.lower() for item in coverage)
    )
    if prose_omitted and "prose_check_omitted" not in omissions:
        omissions.append("prose_check_omitted")

    unsupported = receipt.get("unsupported_claims")
    has_unsupported = (isinstance(unsupported, list) and bool(unsupported)) or (
        isinstance(unsupported, int) and not isinstance(unsupported, bool) and unsupported > 0
    )

    receipt_digest = _clean_str(
        receipt.get("artifact_digest") or receipt.get("content_sha256") or receipt.get("artifact_sha256")
    )
    digest_match, digest_omissions = _receipt_digest_binding(artifact_digest, receipt_digest)
    omissions.extend(note for note in digest_omissions if note not in omissions)

    status = _verification_status(
        digest_match=digest_match,
        result=result,
        mode=mode,
        has_unsupported=has_unsupported,
        has_omissions=bool(omissions),
    )

    out: dict[str, Any] = {
        "present": True,
        "status": status,
        "mode": mode,
        "coverage": coverage,
        "result": result,
        "omissions": omissions,
        "artifact_digest": receipt_digest,
        "digest_match": digest_match,
        "blanket_verified": False,
        "grants_local_authority": False,
    }
    if unsupported is not None:
        out["unsupported_claims"] = unsupported
    return out


def _extract_distillr_lineage(
    record: Mapping[str, Any],
    parent: Mapping[str, Any] | None = None,
    *,
    source_kind: str = "unknown",
    artifact_digest: str = "",
) -> dict[str, Any]:
    """Preserve source kind, artifact identity, and derived-synthesis lineage."""
    parent_map = parent or {}
    evidence = record.get("evidence") if isinstance(record.get("evidence"), Mapping) else {}
    delivered = record.get("delivered") if isinstance(record.get("delivered"), Mapping) else {}
    derived_from = _str_list(record.get("derived_from") or parent_map.get("derived_from"))
    lineage_obj = record.get("lineage") or parent_map.get("lineage")
    lineage: dict[str, Any] = {
        "source_kind": source_kind,
        "artifact_digest": artifact_digest,
        "path": _clean_str(record.get("path") or parent_map.get("path")),
        "origin": _clean_str(record.get("origin") or parent_map.get("origin")),
        "artifact_type": _clean_str(
            record.get("artifact_type") or evidence.get("artifact_type") or parent_map.get("artifact_type")
        ),
        "synthesis_path": _clean_str(
            record.get("corpus_synthesis_path")
            or record.get("synthesis_path")
            or parent_map.get("corpus_synthesis_path")
            or parent_map.get("synthesis_path")
        ),
        "derived_from": derived_from,
    }
    if delivered:
        lineage["delivered"] = dict(delivered)
    if isinstance(lineage_obj, Mapping):
        lineage["producer_lineage"] = dict(lineage_obj)
    return {k: v for k, v in lineage.items() if v not in ("", [], {})}


def _video_discovery_and_evidence_fields(
    row: Mapping[str, Any],
    data: Mapping[str, Any],
    *,
    source_kind: str,
    has_text: bool,
) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """Separate discovery/popularity signals from transcript/speaker passage provenance (#315)."""
    discovery_fields: dict[str, Any] = {}
    for key in ("video_id", "video_url", "recommendation_permalink", "recommendation_date", "selected_reason"):
        if val := _clean_str(row.get(key) or data.get(key)):
            discovery_fields[key] = val
    rec_count = row.get("recommendation_count") if "recommendation_count" in row else data.get("recommendation_count")
    if type(rec_count) is int and rec_count >= 0:
        discovery_fields["recommendation_count"] = rec_count

    evidence_fields: dict[str, Any] = {}
    for key in ("speaker", "timestamp", "locator"):
        if val := _clean_str(row.get(key) or data.get(key)):
            evidence_fields[key] = val
    missing_transcript = bool(row.get("missing_transcript")) or (
        source_kind in {"video", "transcript"} and not has_text
    )
    if missing_transcript:
        evidence_fields["transcript_present"] = False
    elif has_text and (source_kind in {"video", "transcript"} or evidence_fields):
        evidence_fields["transcript_present"] = True
    return discovery_fields, evidence_fields, missing_transcript


def _stage_distillr_entry(entry: Any, *, key: str, data: Mapping[str, Any], topic: str, tool: str) -> AbsorbedFinding:
    row = entry if isinstance(entry, dict) else {}
    content = row.get("text") if isinstance(entry, dict) else entry
    has_text = isinstance(content, str) and bool(content.strip())
    display_fields = (content, row.get("preview"), row.get("title"), row.get("path"))
    summary = next((value for value in display_fields if isinstance(value, str) and value.strip()), "Metadata only")
    if not isinstance(entry, (str, dict)):
        summary = str(entry)
    kinds = {
        value.strip() for value in (row.get("source_type"), row.get("kind")) if isinstance(value, str) and value.strip()
    }
    provenance: dict[str, Any] = {"topic": topic, "entry": entry}
    if "content_sha256_meaning" in data:
        provenance["content_sha256_meaning"] = data["content_sha256_meaning"]
    source_kind = kinds.pop() if len(kinds) == 1 else "unknown"
    artifact_digest = _extract_artifact_digest(row, data)
    discovery_fields, evidence_fields, missing_transcript = _video_discovery_and_evidence_fields(
        row, data, source_kind=source_kind, has_text=has_text
    )
    verification = _extract_verification_limits(row, data, artifact_digest=artifact_digest)
    if missing_transcript:
        omissions = list(verification.get("omissions") or [])
        if "missing_transcript_evidence" not in omissions:
            omissions.append("missing_transcript_evidence")
        verification = {**verification, "omissions": omissions}
        if verification.get("status") == "complete":
            verification["status"] = "partial"
    lineage = _extract_distillr_lineage(row, data, source_kind=source_kind, artifact_digest=artifact_digest)
    if discovery_fields:
        lineage["discovery"] = discovery_fields
    if evidence_fields:
        lineage["evidence"] = evidence_fields
    discovery = key == "results" or not has_text or missing_transcript
    return AbsorbedFinding(
        text=str(summary)[:300],
        category="discovery" if discovery else "source_material",
        confidence=None,
        source_type=source_kind,
        source_tool=tool,
        raw_data=provenance,
        verification=verification,
        lineage=lineage,
    )


def _distillr_entries(data: dict[str, Any], topic: str, tool: str) -> list[AbsorbedFinding]:
    """Stage the first populated list, keeping artifact metadata out of passage text."""
    for key in ("insights", "key_findings", "findings", "results", "items"):
        entries = data.get(key)
        if isinstance(entries, list) and entries:
            return [
                _stage_distillr_entry(entry, key=key, data=data, topic=topic, tool=tool)
                for entry in entries[:10]
                if entry
            ]
    return []


def summarize_distillr_evidence_origins(findings: Sequence[AbsorbedFinding]) -> dict[str, Any]:
    """Deduplicate repeated recommendations/comments pointing at one underlying video or origin (#315)."""
    seen_origins: set[str] = set()
    recommendation_only_count = 0
    missing_transcript_count = 0
    duplicate_origin_mentions = 0
    for item in findings:
        lineage = item.lineage if isinstance(item.lineage, Mapping) else {}
        discovery = lineage.get("discovery") if isinstance(lineage.get("discovery"), Mapping) else {}
        evidence = lineage.get("evidence") if isinstance(lineage.get("evidence"), Mapping) else {}
        if item.category == "discovery" or item.source_type == "recommendation":
            recommendation_only_count += 1
        if evidence.get("transcript_present") is False or "missing_transcript_evidence" in (
            item.verification.get("omissions") or []
        ):
            missing_transcript_count += 1
        origin_key = (
            _clean_str(discovery.get("video_url"))
            or _clean_str(discovery.get("video_id"))
            or _clean_str(lineage.get("origin"))
            or _clean_str(lineage.get("artifact_digest"))
        )
        if not origin_key or item.category == "discovery":
            continue
        if origin_key in seen_origins:
            duplicate_origin_mentions += 1
        else:
            seen_origins.add(origin_key)
    return {
        "total_findings": len(findings),
        "independent_evidence_origins": len(seen_origins),
        "duplicate_origin_mentions": duplicate_origin_mentions,
        "recommendation_only_count": recommendation_only_count,
        "missing_transcript_count": missing_transcript_count,
    }


def _distillr_ingestion_counts(data: dict[str, Any]) -> dict[str, int]:
    counts = {}
    fields = {
        "papers_ingested": "papers",
        "videos_ingested": "videos",
        "sites_ingested": "sites",
        "items_ingested": "sources",
    }
    for count_key, label in fields.items():
        value = data.get(count_key)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if type(value) is int and value > 0:
            counts[label] = value
    return counts


class KnowledgeAbsorber:
    """Parse external tool output into categorized findings.

    Classifies findings by category (infrastructure, academic, strategic)
    and assigns confidence levels based on source type.

    Usage::

        absorber = KnowledgeAbsorber()
        findings = absorber.absorb(tool_response, source_type="DNS")
        for f in findings:
            print(f"{f.category}: {f.text} (confidence={f.confidence})")
    """

    def categorize(self, data: dict[str, Any]) -> str:
        """Classify findings based on data content.

        Looks at source_type field or infers from data keys.

        Returns:
            One of: "infrastructure", "academic", "strategic"
        """
        source_type = data.get("source_type", "")
        if source_type:
            category = _SOURCE_CATEGORY_MAP.get(source_type, "strategic")
            return category

        # Infer from data keys
        keys = set(data.keys())
        infra_keys = {"provider", "dns", "ip", "nameservers", "mx", "services"}
        academic_keys = {"title", "authors", "abstract", "doi", "citations"}

        if keys & infra_keys:
            return "infrastructure"
        if keys & academic_keys:
            return "academic"
        return "strategic"

    def absorb(
        self,
        tool_response: dict[str, Any],
        source_type: str,
        source_tool: str = "",
    ) -> list[AbsorbedFinding]:
        """Parse structured tool response into findings with confidence.

        Confidence assignment:
        - DNS/infrastructure -> 0.8+
        - academic -> 0.7+
        - strategic -> 0.5+

        Args:
            tool_response: Structured response from external tool.
            source_type: Type of source (DNS, paper, scrape, api).
            source_tool: Tool identifier (e.g., "recon/domain_lookup").

        Returns:
            List of AbsorbedFinding with category and confidence.
        """
        findings: list[AbsorbedFinding] = []
        category = _SOURCE_CATEGORY_MAP.get(source_type, "strategic")
        base_confidence = _CONFIDENCE_THRESHOLDS.get(category, 0.5)

        # Extract findings from response structure
        items = self._extract_items(tool_response)

        for item in items:
            text = _finding_text(item, "text", "value")
            confidence = self._compute_confidence(item, base_confidence)

            findings.append(
                AbsorbedFinding(
                    text=str(text),
                    category=category,
                    confidence=confidence,
                    source_type=source_type,
                    source_tool=source_tool,
                    raw_data=item if isinstance(item, dict) else {"value": item},
                )
            )

        # If no items extracted, create a single finding from the response
        if not findings and tool_response:
            text = tool_response.get("summary", "") or str(tool_response)
            findings.append(
                AbsorbedFinding(
                    text=str(text)[:200],
                    category=category,
                    confidence=base_confidence,
                    source_type=source_type,
                    source_tool=source_tool,
                    raw_data=tool_response,
                )
            )

        return findings

    def _extract_items(self, response: dict[str, Any]) -> list[Any]:
        """Extract individual items from a tool response."""
        # Try common response structures
        for key in ("results", "findings", "items", "records", "data"):
            if key in response and isinstance(response[key], list):
                return response[key]

        # For DNS/recon responses
        for key in ("services", "related_domains", "insights"):
            if key in response and isinstance(response[key], list):
                return response[key]

        return []

    def _compute_confidence(
        self,
        item: Any,
        base_confidence: float,
    ) -> float:
        """Compute confidence for a single finding.

        Adjusts base confidence based on item quality signals.
        """
        if not isinstance(item, dict):
            return base_confidence

        # Boost for items with explicit confidence
        if "confidence" in item:
            try:
                return max(base_confidence, min(1.0, float(item["confidence"])))
            except (TypeError, ValueError):
                pass

        # Slight boost for items with more data
        field_count = len(item)
        if field_count >= 5:
            return min(1.0, base_confidence + 0.05)

        return base_confidence

    def categorize_recon_response(self, payload: dict[str, Any], domain: str = "") -> list[AbsorbedFinding]:
        """Specialized high-fidelity parser for real recon-tool lookup_tenant (and kin) output.

        Understands the concrete shape shipped by recon-tool:
        - services (list of slugs or objects)
        - related_domains / tenant_domains
        - insights (list of strings or objects)
        - top-level tenant / provider / email_security info

        Always emits "infrastructure" findings at >=0.8 confidence (cost:0 instrument).
        Falls back gracefully to generic extraction.
        """
        findings: list[AbsorbedFinding] = []
        if not isinstance(payload, dict):
            return findings

        # MCPClientProxy wraps result under 'result' for some paths; unwrap
        raw = payload.get("result", payload) if "result" in payload else payload
        if not isinstance(raw, dict):
            return findings
        data: dict[str, Any] = raw

        # Primary: services (highest signal)
        services = data.get("services") or []
        if isinstance(services, list):
            for svc in services:
                if not svc:
                    continue
                text = _finding_text(svc, "name", "slug")
                findings.append(
                    AbsorbedFinding(
                        text=f"Detected service: {text}",
                        category="infrastructure",
                        confidence=0.88,
                        source_type="DNS",
                        source_tool="recon/lookup_tenant",
                        raw_data={"domain": domain, "service": svc},
                    )
                )

        # Related domains (strong infrastructure signal)
        for key in ("related_domains", "tenant_domains", "aliases"):
            rel = data.get(key) or []
            if isinstance(rel, list):
                for r in rel[:10]:  # cap noise
                    if r:
                        text = r if isinstance(r, str) else str(r)
                        findings.append(
                            AbsorbedFinding(
                                text=f"Related domain: {text}",
                                category="infrastructure",
                                confidence=0.82,
                                source_type="DNS",
                                source_tool="recon/lookup_tenant",
                                raw_data={"domain": domain, "related": r},
                            )
                        )

        # Insights (derived observations - still high value for infrastructure)
        insights = data.get("insights") or []
        if isinstance(insights, list):
            for ins in insights[:8]:
                if not ins:
                    continue
                text = _finding_text(ins, "text")
                findings.append(
                    AbsorbedFinding(
                        text=f"Insight: {text}",
                        category="infrastructure",
                        confidence=0.80,
                        source_type="DNS",
                        source_tool="recon/lookup_tenant",
                        raw_data={"domain": domain, "insight": ins},
                    )
                )

        # Top-level tenant / provider / email security posture (very high signal)
        tenant = data.get("tenant") or data.get("company") or data.get("name")
        provider = data.get("provider") or data.get("primary_provider")
        if tenant or provider:
            parts = []
            if tenant:
                parts.append(f"tenant={tenant}")
            if provider:
                parts.append(f"provider={provider}")
            findings.append(
                AbsorbedFinding(
                    text="Identity: " + ", ".join(parts),
                    category="infrastructure",
                    confidence=0.90,
                    source_type="DNS",
                    source_tool="recon/lookup_tenant",
                    raw_data={"domain": domain, "tenant": tenant, "provider": provider},
                )
            )

        # Email security posture block if present
        email_sec = data.get("email_security") or data.get("dmarc") or data.get("spf")
        if email_sec:
            findings.append(
                AbsorbedFinding(
                    text=f"Email security posture: {email_sec if isinstance(email_sec, str) else 'present'}",
                    category="infrastructure",
                    confidence=0.85,
                    source_type="DNS",
                    source_tool="recon/lookup_tenant",
                    raw_data={"domain": domain, "email_security": email_sec},
                )
            )

        # Final fallback: if we still have nothing but real data, make one synthetic finding
        if not findings and data:
            summary = data.get("summary") or str(list(data.keys())[:6])
            findings.append(
                AbsorbedFinding(
                    text=f"Recon data for {domain or 'domain'}: {summary}"[:220],
                    category="infrastructure",
                    confidence=0.78,
                    source_type="DNS",
                    source_tool="recon/lookup_tenant",
                    raw_data=data,
                )
            )

        return findings

    def categorize_distillr_response(
        self,
        payload: dict[str, Any],
        topic: str = "",
        tool: str = "distillr/papers",
    ) -> list[AbsorbedFinding]:
        """Stage decoded Distillr records with their declared provenance, without grading claims."""
        if not isinstance(payload, dict):
            return []
        data = payload.get("result", payload)
        if not isinstance(data, dict) or not data:
            return []
        topic = topic or str(data.get("topic") or data.get("query") or "").strip()

        if data.get("status") not in (None, "ok", "success") or data.get("error"):
            message = str(data.get("error") or data["status"])
            return [AbsorbedFinding(message[:300], "metadata", None, "status", tool, data)]
        content = data.get("content")
        path = data.get("path")
        if isinstance(path, str) and path.strip() and isinstance(content, str) and content.strip():
            artifact_digest = _extract_artifact_digest(data)
            kinds = {
                value.strip()
                for value in (data.get("source_type"), data.get("kind"))
                if isinstance(value, str) and value.strip()
            }
            source_kind = kinds.pop() if len(kinds) == 1 else "unknown"
            return [
                AbsorbedFinding(
                    content[:300],
                    "source_material",
                    None,
                    "artifact",
                    tool,
                    data,
                    verification=_extract_verification_limits(data, artifact_digest=artifact_digest),
                    lineage=_extract_distillr_lineage(data, source_kind=source_kind, artifact_digest=artifact_digest),
                )
            ]

        findings = []
        synthesis = data.get("corpus_synthesis_path") or data.get("synthesis_path")
        counts = _distillr_ingestion_counts(data)
        if synthesis or counts:
            parts = ", ".join(f"{n} {kind}" for kind, n in counts.items())
            text = f"Ingested corpus ({parts})" if counts else "Corpus artifact"
            if topic:
                text += f" on '{topic}'"
            if synthesis:
                text += f"; synthesis at {synthesis}"
            artifact_digest = _extract_artifact_digest(data)
            findings.append(
                AbsorbedFinding(
                    text,
                    "metadata",
                    None,
                    "corpus",
                    tool,
                    {"topic": topic, "synthesis": synthesis, "counts": counts},
                    verification=_extract_verification_limits(data, artifact_digest=artifact_digest),
                    lineage=_extract_distillr_lineage(data, source_kind="corpus", artifact_digest=artifact_digest),
                )
            )

        findings.extend(_distillr_entries(data, topic, tool))
        if not findings:
            summary = data.get("summary") or data.get("message") or "Metadata only"
            findings.append(
                AbsorbedFinding(
                    f"Distillr corpus for {topic or 'topic'}: {summary}"[:220], "metadata", None, "corpus", tool, data
                )
            )
        return findings

    def categorize_primr_response(
        self,
        payload: dict[str, Any],
        company: str = "",
        tool: str = "primr/research_company",
    ) -> list[AbsorbedFinding]:
        """Specialized parser for primr strategic company-intelligence output.

        Unlike recon (all infrastructure) and distillr (all academic), primr
        is genuinely multi-category: it folds a recon pre-flight (infrastructure
        facts) into AI-synthesized strategic analysis (positioning, hiring
        signals, initiatives). This parser emits findings across BOTH
        categories with category-appropriate confidence:
        - recon_summary -> infrastructure (factual, higher confidence)
        - hiring_signals / initiatives / positioning -> strategic (synthesized)

        The report/strategy artifact paths are carried as provenance. Cost and
        duration are surfaced in raw_data, not absorbed as beliefs.

        Falls back to a single strategic summary finding for unrecognised
        shapes (e.g. estimate_run / check_jobs metadata).
        """
        findings: list[AbsorbedFinding] = []
        if not isinstance(payload, dict):
            return findings

        raw = payload.get("result", payload) if "result" in payload else payload
        if not isinstance(raw, dict):
            return findings
        data: dict[str, Any] = raw
        company = company or str(data.get("company") or data.get("domain") or "").strip()

        # Headline: the strategic brief itself, citing its artifact for provenance.
        report = data.get("report_path") or data.get("strategy_path")
        if report or data.get("sections") or data.get("mode"):
            label = f" for {company}" if company else ""
            findings.append(
                AbsorbedFinding(
                    text=f"Strategic brief{label} ({data.get('sections') or '?'} sections, "
                    f"{data.get('citations') or '?'} citations)" + (f"; report at {report}" if report else ""),
                    category="strategic",
                    confidence=0.72,
                    source_type="scrape",
                    source_tool=tool,
                    raw_data={
                        "company": company,
                        "report_path": data.get("report_path"),
                        "strategy_path": data.get("strategy_path"),
                        "cost": data.get("cost"),
                        "duration_minutes": data.get("duration_minutes"),
                    },
                )
            )

        # Infrastructure facts from the embedded recon pre-flight.
        recon_summary = data.get("recon_summary")
        if isinstance(recon_summary, dict) and recon_summary:
            provider = recon_summary.get("provider")
            svc_count = recon_summary.get("services_count")
            parts = []
            if provider:
                parts.append(f"provider={provider}")
            if svc_count is not None:
                parts.append(f"services={svc_count}")
            findings.append(
                AbsorbedFinding(
                    text=f"Infrastructure (recon pre-flight){f' for {company}' if company else ''}: "
                    + (", ".join(parts) or "present"),
                    category="infrastructure",
                    confidence=0.82,
                    source_type="DNS",
                    source_tool=tool,
                    raw_data={"company": company, "recon_summary": recon_summary},
                )
            )

        # Hiring signals -> strategic.
        hiring = data.get("hiring_signals")
        if isinstance(hiring, dict) and hiring:
            total = hiring.get("total_roles")
            ml = hiring.get("ml_roles")
            inits = hiring.get("top_initiatives") or []
            roles = total if total is not None else "?"
            text = f"Hiring signals{f' for {company}' if company else ''}: {roles} roles"
            if ml is not None:
                text += f", {ml} ML"
            if isinstance(inits, list) and inits:
                text += "; initiatives: " + ", ".join(str(i) for i in inits[:5])
            findings.append(
                AbsorbedFinding(
                    text=text,
                    category="strategic",
                    confidence=0.70,
                    source_type="scrape",
                    source_tool=tool,
                    raw_data={"company": company, "hiring_signals": hiring},
                )
            )

        # Strategic initiatives / key findings -> strategic (first non-empty list).
        for key in ("strategic_initiatives", "initiatives", "key_findings", "insights", "findings"):
            entries = data.get(key)
            if not isinstance(entries, list) or not entries:
                continue
            for entry in entries[:10]:
                if not entry:
                    continue
                text = _finding_text(entry, "text", "title")
                findings.append(
                    AbsorbedFinding(
                        text=str(text)[:300],
                        category="strategic",
                        confidence=0.68,
                        source_type="scrape",
                        source_tool=tool,
                        raw_data={"company": company, "entry": entry},
                    )
                )
            break

        # Fallback: real data but no recognised structure (estimate/job metadata).
        if not findings and data:
            summary = data.get("summary") or str(list(data.keys())[:6])
            findings.append(
                AbsorbedFinding(
                    text=f"Primr data for {company or 'company'}: {summary}"[:220],
                    category="strategic",
                    confidence=0.60,
                    source_type="scrape",
                    source_tool=tool,
                    raw_data=data,
                )
            )

        return findings
