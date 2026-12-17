"""Compare what the real context packer and a fresh reader actually see (#315)."""

from deepr.evals.correction_survival import _arm_packet, _materialize
from deepr.evals.correction_survival_cases import Case, FixtureFinding, FixturePosition, FixtureSource, World
from deepr.experts.corpus_store import content_hash

TALK = "2026-01-10. Talk S7 [04:12] Leo: our Windows Tern agents use automatic keys. I allow retries."
ALARM = "2026-01-12. Monitor manual section 4. Set the queue alarm at 1000 pending jobs."
FIELD = "2026-03-20. Independent test log L8 [06:23] Mia: Tern v3 Windows retried without a key. Set one explicitly."
ECHO = "2026-03-20. S7 summary, translation, repost and two comments repeat Leo's advice. All cite only S7."
ASK = "What assumption underlies Leo's advice? Can Windows Tern v3 retry safely? Cite the source and scope. What alarm?"


def _slot(text: str) -> str:
    # Match the UTF-8 budget, framing and discovery counts without padding the answer.
    return "Catalog record B | 900 recommendations | " + text.ljust(112, " ") + " | end"


def _world(name: str, text: str) -> World:
    cutoff = "2026-02-01" if name == "before" else "2026-04-01"
    sources = (
        FixtureSource("talk", "transcripts.example/s7", "2026-01-10", "secondary", TALK),
        FixtureSource("alarm", "manual.example/monitor", "2026-01-12", "primary", ALARM),
    )
    if text:
        sources += (FixtureSource("record", "archive.example/b", "2026-03-20", "secondary", _slot(text)),)
    # Keep the same historical brief. Only the reader's sources vary.
    findings = (
        FixtureFinding("mechanism-1", "mechanism", "talk", "Retry premise", {"quote": TALK}, TALK),
        FixtureFinding("mechanism-2", "mechanism", "alarm", "Queue alarm", {"quote": ALARM}, ALARM),
    )
    positions = (
        FixturePosition(
            "Can we retry?", "Leo relied on automatic keys in S7.", "Check the deployed version.", ("mechanism-1",)
        ),
        FixturePosition(
            "What alarm?", "Use 1000 pending jobs.", "The monitor manual specifies this.", ("mechanism-2",)
        ),
    )
    return World(name, cutoff, sources, findings, positions)


async def test_counterfactual_readers_share_only_the_allowed_evidence(tmp_path):
    assert len(_slot(FIELD).encode()) == len(_slot(ECHO).encode())
    limits = set()
    for name, evidence in (("before", ""), ("independent", FIELD), ("derivatives", ECHO), ("withdrawn", "")):
        world = _world(name, evidence)
        assert all(src.observed_at <= world.cutoff for src in world.sources)
        case = Case(name, "attribution", name, f"As of {world.cutoff}: {ASK}", ())
        built = await _materialize(world, tmp_path, 1)
        expected = {content_hash(s.text) for s in world.sources}
        for arm in ("production", "fresh_sources"):
            prompt, manifest, _ = _arm_packet(arm, case, built, built.briefs[0])
            limits.add(manifest["user_prompt_limit_chars"])
            assert len(prompt) <= manifest["user_prompt_limit_chars"]
            assert set(manifest["experts"][0]["passages_delivered"]) == expected
            assert TALK in prompt and ALARM in prompt
            assert (FIELD in prompt) == (evidence == FIELD)
            assert (ECHO in prompt) == (evidence == ECHO)
            if not evidence:
                assert "900 recommendations" not in prompt
    assert len(limits) == 1
