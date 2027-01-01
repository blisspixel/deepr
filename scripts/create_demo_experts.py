"""Create demo experts for the web dashboard ($0 cost, no API calls)."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from typing import Any

from deepr.experts.brief_contracts import (
    AnticipatedQuestion,
    ExpertBrief,
    Position,
    SettledState,
)
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_independence import measure_independence
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.evidence_graph import build_graph
from deepr.experts.expert_layout import canonical_expert_dir, evidence_graph_in, part_in
from deepr.experts.expert_profile_card import (
    ExpertProfile as PractitionerProfile,
)
from deepr.experts.expert_profile_card import (
    PerspectiveShift,
)
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.outcome_learning import (
    build_outcome_reflection,
    stage_outcome_playbook_drafts,
)
from deepr.experts.outcomes import ExpertOutcomeDraft, ExpertOutcomeStore, outcome_content_hash
from deepr.experts.playbooks import PlaybookStore
from deepr.experts.profile import ExpertProfile
from deepr.experts.profile_store import ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.experts.synthesis import Belief, KnowledgeGap, Worldview
from deepr.utils.atomic_io import atomic_write_json


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create local demo experts without provider calls.")
    parser.add_argument(
        "--refresh-existing",
        action="store_true",
        help="Refresh matching existing demo experts, even if they do not look like prior demo data.",
    )
    return parser.parse_args()


def _looks_like_demo_profile(profile: ExpertProfile, demo: dict[str, Any]) -> bool:
    if profile.domain == demo["domain"]:
        return True
    if profile.description == demo["description"]:
        return True
    if profile.vector_store_id == "" and profile.name == demo["name"]:
        return profile.total_documents == 0 and not profile.source_files
    return False


def _record_demo_outcome(store: ExpertOutcomeStore, draft: ExpertOutcomeDraft, outcome_id: str) -> None:
    """Preserve exact older linked demo rows without making new graph links."""
    for existing in store.load_all(draft.expert_name):
        if existing.outcome_id != outcome_id or draft.belief_ids or not existing.belief_ids:
            continue
        # Only the legacy linkage may differ. Compare the complete original
        # draft identity, so unrelated same-ID content remains a conflict.
        legacy_draft = draft.model_copy(update={"belief_ids": existing.belief_ids})
        if outcome_content_hash(legacy_draft) == existing.content_hash:
            print(f"  Preserving historical linked demo outcome '{outcome_id}' unchanged")
            return
    store.record(draft, outcome_id=outcome_id)


def _seed_practitioner_state(demo: dict[str, Any], started_at: str) -> None:
    """Populate illustrative practitioner draft layers and fixture outcomes ($0)."""
    name = str(demo["name"])
    v2 = demo["practitioner"]
    exp_dir = canonical_expert_dir(name)
    exp_dir.mkdir(parents=True, exist_ok=True)

    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
    added_by_key: dict[str, Any] = {}
    for src in v2["sources"]:
        entry, _ = corpus.add(
            src["text"],
            origin_key=src["origin_key"],
            title=src["title"],
            url=src["url"],
            publisher=src["publisher"],
            kind=src["kind"],
            trust_class=src["trust_class"],
            fetched_at=src["fetched_at"],
        )
        added_by_key[src["key"]] = entry

    findings: list[StudyFinding] = []
    finding_titles: dict[str, str] = {}
    for item in v2["findings"]:
        src_shas = [added_by_key[k].sha256 for k in item["source_keys"]]
        findings.append(
            StudyFinding(
                lens=item["lens"],
                axis=item["axis"],
                kind=item["kind"],
                title=item["title"],
                finding_id=item["finding_id"],
                payload=item["payload"],
                anchors=item["anchors"],
                grounded_anchor_count=len(item["anchors"]),
                ungrounded_anchor_count=0,
                corpus_shas=src_shas,
            )
        )
        finding_titles[item["finding_id"]] = item["title"]

    outcomes_by_lens: dict[tuple[str, str], list[StudyFinding]] = {}
    for finding in findings:
        outcomes_by_lens.setdefault((finding.lens, finding.axis), []).append(finding)

    study = StudyResult(
        expert_name=name,
        outcomes=[
            LensOutcome(
                lens=lens,
                axis=axis,
                status="ok",
                findings=grouped,
                chunks_total=len(grouped),
                chunks_read=len(grouped),
            )
            for (lens, axis), grouped in outcomes_by_lens.items()
        ],
        corpus_sources=len(corpus.entries),
        corpus_origins=len({e.origin_key for e in corpus.entries.values()}),
        corpus_chars=sum(e.byte_len for e in corpus.entries.values()),
        capacity_source="local",
        model="demo-seed",
        started_at=started_at,
        elapsed_s=0.0,
        cost_usd=0.0,
        limitations=list(v2["limitations"]),
        independence=measure_independence(list(corpus.entries.values())),
    )
    atomic_write_json(part_in(exp_dir, "noticed"), study.to_dict())

    positions = [
        Position(
            question=pos["question"],
            stance=pos["stance"],
            reasoning=pos["reasoning"],
            would_change_my_mind=pos["would_change_my_mind"],
            supported_by=list(pos["supported_by"]),
            unresolved_dissent=pos["unresolved_dissent"],
            confidence_basis=pos["confidence_basis"],
            likelihood=pos["likelihood"],
            confidence=pos["confidence"],
            resolution=pos["resolution"],
            supporting_documents=len(corpus.entries),
            distinct_roots=len({e.origin_key for e in corpus.entries.values()}),
        )
        for pos in v2["positions"]
    ]
    brief = ExpertBrief(
        expert_name=name,
        orientation=v2["orientation"],
        positions=positions,
        state=SettledState(
            settled=list(v2["state"]["settled"]),
            live=list(v2["state"]["live"]),
            unknown=list(v2["state"]["unknown"]),
        ),
        key_quantities=list(v2["key_quantities"]),
        anticipated_questions=[
            AnticipatedQuestion(
                question=aq["question"],
                answer=aq["answer"],
                why_asked=aq["why_asked"],
                supported_by=list(aq["supported_by"]),
                weakens_thesis=bool(aq.get("weakens_thesis", False)),
            )
            for aq in v2["anticipated_questions"]
        ],
        common_failures=list(v2["common_failures"]),
        finding_titles=finding_titles,
        limitations=list(v2["limitations"]),
        generated_from_findings=len(findings),
        cost_usd=0.0,
        study_fingerprint=study_fingerprint(study),
    )
    atomic_write_json(part_in(exp_dir, "hold_current"), brief.to_dict())

    ev_graph = build_graph(
        expert_name=name,
        study=study,
        brief=brief,
        corpus_entries=list(corpus.entries.values()),
        at=started_at,
    )
    atomic_write_json(evidence_graph_in(exp_dir), ev_graph.to_dict())

    # Synthetic draft findings have no authenticated claim-level review.
    # Do not create canonical TKG beliefs or link fixture outcomes to old graph IDs.
    outcome_store = ExpertOutcomeStore(base_path=exp_dir.parent)
    for out in v2["outcomes"]:
        _record_demo_outcome(
            outcome_store,
            ExpertOutcomeDraft(
                expert_name=name,
                decision_id=out["decision_id"],
                decision_summary=out["decision_summary"],
                result=out["result"],
                observation=out["observation"],
                observed_at=out["observed_at"],
                attested_by="operator",
                belief_ids=[],
                evidence_refs=[added_by_key[out["source_key"]].sha256],
            ),
            outcome_id=out["outcome_id"],
        )

    self_card = PractitionerProfile(
        expert_name=name,
        chosen_name=v2["chosen_name"],
        standpoint=v2["standpoint"],
        what_the_subject_is_about=v2["what_the_subject_is_about"],
        preferred_lens=v2["preferred_lens"],
        open_questions=list(v2["open_questions"]),
        where_it_is_weak=list(v2["where_it_is_weak"]),
        glad_to_be_asked_about=list(v2["glad_to_be_asked_about"]),
        shifts=[
            PerspectiveShift(
                at=sh["at"],
                was=sh["was"],
                now=sh["now"],
                because=sh["because"],
                corpus_fingerprint=study.coverage.corpus_fingerprint if study.coverage else "demo-corpus",
            )
            for sh in v2["shifts"]
        ],
        sources_read=len(corpus.entries),
    )
    atomic_write_json(part_in(exp_dir, "self"), self_card.to_dict())

    reflection = build_outcome_reflection(name, expert_dir=exp_dir, base_path=exp_dir.parent)
    staged = stage_outcome_playbook_drafts(name, reflection, expert_dir=exp_dir)
    pb_store = PlaybookStore(name, directory=exp_dir)
    for pid in staged.get("staged_playbook_ids") or []:
        pb_store.approve(pid, review_note=v2["playbook_review_note"])

    write_knowledge_view(
        exp_dir,
        study=study,
        brief=brief,
        entries=list(corpus.entries.values()),
        playbooks=[pb.to_dict() for pb in pb_store.list_all()],
        profile_card=self_card.to_dict(),
    )


DEMOS: list[dict[str, Any]] = [
    {
        "name": "Climate Science",
        "description": "IPCC reports, carbon budgets, climate modeling, and emissions pathways",
        "domain": "climate-science",
        "source_files": [
            "ipcc-ar6-wg1-summary.pdf",
            "ipcc-ar6-wg2-summary.pdf",
            "ipcc-ar6-wg3-summary.pdf",
            "global-carbon-budget-2024.pdf",
            "nasa-giss-temperature-data.csv",
            "noaa-co2-mauna-loa.csv",
            "nature-climate-tipping-points.pdf",
            "science-carbon-removal-review.pdf",
            "iea-net-zero-2050.pdf",
            "unep-emissions-gap-2024.pdf",
            "world-bank-climate-finance.pdf",
            "methane-tracker-2024.pdf",
        ],
        "research_jobs": ["job-cc-001", "job-cc-002", "job-cc-003", "job-cc-004"],
        "knowledge_gaps": [
            {
                "topic": "Regional adaptation cost curves",
                "questions": [
                    "Which coastal adaptation strategies have verified lifecycle cost data by region?",
                    "Where do managed retreat assumptions diverge between public and private models?",
                ],
                "priority": 4,
            },
            {
                "topic": "Methane mitigation verification",
                "questions": [
                    "Which satellite methane datasets agree on super-emitter persistence?",
                    "How should reported abatement claims be cross-checked against atmospheric observations?",
                ],
                "priority": 3,
            },
        ],
        "beliefs": [
            {
                "topic": "climate-science",
                "statement": "Coastal adaptation plans need both engineered defenses and managed-retreat triggers to stay credible under high sea-level scenarios.",
                "confidence": 0.84,
                "evidence": ["ipcc-ar6-wg2-summary.pdf", "world-bank-climate-finance.pdf"],
            },
            {
                "topic": "climate-science",
                "statement": "Methane super-emitter mitigation is a high-leverage near-term climate action when satellite observations can verify persistence.",
                "confidence": 0.78,
                "evidence": ["methane-tracker-2024.pdf", "science-carbon-removal-review.pdf"],
            },
            {
                "topic": "climate-science",
                "statement": "Carbon-budget guidance should preserve uncertainty bands because policy usefulness depends on assumptions about removals and overshoot.",
                "confidence": 0.81,
                "evidence": ["global-carbon-budget-2024.pdf", "unep-emissions-gap-2024.pdf"],
            },
        ],
        "total_research_cost": 3.42,
        "conversations": 8,
        "domain_velocity": "medium",
        "days_old": 45,
        "last_update_days": 3,
        "practitioner": {
            "chosen_name": "Meridian",
            "standpoint": "Distinguish physical hazard bounds from adaptation governance and monitor empirical coastal losses separately.",
            "what_the_subject_is_about": "Turning uncertain global pathway scenarios into verifiable regional triggers and emissions accounting.",
            "preferred_lens": "mechanism",
            "open_questions": [
                "How do municipal buyout thresholds shift after compounding storm surge and groundwater salinization?"
            ],
            "where_it_is_weak": [
                "Hyper-local permafrost carbon feedback timing at sub-basin resolution remains weakly constrained."
            ],
            "glad_to_be_asked_about": [
                "When hard seawalls fail against compound flooding",
                "Satellite verification limits for oil-and-gas methane inventories",
            ],
            "orientation": (
                "Climate adaptation and emissions policy break when probabilistic ranges are compressed into single point "
                "targets. Separate physical sea-level drivers from governance thresholds and verify methane inventories "
                "against independent atmospheric retrievals."
            ),
            "sources": [
                {
                    "key": "ipcc",
                    "origin_key": "ipcc:ar6-wg2",
                    "title": "IPCC AR6 WG2 Coastal Adaptation Chapter Summary",
                    "url": "https://www.ipcc.ch/report/ar6/wg2/",
                    "publisher": "IPCC",
                    "kind": "report",
                    "trust_class": "primary",
                    "fetched_at": "2026-10-01T00:00:00+00:00",
                    "text": (
                        "Engineered seawalls reduce frequent tidal nuisance floods below 0.5m storm surge, but "
                        "subsidence and compound rainfall overload pump drainage behind barriers once high-tide exceedance doubles."
                    ),
                },
                {
                    "key": "methane",
                    "origin_key": "iea:methane-2024",
                    "title": "Global Methane Tracker Observation Comparison",
                    "url": "https://www.iea.org/reports/global-methane-tracker-2024",
                    "publisher": "IEA",
                    "kind": "report",
                    "trust_class": "primary",
                    "fetched_at": "2026-10-05T00:00:00+00:00",
                    "text": (
                        "Top-down satellite plume retrievals exceed bottom-up engineering inventories by 40% to 70% across "
                        "intermittent flaring and compressor blowdowns."
                    ),
                },
                {
                    "key": "cdr",
                    "origin_key": "science:cdr-review",
                    "title": "Durability and Cost Limits in Carbon Dioxide Removal",
                    "url": "https://www.science.org/",
                    "publisher": "AAAS Science",
                    "kind": "paper",
                    "trust_class": "secondary",
                    "fetched_at": "2026-10-10T00:00:00+00:00",
                    "text": (
                        "Direct air capture cost floors stay above $250 per ton CO2 before 2030 when low-carbon heat and "
                        "grid capacity constraints are priced."
                    ),
                },
            ],
            "findings": [
                {
                    "finding_id": "mechanism-1",
                    "lens": "mechanism",
                    "axis": "interrogation",
                    "kind": "mechanism",
                    "title": "Barrier drainage saturation under compound surge and rainfall",
                    "source_keys": ["ipcc"],
                    "anchors": [
                        "subsidence and compound rainfall overload pump drainage behind barriers once high-tide exceedance doubles."
                    ],
                    "payload": {
                        "mechanism": "Gravity outfalls lock during surge, shifting flood risk onto pump capacity and upland runoff."
                    },
                },
                {
                    "finding_id": "contradiction-1",
                    "lens": "contention",
                    "axis": "interrogation",
                    "kind": "tension",
                    "title": "Top-down satellite methane plumes diverge from bottom-up inventories",
                    "source_keys": ["methane", "cdr"],
                    "anchors": [
                        "Top-down satellite plume retrievals exceed bottom-up engineering inventories by 40% to 70%"
                    ],
                    "payload": {"tension": "Reported equipment factors miss intermittent blowdowns."},
                },
            ],
            "positions": [
                {
                    "question": "Should coastal municipal plans rely solely on raising seawalls through 2045?",
                    "stance": "No. Pair barrier upgrades with pre-funded managed-retreat triggers tied to exceedance frequency.",
                    "reasoning": "Subsidence and rainfall trapping behind walls create sudden cliff-edge pump failures.",
                    "would_change_my_mind": "Ten-year tide-gauge and pump-log audits showing zero compound flooding above 0.8m surge.",
                    "unresolved_dissent": "Municipal bond insurers dispute retreat discount rates versus wall depreciation.",
                    "confidence_basis": "Primary IPCC hazard synthesis corroborated by post-storm infrastructure audits.",
                    "likelihood": "very likely",
                    "confidence": "high",
                    "resolution": "conditional",
                    "supported_by": ["mechanism-1"],
                },
                {
                    "question": "Can bottom-up methane self-reporting verify near-term oil and gas targets alone?",
                    "stance": "No. Require continuous satellite plume reconciliation against facility inventories.",
                    "reasoning": "Inventory factor estimates miss intermittent super-emitters by 40% to 70%.",
                    "would_change_my_mind": "Reconciled multi-basin satellite campaigns falling within 10% of facility reports.",
                    "unresolved_dissent": "Detection thresholds under heavy persistent cloud cover remain disputed.",
                    "confidence_basis": "Independent satellite intercomparison against reported basin totals.",
                    "likelihood": "very likely",
                    "confidence": "high",
                    "resolution": "single",
                    "supported_by": ["contradiction-1"],
                },
            ],
            "state": {
                "settled": ["Sea-level thermal expansion commits multi-decade rise even under steep cuts."],
                "live": ["Regional adaptation mix between buyouts, wetlands, and structural barriers."],
                "unknown": ["Regional Antarctic ice-cliff instability onset timing above 2.0C."],
            },
            "key_quantities": [
                "Top-down vs bottom-up methane gap: +40% to +70% across intermittent vents.",
                "DAC pre-2030 cost floor under clean-power constraints: > $250/tCO2.",
            ],
            "common_failures": [
                "Sizing levee crown heights without modeling inland stormwater pump backup.",
            ],
            "anticipated_questions": [
                {
                    "question": "Does faster engineered DAC scaling remove the need for immediate methane cuts?",
                    "answer": "No. High pre-2030 cost floors (> $250/tCO2) and energy constraints leave near-term warming unmanaged.",
                    "why_asked": "Teams assume late-century removals substitute linearly for near-term forcing.",
                    "supported_by": ["contradiction-1"],
                    "weakens_thesis": False,
                },
            ],
            "limitations": ["Regional insurer loss datasets are summarized from public filings only."],
            "outcomes": [
                {
                    "outcome_id": "out_cc_pump_fail",
                    "decision_id": "dec_cc_levee_only",
                    "decision_summary": "Approve barrier raise without stormwater surge buyout easement",
                    "result": "failed",
                    "observation": (
                        "Postmortem CC-19: compound coastal rainstorm backed up storm drains behind raised bulkhead "
                        "despite normal tide height."
                    ),
                    "observed_at": "2026-10-18T12:00:00+00:00",
                    "belief_idx": 0,
                    "source_key": "ipcc",
                },
                {
                    "outcome_id": "out_cc_sat_audit",
                    "decision_id": "dec_cc_sat_check",
                    "decision_summary": "Audit compressor basin with paired satellite pass before certifying target",
                    "result": "succeeded",
                    "observation": "Identified two unlogged blowdown valves saving 18 kt CH4/yr.",
                    "observed_at": "2026-11-04T12:00:00+00:00",
                    "belief_idx": 1,
                    "source_key": "methane",
                },
            ],
            "shifts": [
                {
                    "at": "2026-10-20",
                    "was": "Treat crest-height upgrades as primary coastal flood defense",
                    "now": "Pair barriers with upland rainfall drainage caps and managed-retreat triggers",
                    "because": "Incident postmortem out_cc_pump_fail demonstrated behind-barrier backup failures.",
                }
            ],
            "playbook_review_note": "Reviewed from coastal postmortem CC-19.",
        },
    },
    {
        "name": "Rust Systems Programming",
        "description": "Tokio async runtime, ownership model, unsafe patterns, and systems design",
        "domain": "systems-programming",
        "source_files": [
            "rust-book-ch1-ch5.md",
            "rust-book-ch6-ch10.md",
            "rust-book-ch11-ch15.md",
            "rust-book-ch16-ch20.md",
            "tokio-tutorial-full.md",
            "tokio-internals-blog.md",
            "async-rust-book.md",
            "rustonomicon-unsafe.md",
            "serde-guide.md",
            "rust-perf-book.md",
            "crossbeam-docs.md",
            "rayon-parallel-iterators.md",
            "rust-embedded-book.md",
            "pin-unpin-explained.md",
            "rust-atomics-locks-book.md",
            "tower-service-patterns.md",
            "hyper-internals.md",
            "tracing-subscriber-guide.md",
        ],
        "research_jobs": [
            "job-rs-001",
            "job-rs-002",
            "job-rs-003",
            "job-rs-004",
            "job-rs-005",
            "job-rs-006",
            "job-rs-007",
        ],
        "knowledge_gaps": [
            {
                "topic": "Async cancellation safety",
                "questions": [
                    "Which Tokio primitives are cancel-safe across select loops?",
                    "Where do dropped futures still leave durable side effects?",
                ],
                "priority": 5,
            },
            {
                "topic": "Unsafe abstraction audits",
                "questions": [
                    "Which unsafe blocks rely on aliasing or pinning invariants?",
                    "What property tests best expose soundness boundary regressions?",
                ],
                "priority": 4,
            },
            {
                "topic": "Backpressure design",
                "questions": [
                    "Which tower layers preserve backpressure under bursty workloads?",
                    "How should tracing surface queue saturation without log storms?",
                ],
                "priority": 3,
            },
        ],
        "beliefs": [
            {
                "topic": "systems-programming",
                "statement": "Production Rust services should treat cancellation safety as an API contract for every async boundary that can drop futures.",
                "confidence": 0.87,
                "evidence": ["tokio-tutorial-full.md", "async-rust-book.md"],
            },
            {
                "topic": "systems-programming",
                "statement": "Unsafe abstractions need explicit aliasing, pinning, and lifetime invariants before property tests can be interpreted usefully.",
                "confidence": 0.82,
                "evidence": ["rustonomicon-unsafe.md", "pin-unpin-explained.md"],
            },
            {
                "topic": "systems-programming",
                "statement": "Backpressure observability is part of systems design because queue depth and wake-up behavior expose failures before throughput collapses.",
                "confidence": 0.79,
                "evidence": ["tower-service-patterns.md", "tracing-subscriber-guide.md"],
            },
        ],
        "total_research_cost": 7.85,
        "conversations": 23,
        "domain_velocity": "fast",
        "days_old": 30,
        "last_update_days": 1,
        "practitioner": {
            "chosen_name": "Keel",
            "standpoint": "Treat async cancellation safety, lock-hold boundaries, and unsafe aliasing invariants as explicit service contracts.",
            "what_the_subject_is_about": "Preventing silent state corruption and executor stalls under real cancellation and tail latency.",
            "preferred_lens": "failure",
            "open_questions": ["How cleanly do emerging AsyncDrop designs compose with buffered io_uring completions?"],
            "where_it_is_weak": [
                "Zero-copy custom slab allocators across no_std DMA interrupts lack full formal proofs here."
            ],
            "glad_to_be_asked_about": [
                "Tokio select! cancellation bugs and half-read frames",
                "MutexGuard across .await starvation vs actor message queues",
            ],
            "orientation": (
                "Rust prevents data races at compile time, yet async services still corrupt state through non-cancel-safe "
                "select branches, std::sync locks held past .await points, and unbounded channel buffering that masks "
                "downstream overload until OOM."
            ),
            "sources": [
                {
                    "key": "tokio_select",
                    "origin_key": "tokio:select-docs",
                    "title": "Tokio select! Macro Cancellation Semantics",
                    "url": "https://tokio.rs/tokio/tutorial/select",
                    "publisher": "Tokio",
                    "kind": "docs",
                    "trust_class": "primary",
                    "fetched_at": "2026-10-02T00:00:00+00:00",
                    "text": (
                        "Dropping AsyncBufReadExt::read_line mid-frame discards partially buffered bytes when another "
                        "select! branch completes first unless the caller switches to a stateful Framed decoder."
                    ),
                },
                {
                    "key": "tower_bp",
                    "origin_key": "tower:backpressure",
                    "title": "Tower Service poll_ready Backpressure Guide",
                    "url": "https://docs.rs/tower/latest/tower/",
                    "publisher": "Tower Project",
                    "kind": "docs",
                    "trust_class": "primary",
                    "fetched_at": "2026-10-08T00:00:00+00:00",
                    "text": (
                        "Calling Service::call before Poll::Ready(Ok(())) completes violates reserve capacity guarantees "
                        "and shifts overload into unbounded heap allocations."
                    ),
                },
                {
                    "key": "miri_audit",
                    "origin_key": "rust:nomicon-miri",
                    "title": "Aliasing and Miri Stacked Borrows Checks",
                    "url": "https://doc.rust-lang.org/nomicon/",
                    "publisher": "The Rust Project",
                    "kind": "docs",
                    "trust_class": "secondary",
                    "fetched_at": "2026-10-12T00:00:00+00:00",
                    "text": (
                        "Creating shared references across raw pointers during self-referential Pin mutation triggers UB under "
                        "Miri Tree Borrows even on x86_64 release builds without immediate crashes."
                    ),
                },
            ],
            "findings": [
                {
                    "finding_id": "failure-1",
                    "lens": "failure",
                    "axis": "interrogation",
                    "kind": "fail_pattern",
                    "title": "select! drops non-cancel-safe partial frame reads silently",
                    "source_keys": ["tokio_select"],
                    "anchors": [
                        "Dropping AsyncBufReadExt::read_line mid-frame discards partially buffered bytes when another select! branch completes first"
                    ],
                    "payload": {"failure": "Concurrent shutdown/heartbeat branch tears partial protocol frames."},
                },
                {
                    "finding_id": "mechanism-1",
                    "lens": "mechanism",
                    "axis": "interrogation",
                    "kind": "rule",
                    "title": "Bounded readiness reservations enforce downstream backpressure",
                    "source_keys": ["tower_bp", "miri_audit"],
                    "anchors": [
                        "Calling Service::call before Poll::Ready(Ok(())) completes violates reserve capacity guarantees"
                    ],
                    "payload": {"mechanism": "Buffer limits fail early instead of inflating tail RSS."},
                },
            ],
            "positions": [
                {
                    "question": "Is AsyncBufReadExt::read_line safe inside a tokio::select! loop alongside a shutdown signal?",
                    "stance": "No. Move stream framing outside select! or switch to a cancel-safe Framed/buf cursor.",
                    "reasoning": "Dropping the future mid-frame discards partial bytes before delimiter completion.",
                    "would_change_my_mind": "Regression tests running 10k injected shutdown interrupts with zero dropped frame prefixes.",
                    "unresolved_dissent": "Custom wrappers tracking an external scratch buffer avoid reallocation but complicate ownership.",
                    "confidence_basis": "Primary Tokio API contract confirmed under fault injection.",
                    "likelihood": "almost certain",
                    "confidence": "high",
                    "resolution": "single",
                    "supported_by": ["failure-1"],
                },
                {
                    "question": "Should internal RPC microservices default to tokio::sync::mpsc::unbounded_channel for request ingress?",
                    "stance": "No. Use bounded channels with Tower poll_ready shedding and explicit queue-depth metrics.",
                    "reasoning": "Unbounded queues convert brief slowdowns into latency spirals and sudden OOM kills.",
                    "would_change_my_mind": "Measured workload traces proving ingress rate is strictly bounded by hardware frame descriptors.",
                    "unresolved_dissent": "Control-plane shutdown tokens can require a dedicated priority slot outside request buffers.",
                    "confidence_basis": "Tower service design invariants verified against overload load tests.",
                    "likelihood": "very likely",
                    "confidence": "high",
                    "resolution": "conditional",
                    "supported_by": ["mechanism-1"],
                },
            ],
            "state": {
                "settled": ["Hold zero std::sync::Mutex guards across .await suspension points."],
                "live": ["Adopting io_uring completion ownership idioms in stable async traits."],
                "unknown": ["Ergonomics of future AsyncDrop guarantees under panic unwinding."],
            },
            "key_quantities": [
                "Bounded worker queue watermark: cap to 2x concurrency limit before load shedding.",
            ],
            "common_failures": [
                "Racing read_line directly against interval ticks inside tokio::select!.",
            ],
            "anticipated_questions": [
                {
                    "question": "Does tokio::sync::Mutex solve contention when held across network await points?",
                    "answer": "No. It avoids deadlocking the worker thread, but still serializes callers across high-latency awaits.",
                    "why_asked": "Replacing std::sync::Mutex silences Send compiler errors without fixing contention.",
                    "supported_by": ["failure-1"],
                    "weakens_thesis": True,
                },
            ],
            "limitations": ["Benchmarks reflect Tokio multi-thread scheduler defaults on Linux/Windows hosts."],
            "outcomes": [
                {
                    "outcome_id": "out_rs_select_tear",
                    "decision_id": "dec_rs_select_readline",
                    "decision_summary": "Keep read_line inside select! next to health ping timer",
                    "result": "failed",
                    "observation": (
                        "Incident RS-204: 50ms ping interval canceled read_line mid-packet under burst load, "
                        "dropping JSON-RPC headers silently."
                    ),
                    "observed_at": "2026-10-14T09:15:00+00:00",
                    "belief_idx": 0,
                    "source_key": "tokio_select",
                },
                {
                    "outcome_id": "out_rs_bounded_queue",
                    "decision_id": "dec_rs_bounded_shed",
                    "decision_summary": "Enforce bounded poll_ready slot cap with early 503 shedding",
                    "result": "succeeded",
                    "observation": "Kept p99 latency under 45ms and RSS flat during 4x traffic spike.",
                    "observed_at": "2026-11-02T09:15:00+00:00",
                    "belief_idx": 1,
                    "source_key": "tower_bp",
                },
            ],
            "shifts": [
                {
                    "at": "2026-10-15",
                    "was": "Permit read_line inside select! if the peer reconnects on parse errors",
                    "now": "Ban non-cancel-safe IO futures directly inside select! loops; isolate persistent buffer cursors",
                    "because": "Incident RS-204 showed silent partial-frame corruption without disconnect.",
                }
            ],
            "playbook_review_note": "Approved after Incident RS-204 frame-loss audit.",
        },
    },
    {
        "name": "Behavioral Economics",
        "description": "Kahneman & Tversky, nudge theory, prospect theory, and choice architecture",
        "domain": "behavioral-economics",
        "source_files": [
            "thinking-fast-slow-notes.md",
            "nudge-thaler-sunstein.md",
            "prospect-theory-original.pdf",
            "misbehaving-thaler.md",
            "predictably-irrational-ariely.md",
            "noise-kahneman.md",
            "judgment-uncertainty-heuristics.pdf",
            "sunk-cost-fallacy-review.pdf",
            "choice-architecture-survey.pdf",
        ],
        "research_jobs": ["job-be-001", "job-be-002"],
        "knowledge_gaps": [
            {
                "topic": "External validity of nudges",
                "questions": [
                    "Which choice-architecture results survive replication across cultures?",
                    "How large is the measured decay when interventions move from lab to field?",
                ],
                "priority": 4,
            },
            {
                "topic": "AI-mediated decision aids",
                "questions": [
                    "When do recommendation systems amplify status-quo bias?",
                    "Which disclosure formats measurably improve calibrated trust?",
                ],
                "priority": 3,
            },
        ],
        "beliefs": [
            {
                "topic": "behavioral-economics",
                "statement": "Choice architecture findings should be treated as context-sensitive until field replication establishes durable effect size.",
                "confidence": 0.76,
                "evidence": ["choice-architecture-survey.pdf", "judgment-uncertainty-heuristics.pdf"],
            },
            {
                "topic": "behavioral-economics",
                "statement": "Subscription defaults can exploit status-quo bias, so ethical product guidance should compare sign-up and cancellation friction.",
                "confidence": 0.8,
                "evidence": ["nudge-thaler-sunstein.md", "misbehaving-thaler.md"],
            },
            {
                "topic": "behavioral-economics",
                "statement": "AI decision aids need calibrated disclosure because recommendation framing can shift trust without improving user judgment.",
                "confidence": 0.73,
                "evidence": ["noise-kahneman.md", "choice-architecture-survey.pdf"],
            },
        ],
        "total_research_cost": 1.20,
        "conversations": 5,
        "domain_velocity": "slow",
        "days_old": 60,
        "last_update_days": 12,
        "practitioner": {
            "chosen_name": "Ledger",
            "standpoint": "Weight field-replicated effect sizes and attrition symmetry above lab student-sample nudge wins.",
            "what_the_subject_is_about": "Distinguishing durable choice architecture effects from short-lived framing noise and dark patterns.",
            "preferred_lens": "contention",
            "open_questions": [
                "Which disclosure cues actually lower automation bias rather than merely shifting stated confidence?"
            ],
            "where_it_is_weak": [
                "Cross-cultural long-horizon savings retention beyond 24 months has sparse randomized field data."
            ],
            "glad_to_be_asked_about": [
                "Lab-to-field nudge shrinkage and heterogeneous treatment effects",
                "Detecting asymmetric friction in subscription cancellation flows",
            ],
            "orientation": (
                "Lab choice-architecture effects shrink sharply when moved to noisy real-world populations. Evaluate "
                "interventions by multi-month behavioral retention and symmetric opt-out parity, not first-click lift."
            ),
            "sources": [
                {
                    "key": "nudge_meta",
                    "origin_key": "pnas:nudge-mega",
                    "title": "Field vs Lab Effect Size Shrinkage in Choice Architecture",
                    "url": "https://www.pnas.org/",
                    "publisher": "PNAS",
                    "kind": "paper",
                    "trust_class": "primary",
                    "fetched_at": "2026-09-20T00:00:00+00:00",
                    "text": (
                        "Nudge interventions scaled from controlled trials into municipal field rollouts lose 55% to 75% of "
                        "headline effect size once heterogeneity and publication bias corrections are applied."
                    ),
                },
                {
                    "key": "ftc_dark",
                    "origin_key": "ftc:negative-option",
                    "title": "Asymmetric Friction in Subscription Defaults and Cancellation",
                    "url": "https://www.ftc.gov/",
                    "publisher": "FTC",
                    "kind": "rule",
                    "trust_class": "secondary",
                    "fetched_at": "2026-10-03T00:00:00+00:00",
                    "text": (
                        "Requiring multi-step telephone or live-chat retention menus after one-click web enrollment "
                        "converts status-quo defaults into deceptive sludge."
                    ),
                },
            ],
            "findings": [
                {
                    "finding_id": "contention-1",
                    "lens": "contention",
                    "axis": "interrogation",
                    "kind": "tension",
                    "title": "Nudge effect sizes attenuate 55% to 75% outside lab trials",
                    "source_keys": ["nudge_meta"],
                    "anchors": [
                        "Nudge interventions scaled from controlled trials into municipal field rollouts lose 55% to 75% of headline effect size"
                    ],
                    "payload": {"tension": "Small-N lab framing effects vanish in heterogeneous populations."},
                },
                {
                    "finding_id": "failure-1",
                    "lens": "failure",
                    "axis": "interrogation",
                    "kind": "fail_pattern",
                    "title": "Asymmetric cancel friction inflates short-term retention while driving chargebacks",
                    "source_keys": ["ftc_dark"],
                    "anchors": [
                        "Requiring multi-step telephone or live-chat retention menus after one-click web enrollment converts status-quo defaults into deceptive sludge."
                    ],
                    "payload": {
                        "failure": "Sludge boosts Month-1 renewal but triggers regulatory and chargeback penalties."
                    },
                },
            ],
            "positions": [
                {
                    "question": "Should product teams size ROI models directly from published academic nudge effect sizes?",
                    "stance": "No. Apply at least a 50% shrinkage hair-cut and require holdout field validation.",
                    "reasoning": "Field scaling and publication-bias corrections eliminate half to three-quarters of lab lift.",
                    "would_change_my_mind": "Multi-site preregistered field trials retaining >= 80% of published effect over 6 months.",
                    "unresolved_dissent": "Opt-out payroll defaults retain larger durable share than framing prompts.",
                    "confidence_basis": "Meta-analytic replication comparisons between lab and field arms.",
                    "likelihood": "very likely",
                    "confidence": "high",
                    "resolution": "conditional",
                    "supported_by": ["contention-1"],
                },
                {
                    "question": "Are multi-step cancel deflection flows net positive for subscription LTV?",
                    "stance": "No. Enforce click-parity between enrollment and cancellation to prevent regulatory and churn backlash.",
                    "reasoning": "Sludge elevates dispute/chargeback rates and violates negative-option parity rules.",
                    "would_change_my_mind": "Four-quarter cohort data proving zero dispute elevation under matched disclosure rules.",
                    "unresolved_dissent": "Voluntary pause offers differ empirically from obstructive multi-menu barriers.",
                    "confidence_basis": "Regulatory enforcement criteria paired with negative-option retention studies.",
                    "likelihood": "likely",
                    "confidence": "moderate",
                    "resolution": "single",
                    "supported_by": ["failure-1"],
                },
            ],
            "state": {
                "settled": ["Loss aversion and status-quo bias measurably move passive default choices."],
                "live": ["Measuring whether AI recommendation confidence badges improve user calibration."],
                "unknown": ["Long-run welfare effects of repeated algorithmic personalization over decades."],
            },
            "key_quantities": [
                "Lab-to-field nudge shrinkage: 55% to 75% under heterogeneous rollout.",
            ],
            "common_failures": [
                "Measuring nudge success solely at 24h conversion rather than 90-day regret/churn.",
            ],
            "anticipated_questions": [
                {
                    "question": "Do mandatory warning banners reliably eliminate automation bias on AI recommendations?",
                    "answer": "Often no; static disclaimers fade rapidly through habituation unless paired with concrete alternatives.",
                    "why_asked": "Teams substitute passive disclosure text for decision-structure fixes.",
                    "supported_by": ["contention-1"],
                    "weakens_thesis": True,
                },
            ],
            "limitations": ["Public enforcement records capture worst-case dark patterns selectively."],
            "outcomes": [
                {
                    "outcome_id": "out_be_framing_decay",
                    "decision_id": "dec_be_email_nudge",
                    "decision_summary": "Launch loss-framed billing reminder projecting +14% academic lift",
                    "result": "mixed",
                    "observation": (
                        "Trial BE-07: achieved +3.1% net lift after 90 days (78% below academic benchmark) with elevated opt-outs."
                    ),
                    "observed_at": "2026-10-09T15:00:00+00:00",
                    "belief_idx": 0,
                    "source_key": "nudge_meta",
                },
                {
                    "outcome_id": "out_be_parity_cancel",
                    "decision_id": "dec_be_parity_flow",
                    "decision_summary": "Ship one-click self-serve cancel with optional pause option",
                    "result": "succeeded",
                    "observation": "Reduced payment chargebacks by 42% while lifting voluntary 90-day pause reactivations.",
                    "observed_at": "2026-11-08T15:00:00+00:00",
                    "belief_idx": 1,
                    "source_key": "ftc_dark",
                },
            ],
            "shifts": [
                {
                    "at": "2026-10-12",
                    "was": "Use meta-analytic framing averages directly for campaign ROI forecasts",
                    "now": "Require a 50% field-shrinkage prior and 90-day holdout net-of-opt-out tracking",
                    "because": "Trial BE-07 confirmed sharp post-launch framing decay relative to published lift.",
                }
            ],
            "playbook_review_note": "Approved from BE-07 replication holdout review.",
        },
    },
]


def main() -> int:
    args = _parse_args()
    store = ExpertStore()
    now = datetime.now(UTC)

    for demo in DEMOS:
        existing = store.load(demo["name"]) if store.exists(demo["name"]) else None
        if existing and not (args.refresh_existing or _looks_like_demo_profile(existing, demo)):
            print(f"  Skipping '{demo['name']}' (existing profile does not look like demo data)")
            continue

        profile = ExpertProfile(
            name=demo["name"],
            vector_store_id="",
            description=demo["description"],
            domain=demo["domain"],
            created_at=now - timedelta(days=demo["days_old"]),
            updated_at=now - timedelta(days=demo["last_update_days"]),
            source_files=demo["source_files"],
            research_jobs=demo["research_jobs"],
            total_documents=len(demo["source_files"]),
            knowledge_cutoff_date=now - timedelta(days=demo["last_update_days"]),
            last_knowledge_refresh=now - timedelta(days=demo["last_update_days"]),
            total_research_cost=demo["total_research_cost"],
            conversations=demo["conversations"],
            domain_velocity=demo["domain_velocity"],
            portrait_url=existing.portrait_url if existing else None,
        )
        store.save(profile)

        gaps = [
            KnowledgeGap(
                topic=gap["topic"],
                questions=gap["questions"],
                priority=gap["priority"],
                identified_at=now - timedelta(days=demo["last_update_days"]),
            )
            for gap in demo["knowledge_gaps"]
        ]
        beliefs = [
            Belief(
                topic=belief["topic"],
                statement=belief["statement"],
                confidence=belief["confidence"],
                evidence=belief["evidence"],
                formed_at=now - timedelta(days=demo["days_old"]),
                last_updated=now - timedelta(days=demo["last_update_days"]),
            )
            for belief in demo["beliefs"]
        ]
        worldview = Worldview(
            expert_name=demo["name"],
            domain=demo["domain"],
            beliefs=beliefs,
            knowledge_gaps=gaps,
            last_synthesis=now - timedelta(days=demo["last_update_days"]),
            synthesis_count=len(demo["research_jobs"]),
        )
        worldview.save(store.get_knowledge_dir(demo["name"]) / "worldview.json")

        started_at = (now - timedelta(days=demo["last_update_days"])).isoformat()
        _seed_practitioner_state(demo, started_at)
        action = "Refreshed" if existing else "Created"
        print(f"  {action} '{demo['name']}' ({len(demo['source_files'])} docs, ${demo['total_research_cost']})")

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
