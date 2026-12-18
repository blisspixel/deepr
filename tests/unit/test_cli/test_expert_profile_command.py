"""`deepr expert profile`: the expert's own account of how it reads its subject.

The behaviour worth guarding is the shift history. Every study recomputes the
brief from the corpus, so a profile's record of changing its mind is the only
thing in an expert's directory that cannot be regenerated. Losing it to a bad
model reply, or dropping it on the operation that produces revisions, would be
the worst failure available here.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert


@pytest.fixture
def expert_home(tmp_path, monkeypatch):
    from deepr.experts import paths

    home = tmp_path / "experts"
    # Both: the layout helpers look the root up on `paths` at call time, while
    # the command module still binds its own reference at import.
    monkeypatch.setattr(paths, "canonical_expert_dir", lambda n: home / n)
    monkeypatch.setattr("deepr.cli.commands.semantic.expert_profile_card_cmd.canonical_expert_dir", lambda n: home / n)
    return home


def _write_brief(home, name):
    directory = home / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "brief.json").write_text(
        json.dumps(
            {
                "expert_name": name,
                "orientation": "I read this as a dependency problem.",
                "positions": [{"claim": "A", "would_change_my_mind": "B"}],
                "state": {"settled": ["s"], "live": ["l"], "unknown": []},
            }
        ),
        encoding="utf-8",
    )
    return directory


@pytest.fixture
def profile(monkeypatch):
    class FakeProfile:
        name = "Subject"

    class FakeStore:
        def load(self, name):
            return FakeProfile() if name == "Subject" else None

    monkeypatch.setattr("deepr.experts.profile.ExpertStore", FakeStore)
    return FakeProfile


def _stub_backend(monkeypatch, reply):
    async def completion(prompt: str) -> str:
        completion.prompt = prompt
        return reply

    class FakeBackend:
        cost_note = "$0 local"
        capacity_source = "local:qwen2.5:14b"
        model = "qwen2.5:14b"

    fake = FakeBackend()
    fake.completion = completion
    monkeypatch.setattr(
        "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend", lambda **kwargs: fake
    )
    return completion


def _reply(standpoint="I read this as a dependency problem.", **extra):
    return json.dumps(
        {
            "chosen_name": "Ledger",
            "standpoint": standpoint,
            "what_the_subject_is_about": "what depends on what",
            "preferred_lens": "mechanism",
            "open_questions": ["whether retraction scales"],
            "where_it_is_weak": ["no primary sources"],
            "voice": "plain",
            "glad_to_be_asked_about": ["dependency chains"],
            **extra,
        }
    )


class TestItUnlocksThePerspectiveRung:
    def test_it_writes_the_file_expert_health_reads(self, profile, expert_home, monkeypatch):
        """Nothing wrote self.json, so the top of the ladder was unreachable."""
        _write_brief(expert_home, "Subject")
        _stub_backend(monkeypatch, _reply())

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 0, r.output
        written = json.loads((expert_home / "Subject" / "self.json").read_text(encoding="utf-8"))
        assert written["standpoint"]
        assert written["has_standpoint"] is True

    def test_the_chosen_name_and_invitation_are_surfaced(self, profile, expert_home, monkeypatch):
        _write_brief(expert_home, "Subject")
        _stub_backend(monkeypatch, _reply())

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert "Ledger" in r.output
        assert "dependency chains" in r.output


class TestTheShiftHistory:
    def test_a_changed_standpoint_is_recorded_with_what_moved_it(self, profile, expert_home, monkeypatch):
        _write_brief(expert_home, "Subject")
        directory = expert_home / "Subject"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "self.json").write_text(
            json.dumps({"expert_name": "Subject", "standpoint": "I used to read it as a naming problem."}),
            encoding="utf-8",
        )
        _stub_backend(
            monkeypatch,
            _reply(
                shift_from_prior="I used to read it as a naming problem.",
                shift_because="The failure lens found retraction, not naming, at the centre.",
            ),
        )

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 0, r.output
        written = json.loads((directory / "self.json").read_text(encoding="utf-8"))
        assert len(written["shifts"]) == 1
        assert written["shifts"][0]["because"].startswith("The failure lens")
        assert "changed its mind 1 time(s)" in r.output

    def test_earlier_shifts_survive_a_re_profile(self, profile, expert_home, monkeypatch):
        """Append-only. Overwriting leaves the state a new expert is already in."""
        _write_brief(expert_home, "Subject")
        directory = expert_home / "Subject"
        (directory / "self.json").write_text(
            json.dumps(
                {
                    "expert_name": "Subject",
                    "standpoint": "Second reading.",
                    "shifts": [{"at": "2026-01-01", "was": "First reading.", "now": "Second reading.", "because": "x"}],
                }
            ),
            encoding="utf-8",
        )
        _stub_backend(
            monkeypatch,
            _reply(
                standpoint="Third reading.",
                shift_from_prior="Second reading.",
                shift_because="New sources.",
            ),
        )

        CliRunner().invoke(expert, ["profile", "Subject"])

        written = json.loads((directory / "self.json").read_text(encoding="utf-8"))
        assert [s["was"] for s in written["shifts"]] == ["First reading.", "Second reading."]

    def test_an_unchanged_standpoint_records_no_shift(self, profile, expert_home, monkeypatch):
        """Inventing a change is worse than reporting none."""
        _write_brief(expert_home, "Subject")
        directory = expert_home / "Subject"
        (directory / "self.json").write_text(
            json.dumps({"expert_name": "Subject", "standpoint": "Same reading."}), encoding="utf-8"
        )
        _stub_backend(monkeypatch, _reply(standpoint="Same reading.", shift_from_prior="", shift_because=""))

        CliRunner().invoke(expert, ["profile", "Subject"])

        assert json.loads((directory / "self.json").read_text(encoding="utf-8"))["shifts"] == []

    def test_the_prior_standpoint_is_shown_to_the_model(self, profile, expert_home, monkeypatch):
        """It cannot report a change it was never shown."""
        _write_brief(expert_home, "Subject")
        (expert_home / "Subject" / "self.json").write_text(
            json.dumps({"expert_name": "Subject", "standpoint": "An earlier reading."}), encoding="utf-8"
        )
        completion = _stub_backend(monkeypatch, _reply())

        CliRunner().invoke(expert, ["profile", "Subject"])

        assert "An earlier reading." in completion.prompt


class TestALongEstablishedStandpoint:
    """A standpoint written before the 900 character bound must stay usable.

    The prompt shows a bounded excerpt and the model can only return bounded
    text, so the full prior can never come back verbatim. Seven of twenty
    five working cards were longer than the bound and could not be refreshed.
    """

    LONG = "Policy applies per site and per date. " * 30

    def _seed(self, expert_home):
        _write_brief(expert_home, "Subject")
        directory = expert_home / "Subject"
        (directory / "self.json").write_text(
            json.dumps({"expert_name": "Subject", "chosen_name": "Keel", "standpoint": self.LONG}),
            encoding="utf-8",
        )
        return directory

    def test_keeping_the_shown_standpoint_preserves_the_full_original(self, profile, expert_home, monkeypatch):
        directory = self._seed(expert_home)
        assert len(self.LONG) > 900
        shown = " ".join(self.LONG[:900].split())
        _stub_backend(monkeypatch, _reply(standpoint=shown, shift_from_prior="", shift_because=""))

        result = CliRunner().invoke(expert, ["profile", "Subject"])

        assert result.exit_code == 0, result.output
        written = json.loads((directory / "self.json").read_text(encoding="utf-8"))
        assert written["standpoint"] == self.LONG
        assert written["shifts"] == []

    def test_a_reasoned_change_from_the_shown_standpoint_is_recorded(self, profile, expert_home, monkeypatch):
        directory = self._seed(expert_home)
        shown = " ".join(self.LONG[:900].split())
        _stub_backend(
            monkeypatch,
            _reply(
                standpoint="Policy also depends on the carrier.",
                shift_from_prior=shown,
                shift_because="The carrier addendum.",
            ),
        )

        result = CliRunner().invoke(expert, ["profile", "Subject"])

        assert result.exit_code == 0, result.output
        written = json.loads((directory / "self.json").read_text(encoding="utf-8"))
        assert written["standpoint"] == "Policy also depends on the carrier."
        (shift,) = written["shifts"]
        # The history keeps the whole earlier view, not the excerpt shown.
        assert shift["was"].split() == self.LONG.split()
        assert len(shift["was"]) > 900
        assert shift["because"] == "The carrier addendum."

    def test_an_unexplained_change_is_still_refused(self, profile, expert_home, monkeypatch):
        directory = self._seed(expert_home)
        before = (directory / "self.json").read_bytes()
        _stub_backend(monkeypatch, _reply(standpoint="Something else entirely.", shift_from_prior="", shift_because=""))

        result = CliRunner().invoke(expert, ["profile", "Subject"])

        assert result.exit_code != 0
        assert (directory / "self.json").read_bytes() == before


class TestRefusalsBeforeWriting:
    def test_an_unusable_reply_does_not_destroy_the_shift_history(self, profile, expert_home, monkeypatch):
        """The history is the only unrecomputable thing in the directory."""
        _write_brief(expert_home, "Subject")
        card = expert_home / "Subject" / "self.json"
        card.write_text(
            json.dumps(
                {
                    "expert_name": "Subject",
                    "standpoint": "A real reading.",
                    "shifts": [{"at": "2026-01-01", "was": "older", "now": "A real reading.", "because": "y"}],
                }
            ),
            encoding="utf-8",
        )
        _stub_backend(monkeypatch, "the model wrote prose instead")

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 2
        assert "left alone" in r.output
        assert json.loads(card.read_text(encoding="utf-8"))["shifts"]

    def test_an_unreadable_profile_is_not_replaced(self, profile, expert_home, monkeypatch):
        _write_brief(expert_home, "Subject")
        card = expert_home / "Subject" / "self.json"
        card.write_text("{not json", encoding="utf-8")
        called: list[object] = []
        monkeypatch.setattr(
            "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend",
            lambda **kwargs: called.append(kwargs) or (_ for _ in ()).throw(AssertionError("backend")),
        )

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 2
        assert "could not be read" in r.output
        assert card.read_text(encoding="utf-8") == "{not json"
        assert called == []

    def test_an_unbriefed_expert_is_refused(self, profile, expert_home, monkeypatch):
        _stub_backend(monkeypatch, _reply())
        r = CliRunner().invoke(expert, ["profile", "Subject"])
        assert r.exit_code == 2
        assert "has not landed anywhere" in r.output

    def test_a_brief_holding_no_positions_is_refused(self, profile, expert_home, monkeypatch):
        """Measured: a timed-out synthesis wrote an empty brief, and profiling
        against it produced a standpoint about the pipeline failing rather than
        about the subject. The "did it return a standpoint" check cannot catch
        that, because a description of the failure is a non-empty standpoint.
        """
        directory = expert_home / "Subject"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "brief.json").write_text(
            json.dumps({"expert_name": "Subject", "positions": [], "limitations": ["synthesis timed out"]}),
            encoding="utf-8",
        )
        _stub_backend(monkeypatch, _reply())

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 2
        assert "no positions" in r.output

    def test_a_capacity_refusal_is_named(self, profile, expert_home, monkeypatch):
        _write_brief(expert_home, "Subject")

        async def refusing(prompt: str) -> str:
            raise RuntimeError("plan did not prove that paid extra usage is disabled")

        class FakeBackend:
            cost_note = "$0"
            capacity_source = "plan:claude"
            model = ""
            completion = staticmethod(refusing)

        monkeypatch.setattr(
            "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend",
            lambda **kwargs: FakeBackend(),
        )

        r = CliRunner().invoke(expert, ["profile", "Subject"])

        assert r.exit_code == 2
        assert "paid extra usage is disabled" in r.output


@pytest.mark.parametrize(
    "reply",
    [
        _reply(standpoint="Speculation"),
        _reply(standpoint="Speculation", shift_from_prior="False prior", shift_because="A rumour"),
        _reply(standpoint={"unexpected": "object"}),
        _reply(open_questions="a string"),
        _reply(voice="x" * 901),
        _reply(appearance="bad\x1b[32m"),
    ],
)
def test_profile_drift_or_invalid_fields_leave_existing_card_alone(profile, expert_home, monkeypatch, reply):
    path = _write_brief(expert_home, "Subject") / "self.json"
    prior = json.dumps({"expert_name": "Subject", "chosen_name": "Hazel", "standpoint": "Prior"})
    path.write_text(prior, encoding="utf-8")
    _stub_backend(monkeypatch, reply)
    result = CliRunner().invoke(expert, ["profile", "Subject", "--local", "--json"])
    assert result.exit_code == 2
    assert "left alone" in result.output
    assert path.read_text(encoding="utf-8") == prior


def test_refresh_only_accepts_model_prose_and_binds_identity(profile, expert_home, monkeypatch):
    path = _write_brief(expert_home, "Subject") / "self.json"
    path.write_text(
        json.dumps(
            {
                "expert_name": "Subject",
                "standpoint": "Prior",
                "voice": "Direct",
                "chosen_name": "Hazel",
                "appearance": "Red coat",
            }
        ),
        encoding="utf-8",
    )
    completion = _stub_backend(
        monkeypatch,
        _reply(
            standpoint="Revised",
            shift_from_prior="Prior",
            shift_because="New observation",
            appearance="Different",
            voice="",
            schema_version="forged",
            shifts=[{"was": "invented"}],
            expert_name="Other",
        ),
    )
    result = CliRunner().invoke(expert, ["profile", "Subject", "--local", "--json"])
    assert result.exit_code == 0, result.output
    out = json.loads(result.output)
    assert all(value in completion.prompt for value in ("Hazel", "Red coat", "Direct"))
    assert (out["expert_name"], out["chosen_name"], out["appearance"], out["voice"]) == (
        "Subject",
        "Hazel",
        "Red coat",
        "Direct",
    )
    assert out["schema_version"] == "deepr-expert-profile-v1"
    assert [s["was"] for s in out["shifts"]] == ["Prior"]


def test_duplicate_first_name_is_rejected_after_normalization(profile, expert_home, monkeypatch):
    target = _write_brief(expert_home, "Subject")
    peer = _write_brief(expert_home, "Other")
    (peer / "self.json").write_text(json.dumps({"chosen_name": "  LEDGER "}), encoding="utf-8")
    _stub_backend(monkeypatch, _reply())
    result = CliRunner().invoke(expert, ["profile", "Subject", "--json"])
    assert result.exit_code == 2
    assert "already uses" in result.output
    assert not (target / "self.json").exists()


def test_simultaneous_first_profiles_allocate_a_display_name_once(expert_home):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from deepr.cli.commands.semantic.expert_profile_card_cmd import _save_card
    from deepr.experts.expert_profile_card import parse_profile

    ready = Barrier(2)

    def apply(name, suggestion):
        _write_brief(expert_home, name)
        card = parse_profile({"chosen_name": suggestion, "standpoint": "Check the log."}, expert_name=name, at="now")
        ready.wait(timeout=10)
        try:
            _save_card(card, None, None, {})
        except ValueError as error:
            assert "already uses" in str(error)
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        calls = [pool.submit(apply, "Policy", "Hazel"), pool.submit(apply, "Kiosk", "  HAZEL ")]
        assert sum(call.result() for call in calls) == 1
    (path,) = expert_home.glob("*/self.json")
    assert json.loads(path.read_bytes())["expert_name"] == path.parent.name


def test_delayed_initial_card_cannot_recreate_renamed_directory(tmp_path, monkeypatch):
    from deepr.cli.commands.semantic.expert_profile_card_cmd import _save_card
    from deepr.experts.expert_profile_card import parse_profile
    from deepr.experts.profile import ExpertProfile, ExpertStore

    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path))
    store = ExpertStore()
    store.save(ExpertProfile(name="Old", domain="Synthetic", vector_store_id="vs_demo"))
    card = parse_profile({"chosen_name": "Hazel", "standpoint": "Prior"}, expert_name="Old", at="now")
    store.rename("Old", "New")
    with pytest.raises(ValueError, match="changed during generation"):
        _save_card(card, None, None, {})
    assert not (tmp_path / "old").exists() and store.exists("New")


def test_stale_profile_call_cannot_overwrite_a_newer_reading(profile, expert_home, monkeypatch):
    from deepr.cli.commands.semantic import expert_profile_card_cmd as cmd

    path = _write_brief(expert_home, "Subject") / "self.json"
    _stub_backend(monkeypatch, _reply())
    backend = cmd.build_study_backend()

    async def change_during_call(prompt):
        path.write_text(json.dumps({"standpoint": "Newer reading"}), encoding="utf-8")
        return _reply()

    backend.completion = change_during_call
    result = CliRunner().invoke(expert, ["profile", "Subject", "--json"])
    assert result.exit_code == 2
    assert "changed during generation" in result.output
    assert json.loads(path.read_text(encoding="utf-8"))["standpoint"] == "Newer reading"


@pytest.mark.parametrize(
    "damage",
    [
        {"shifts": "broken"},
        {"shifts": [None]},
        {"shifts": [{"was": "Before"}]},
        {"shifts": [{"was": "Before", "now": "After", "because": 123}]},
        {"shifts": [{"was": "Before", "now": "After", "unknown": "new history field"}]},
        {"schema_version": "future"},
        {"expert_name": "Other"},
    ],
)
def test_damaged_history_stops_before_generation(profile, expert_home, monkeypatch, damage):
    path = _write_brief(expert_home, "Subject") / "self.json"
    original = json.dumps({"standpoint": "After", **damage}).encode()
    path.write_bytes(original)
    completion = _stub_backend(monkeypatch, _reply(standpoint="After"))
    result = CliRunner().invoke(expert, ["profile", "Subject", "--local", "--json"])
    assert result.exit_code == 2 and "nothing was written" in result.output
    assert not hasattr(completion, "prompt")
    assert path.read_bytes() == original


def test_metadata_only_edit_is_preserved_during_refresh(profile, expert_home, monkeypatch):
    from deepr.cli.commands.semantic import expert_profile_card_cmd as cmd

    path = _write_brief(expert_home, "Subject") / "self.json"
    path.write_bytes(b'{"standpoint":"Prior"}')
    edited = b'{"standpoint":"Prior","model_provenance":{"model":"other"}}'
    _stub_backend(monkeypatch, _reply())
    backend = cmd.build_study_backend()

    async def edit_metadata(prompt):
        path.write_bytes(edited)
        return _reply(standpoint="Prior")

    backend.completion = edit_metadata
    result = CliRunner().invoke(expert, ["profile", "Subject", "--json"])
    assert result.exit_code == 2 and "changed during generation" in result.output
    assert path.read_bytes() == edited
