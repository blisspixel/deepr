"""Unit tests for expert CLI commands - no API calls.

Tests the expert command structure, parameter validation, and command flow
without making any external API calls.
"""

import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from click.testing import CliRunner

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from deepr.cli.main import cli


class TestExpertCommandStructure:
    """Test expert command structure and help text."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_expert_command_exists(self, runner):
        """Test that 'expert' command exists."""
        result = runner.invoke(cli, ["expert", "--help"])
        assert result.exit_code == 0
        assert "expert" in result.output.lower()

    def test_expert_command_shows_subcommands(self, runner):
        """Test that expert command lists all subcommands."""
        result = runner.invoke(cli, ["expert", "--help"])
        assert result.exit_code == 0

        output = result.output.lower()
        assert "make" in output
        assert "list" in output
        assert "info" in output
        assert "delete" in output

    def test_expert_command_description(self, runner):
        """Test that expert command has helpful description."""
        result = runner.invoke(cli, ["expert", "--help"])
        assert result.exit_code == 0

        output = result.output.lower()
        # Should mention knowledge bases and agentic capabilities
        assert "domain" in output or "knowledge" in output or "expert" in output


def test_resolve_conflicts_fails_before_provider_construction():
    with patch("deepr.providers.create_provider") as create_provider:
        result = CliRunner().invoke(cli, ["expert", "resolve-conflicts", "Safety Expert", "--budget", "1"])

    assert result.exit_code != 0
    assert "temporarily blocked" in result.output
    assert "expert contested" in result.output
    create_provider.assert_not_called()


class TestExpertFillGapsCommand:
    """Cost-safety regressions for the legacy fill-gaps command."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def test_fill_gaps_requires_explicit_api_before_store_or_provider(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.providers.create_provider") as mock_create_provider,
        ):
            result = runner.invoke(cli, ["expert", "fill-gaps", "AI Strategy Expert", "--yes"])

        assert result.exit_code == 2
        assert "requires --api" in result.output
        mock_store_class.assert_not_called()
        mock_create_provider.assert_not_called()

    def test_fill_gaps_yes_requires_metered_cost_confirmation_before_store_or_provider(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.providers.create_provider") as mock_create_provider,
        ):
            result = runner.invoke(cli, ["expert", "fill-gaps", "AI Strategy Expert", "--api", "--yes"])

        assert result.exit_code == 2
        assert "requires --confirm-metered-cost" in result.output
        mock_store_class.assert_not_called()
        mock_create_provider.assert_not_called()


class TestExpertMakeCommand:
    """Test 'expert make' command."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_expert_make_help(self, runner):
        """Test that 'expert make' help works."""
        result = runner.invoke(cli, ["expert", "make", "--help"])
        assert result.exit_code == 0
        assert "make" in result.output.lower()
        assert "--local" in result.output
        assert "--local-model" in result.output

    def test_expert_make_requires_name(self, runner):
        """Test that 'expert make' requires a name argument."""
        result = runner.invoke(cli, ["expert", "make"])
        # Should fail or show error about missing name
        assert result.exit_code != 0

    def test_expert_make_requires_files(self, runner):
        """Test that 'expert make' requires files."""
        result = runner.invoke(cli, ["expert", "make", "Test Expert"])
        # Should show error about no files
        assert result.exit_code == 0  # Command runs but shows error message
        assert "no files" in result.output.lower() or "error" in result.output.lower()

    def test_expert_make_accepts_files_option(self, runner):
        """Test that 'expert make' accepts --files/-f option."""
        result = runner.invoke(cli, ["expert", "make", "--help"])
        output = result.output.lower()
        assert "--files" in output or "-f" in output

    def test_expert_make_accepts_description_option(self, runner):
        """Test that 'expert make' accepts --description/-d option."""
        result = runner.invoke(cli, ["expert", "make", "--help"])
        output = result.output.lower()
        assert "--description" in output or "-d" in output

    def test_expert_make_accepts_provider_option(self, runner):
        """Test that 'expert make' accepts --provider/-p option."""
        result = runner.invoke(cli, ["expert", "make", "--help"])
        output = result.output.lower()
        assert "--provider" in output or "-p" in output

    def test_expert_make_provider_choices(self, runner):
        """Test that --provider has correct choices."""
        result = runner.invoke(cli, ["expert", "make", "--help"])
        output = result.output.lower()
        # Should list available providers
        assert "openai" in output
        assert "gemini" in output or "azure" in output

    def test_expert_make_local_builds_knowledge_by_default(self, runner, monkeypatch):
        monkeypatch.setenv("DEEPR_LOCAL_MODEL", "test-local-model")
        with patch("deepr.cli.commands.semantic.expert_build.build_local_expert") as build:
            result = runner.invoke(cli, ["expert", "make", "Developing Expert", "--local", "-d", "Concurrency"])
        assert result.exit_code == 0, result.output
        build.assert_called_once()
        assert build.call_args.args[0].name == "Developing Expert"
        assert build.call_args.kwargs["discover"] is True

    def test_incomplete_local_make_provides_resume_command(self, runner):
        with (
            patch("deepr.cli.commands.semantic.expert_build.build_study_backend"),
            patch(
                "deepr.cli.commands.semantic.expert_build.form_expert",
                new=AsyncMock(return_value={"status": "incomplete", "progress": "Configure owned Ollama."}),
            ),
        ):
            result = runner.invoke(
                cli,
                [
                    "expert",
                    "make",
                    "Bloom Filters",
                    "--local",
                    "--local-model",
                    "fixture",
                    "--no-discovery",
                    "--max-minutes",
                    "2",
                ],
            )
        assert result.exit_code == 1
        assert "Configure owned Ollama." in result.output and "Ollama.." not in result.output
        assert "deepr expert build" in result.output and "--no-discovery" in result.output
        assert "--max-minutes 2" in result.output

    def test_expert_make_local_creates_profile_without_provider(self, runner, monkeypatch):
        """Local creation must not call provider vector store setup."""
        from deepr.experts.profile import ExpertStore

        monkeypatch.setenv("DEEPR_LOCAL_MODEL", "test-local-model")

        with patch("deepr.providers.create_provider") as create_provider:
            result = runner.invoke(
                cli,
                [
                    "expert",
                    "make",
                    "Local UX Expert",
                    "--local",
                    "--profile-only",
                    "-d",
                    "UI/UX for local agentic research tools",
                ],
            )

        assert result.exit_code == 0
        assert "Local profile created: Local UX Expert" in result.output
        create_provider.assert_not_called()

        profile = ExpertStore().load("Local UX Expert")
        assert profile is not None
        assert profile.provider == "local"
        assert profile.model == "test-local-model"
        assert profile.vector_store_id == "local-only:local_ux_expert"
        assert profile.total_documents == 0
        assert profile.monthly_learning_budget == 0.0
        assert profile.knowledge_cutoff_date is None
        assert profile.last_knowledge_refresh is None
        assert profile.get_freshness_status()["status"] == "incomplete"

    def test_expert_make_local_refuses_to_overwrite_existing_profile(self, runner, monkeypatch):
        """Repeating local make must preserve the existing expert metadata."""
        from deepr.experts.profile import ExpertStore

        monkeypatch.setenv("DEEPR_LOCAL_MODEL", "first-local-model")
        first = runner.invoke(
            cli,
            ["expert", "make", "Existing Local Expert", "--local", "--profile-only", "-d", "Original domain"],
        )
        assert first.exit_code == 0, first.output

        monkeypatch.setenv("DEEPR_LOCAL_MODEL", "replacement-model")
        second = runner.invoke(
            cli,
            [
                "expert",
                "make",
                "Existing Local Expert",
                "--local",
                "--no-discovery",
                "--max-minutes",
                "2",
                "-d",
                "Replacement domain",
            ],
        )

        assert second.exit_code != 0
        assert "expert already exists" in second.output.lower()
        assert "deepr expert build" in second.output and "Existing Local Expert" in second.output
        assert "--no-discovery" in second.output and "--max-minutes 2" in second.output
        profile = ExpertStore().load("Existing Local Expert")
        assert profile is not None
        assert profile.description == "Original domain"
        assert profile.model == "first-local-model"

    def test_expert_make_local_copies_seed_files(self, runner, tmp_path, monkeypatch):
        """Seed documents become owned local expert documents."""
        from pathlib import Path

        from deepr.experts.profile import ExpertStore

        monkeypatch.setenv("DEEPR_LOCAL_MODEL", "test-local-model")
        source = tmp_path / "seed.md"
        source.write_text("# Seed\n\nLocal source material.", encoding="utf-8")

        result = runner.invoke(
            cli,
            [
                "expert",
                "make",
                "Local Docs Expert",
                "--local",
                "--profile-only",
                "--files",
                str(source),
            ],
        )

        assert result.exit_code == 0
        profile = ExpertStore().load("Local Docs Expert")
        assert profile is not None
        assert profile.total_documents == 1
        copied = Path(profile.source_files[0])
        assert copied.name == "seed.md"
        assert copied.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
        assert copied.parent == ExpertStore().get_documents_dir("Local Docs Expert")

    def test_expert_make_local_rejects_api_backed_learning_options(self, runner):
        """Metered curriculum flags cannot widen local formation authority."""
        result = runner.invoke(
            cli, ["expert", "make", "Local Expert", "--local", "--profile-only", "--learn", "--budget", "1"]
        )

        assert result.exit_code != 0
        assert "metered curriculum budget/topic options do not apply" in result.output

    def test_expert_make_api_profile_is_gated_before_confirmation_or_provider_setup(self, runner, tmp_path):
        """API profile setup fails closed before confirmation or provider construction."""
        source = tmp_path / "seed.md"
        source.write_text("# Seed\n\nProfile setup source.", encoding="utf-8")

        with patch("deepr.providers.create_provider") as create_provider:
            result = runner.invoke(
                cli,
                ["expert", "make", "API Profile Expert", "--files", str(source)],
                input="n\n",
            )

        assert result.exit_code == 1
        assert "Metered expert operation 'api_expert_make' is temporarily disabled" in result.output
        assert 'deepr expert make "API Profile Expert" --local' in result.output
        assert "API-backed expert profile setup" not in result.output
        create_provider.assert_not_called()

    def test_expert_make_yes_cannot_bypass_typed_metered_gate(self, runner, tmp_path):
        """Unattended flags cannot bypass the typed fail-closed capacity gate."""
        source = tmp_path / "seed.md"
        source.write_text("# Seed\n\nProfile setup source.", encoding="utf-8")

        with patch("deepr.providers.create_provider") as create_provider:
            result = runner.invoke(
                cli,
                ["expert", "make", "API Profile Expert", "--files", str(source), "--yes"],
            )

        assert result.exit_code == 1
        assert "Metered expert operation 'api_expert_make' is temporarily disabled" in result.output
        assert "--confirm-metered-profile" not in result.output
        create_provider.assert_not_called()

    def test_expert_make_confirmed_api_profile_still_blocks_provider_setup(self, runner, tmp_path):
        """Legacy acknowledgement flags do not re-enable an unsafe provider path."""
        source = tmp_path / "seed.md"
        source.write_text("# Seed\n\nProfile setup source.", encoding="utf-8")

        with patch(
            "deepr.providers.create_provider",
            side_effect=AssertionError("provider must not be constructed"),
        ) as create_provider:
            result = runner.invoke(
                cli,
                [
                    "expert",
                    "make",
                    "API Profile Expert",
                    "--files",
                    str(source),
                    "--yes",
                    "--confirm-metered-profile",
                ],
            )

        assert result.exit_code == 1
        assert "Metered expert operation 'api_expert_make' is temporarily disabled" in result.output
        assert 'deepr expert make "API Profile Expert" --local' in result.output
        create_provider.assert_not_called()

    def test_expert_make_learn_is_gated_before_provider_or_curriculum(self, runner):
        """Autonomous API make cannot construct storage or curriculum services."""
        with (
            patch(
                "deepr.providers.create_provider",
                side_effect=AssertionError("provider must not be constructed"),
            ) as create_provider,
            patch(
                "deepr.experts.curriculum.CurriculumGenerator.generate_curriculum",
                side_effect=AssertionError("curriculum must not be generated"),
            ) as generate_curriculum,
        ):
            result = runner.invoke(
                cli,
                [
                    "expert",
                    "make",
                    "Empty Learn Expert",
                    "--learn",
                    "--budget",
                    "1",
                    "--no-discovery",
                    "--yes",
                    "--confirm-metered-profile",
                ],
            )

        assert result.exit_code == 1
        assert "Metered expert operation 'api_expert_make' is temporarily disabled" in result.output
        assert 'deepr expert make "Empty Learn Expert" --local' in result.output
        create_provider.assert_not_called()
        generate_curriculum.assert_not_called()


class TestExpertListCommand:
    """Test 'expert list' command."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_expert_list_help(self, runner):
        """Test that 'expert list' help works."""
        result = runner.invoke(cli, ["expert", "list", "--help"])
        assert result.exit_code == 0

    def test_expert_list_runs_without_experts(self, runner, tmp_path):
        """Test that 'expert list' handles empty list gracefully."""
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.list_all.return_value = []
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "list"])

            # Should show message about no experts
            assert "no experts" in result.output.lower()
            assert 'Next: deepr expert make "Expert Name" --local' in result.output

    def test_expert_list_displays_experts(self, runner):
        """Test that 'expert list' displays expert information."""
        from datetime import UTC, datetime

        from deepr.experts.profile import ExpertProfile

        mock_expert = ExpertProfile(
            name="Test Expert",
            vector_store_id="vs_test",
            description="Test description",
            total_documents=5,
            conversations=10,
            research_triggered=2,
            total_research_cost=3.50,
            updated_at=datetime.now(UTC),
        )
        mock_manifest = MagicMock()
        mock_manifest.claim_count = 0
        mock_manifest.avg_confidence = None
        mock_expert.get_manifest = MagicMock(return_value=mock_manifest)

        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.list_all.return_value = [mock_expert]
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "list"])

            output = " ".join(result.output.split())
            assert "Test Expert" in output
            assert "Test description" in output
            assert "Name:" in output
            assert "Description:" in output
            assert "Claims: 0" in output
            assert "5" in output  # Documents count
            assert "10" in output  # Conversations count
            assert "Knowledge: incomplete - no claims or verified documents yet" in output
            assert "[/yellow]" not in output
            assert 'deepr expert consult "your question" --expert "<name>" --local' in output

    def test_expert_list_shows_claims_when_documents_zero(self, runner):
        """Absorb --file experts have claims with Documents: 0; list must show claims."""
        from datetime import UTC, datetime

        from deepr.experts.profile import ExpertProfile

        mock_expert = ExpertProfile(
            name="Absorb Only Expert",
            vector_store_id="local-only:absorb",
            description="belief store only",
            total_documents=0,
            conversations=0,
            updated_at=datetime.now(UTC),
        )
        mock_manifest = MagicMock()
        mock_manifest.claim_count = 37
        mock_manifest.avg_confidence = 0.6
        mock_expert.get_manifest = MagicMock(return_value=mock_manifest)

        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.list_all.return_value = [mock_expert]
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "list"])

            assert result.exit_code == 0, result.output
            assert "Claims: 37" in result.output
            assert "avg conf 0.60" in result.output
            assert "Documents: 0" in result.output
            assert "37 claim(s) in belief store" in result.output
            assert "incomplete" not in result.output.lower() or "claim(s)" in result.output


class TestExpertInfoCommand:
    """Test 'expert info' command."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_expert_info_help(self, runner):
        """Test that 'expert info' help works."""
        result = runner.invoke(cli, ["expert", "info", "--help"])
        assert result.exit_code == 0

    def test_expert_info_requires_name(self, runner):
        """Test that 'expert info' requires a name argument."""
        result = runner.invoke(cli, ["expert", "info"])
        assert result.exit_code != 0

    def test_expert_info_handles_nonexistent_expert(self, runner):
        """Test that 'expert info' handles nonexistent expert gracefully."""
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "info", "Nonexistent"])

            assert "not found" in result.output.lower()
            assert "Nonexistent" in result.output

    def test_expert_info_displays_details(self, runner):
        """Test that 'expert info' displays detailed information."""
        from datetime import UTC, datetime

        from deepr.experts.profile import ExpertProfile

        mock_expert = ExpertProfile(
            name="Test Expert",
            vector_store_id="vs_test123",
            description="Detailed test expert",
            provider="openai",
            model="gpt-4-turbo",
            total_documents=10,
            source_files=["file1.pdf", "file2.md"],
            conversations=25,
            research_triggered=5,
            total_research_cost=12.50,
            research_jobs=["job-1", "job-2"],
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = mock_expert
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "info", "Test Expert"])

            output = result.output
            assert "Test Expert" in output
            assert "vs_test123" in output
            assert "Detailed test expert" in output
            assert "openai" in output
            assert "gpt-4-turbo" in output
            assert "10" in output  # total_documents
            # Note: Usage stats may appear below the truncated output in test,
            # so we just verify the expert info command ran successfully
            assert result.exit_code == 0


class TestExpertHealthCheckCommand:
    """Test 'expert health-check' command (read-only, cost-$0 audit)."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def _stub_report(self):
        from deepr.experts.health_check import HealthFinding, HealthReport, RecommendedAction

        return HealthReport(
            expert_name="Test Expert",
            domain="ai",
            status="needs_attention",
            findings=[
                HealthFinding("freshness", "warning", "Knowledge is stale (200d old, threshold 90d)."),
                HealthFinding("coverage", "ok", "3 claim(s) across 2 document(s)."),
            ],
            actions=[
                RecommendedAction(
                    category="freshness",
                    description="Refresh knowledge to clear staleness",
                    command="deepr expert refresh Test Expert --budget 0.50",
                    estimated_cost=0.5,
                    approval_tier="notify",
                ),
            ],
        )

    def test_health_check_help(self, runner):
        result = runner.invoke(cli, ["expert", "health-check", "--help"])
        assert result.exit_code == 0
        assert "audit" in result.output.lower()
        assert "--scheduled" in result.output
        assert "--jitter" in result.output

    def test_health_check_requires_name(self, runner):
        result = runner.invoke(cli, ["expert", "health-check"])
        assert result.exit_code != 0

    def test_health_check_handles_nonexistent_expert(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "health-check", "Nonexistent"])

            assert "not found" in result.output.lower()
            assert result.exit_code == 2

    def test_health_check_rejects_negative_jitter_before_store_work(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            result = runner.invoke(
                cli,
                ["expert", "health-check", "Test Expert", "--archive-stale", "--scheduled", "--jitter", "-1"],
            )

        assert result.exit_code == 2
        assert "Invalid value for '--jitter'" in result.output
        mock_store_class.assert_not_called()

    def test_health_check_displays_findings_and_actions(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.health_check.ExpertHealthChecker") as mock_checker,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(name="Test Expert")
            mock_store_class.return_value = mock_store
            mock_checker.return_value.run.return_value = self._stub_report()

            result = runner.invoke(cli, ["expert", "health-check", "Test Expert"])

            assert result.exit_code == 0
            out = result.output
            assert "NEEDS ATTENTION" in out
            assert "freshness" in out
            assert "deepr expert refresh Test Expert" in out
            mock_record.assert_not_called()

    def test_health_check_json_output(self, runner):
        import json

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.health_check.ExpertHealthChecker") as mock_checker,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(name="Test Expert")
            mock_store_class.return_value = mock_store
            mock_checker.return_value.run.return_value = self._stub_report()

            result = runner.invoke(cli, ["expert", "health-check", "Test Expert", "--json"])

            assert result.exit_code == 0
            payload = json.loads(result.output)
            assert payload["expert_name"] == "Test Expert"
            assert payload["status"] == "needs_attention"
            assert payload["findings"][0]["category"] == "freshness"
            assert "loop_run" not in payload
            mock_record.assert_not_called()

    def test_health_check_scheduled_json_includes_action_plan(self, runner):
        import json

        from deepr.cli.commands.semantic.expert_health_schedule import (
            HEALTH_CHECK_ACTION_PLAN_KIND,
            HEALTH_CHECK_ACTION_PLAN_SCHEMA_VERSION,
        )

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.health_check.ExpertHealthChecker") as mock_checker,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(name="Test Expert")
            mock_store_class.return_value = mock_store
            mock_checker.return_value.run.return_value = self._stub_report()

            result = runner.invoke(cli, ["expert", "health-check", "Test Expert", "--scheduled", "--json"])

            assert result.exit_code == 0
            payload = json.loads(result.output)
            assert payload["schema_version"] == HEALTH_CHECK_ACTION_PLAN_SCHEMA_VERSION
            assert payload["kind"] == HEALTH_CHECK_ACTION_PLAN_KIND
            assert payload["scheduled"] is True
            plan = payload["scheduled_action_plan"]
            assert plan["status"] == "waiting_for_capacity"
            assert plan["actions"][0]["scheduler_status"] == "waiting_for_capacity"
            assert "loop_run" not in payload
            mock_record.assert_not_called()

    def test_scheduled_health_ready_actions_are_plan_only(self):
        from deepr.cli.commands.semantic.expert_health_schedule import scheduled_health_payload
        from deepr.experts.health_check import HealthFinding, HealthReport, RecommendedAction

        report = HealthReport(
            expert_name="Test Expert",
            domain="ai",
            status="needs_attention",
            findings=[HealthFinding("freshness", "warning", "Local action available.")],
            actions=[
                RecommendedAction(
                    category="freshness",
                    description="Run a local cleanup",
                    command="deepr expert cleanup Test Expert",
                    estimated_cost=0.0,
                    approval_tier="notify",
                )
            ],
        )

        with patch("deepr.experts.loop_runs.record_loop_run") as mock_record:
            payload = scheduled_health_payload(report)

        assert payload["scheduled_action_plan"]["status"] == "ready"
        assert "loop_run" not in payload
        mock_record.assert_not_called()

    def test_scheduled_archive_waits_for_confirmation_without_mutating(self, runner, tmp_path):
        import json
        from datetime import UTC, datetime

        from deepr.cli.commands.semantic.expert_health_schedule import (
            HEALTH_CHECK_ARCHIVE_CONFIRMATION_KIND,
            HEALTH_CHECK_ARCHIVE_CONFIRMATION_SCHEMA_VERSION,
        )

        beliefs_dir = tmp_path / "test_expert" / "beliefs"
        beliefs_dir.mkdir(parents=True)
        candidate = MagicMock()
        candidate.id = "b1"
        candidate.claim = "Stale claim"
        candidate.get_current_confidence.return_value = 0.12
        candidate.updated_at = datetime(2026, 1, 1, tzinfo=UTC)
        candidate.retrieval_count = 0

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.config.experts_root", return_value=tmp_path),
            patch("deepr.experts.beliefs.BeliefStore") as mock_belief_store_class,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_health_archive"}
            mock_record.return_value = loop_run
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(name="Test Expert")
            mock_store_class.return_value = mock_store
            belief_store = MagicMock()
            belief_store.archive_candidates.return_value = [candidate]
            mock_belief_store_class.return_value = belief_store

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "health-check",
                    "Test Expert",
                    "--archive-stale",
                    "--scheduled",
                    "--json",
                ],
            )

        assert result.exit_code == 0
        belief_store.archive_stale.assert_not_called()
        payload = json.loads(result.output)
        assert payload["schema_version"] == HEALTH_CHECK_ARCHIVE_CONFIRMATION_SCHEMA_VERSION
        assert payload["kind"] == HEALTH_CHECK_ARCHIVE_CONFIRMATION_KIND
        assert payload["status"] == "waiting_for_confirmation"
        assert payload["action"] == "archive_stale"
        assert payload["count"] == 1
        assert payload["loop_run"]["run_id"] == "loop_health_archive"

    def test_scheduled_archive_overlap_skips_before_belief_store(self, runner):
        import json

        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        captured = {}

        @contextmanager
        def fake_lock(expert_name, verb):
            captured["lock"] = (expert_name, verb)
            yield False

        def fake_jitter(expert_name, max_seconds):
            captured["jitter"] = (expert_name, max_seconds)

        def fake_record(**kwargs):
            captured["loop_run_kwargs"] = kwargs
            return SimpleNamespace(
                to_dict=lambda: {
                    "run_id": "loop_health_archive_locked",
                    "status": kwargs["status"].value,
                    "stop_reason": kwargs["stop_reason"].value,
                }
            )

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.beliefs.BeliefStore") as mock_belief_store_class,
            patch("deepr.experts.loop_lock.apply_startup_jitter", fake_jitter),
            patch("deepr.experts.loop_lock.expert_verb_lock", fake_lock),
            patch("deepr.experts.loop_runs.record_loop_run", side_effect=fake_record),
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = SimpleNamespace(name="Test Expert")
            mock_store_class.return_value = mock_store

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "health-check",
                    "Test Expert",
                    "--archive-stale",
                    "--scheduled",
                    "--yes",
                    "--jitter",
                    "45",
                    "--json",
                ],
            )

        assert result.exit_code == 0, result.output
        mock_belief_store_class.assert_not_called()
        payload = json.loads(result.output)
        assert payload["status"] == "waiting_for_overlap"
        assert payload["count"] == 0
        assert payload["next_actions"][0]["status"] == "wait"
        assert payload["loop_run"]["run_id"] == "loop_health_archive_locked"
        assert payload["loop_run"]["status"] == "waiting"
        assert payload["loop_run"]["stop_reason"] == "overlap_locked"
        assert captured["jitter"] == ("Test Expert", 45.0)
        assert captured["lock"] == ("Test Expert", "health-check")
        assert captured["loop_run_kwargs"]["status"] == LoopRunStatus.WAITING
        assert captured["loop_run_kwargs"]["stop_reason"] == LoopStopReason.OVERLAP_LOCKED
        assert captured["loop_run_kwargs"]["trigger"] == "scheduled"
        assert captured["loop_run_kwargs"]["capacity_source"] == "local"

    def test_completed_health_archive_records_accepted_changes(self):
        from deepr.cli.commands.semantic.expert_health_loop import record_completed_health_archive
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        with patch("deepr.experts.loop_runs.record_loop_run") as mock_record:
            record_completed_health_archive("Test Expert", archived_count=2)

        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.COMPLETED
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.VERIFIER_PASSED
        assert mock_record.call_args.kwargs["accepted_changes"] == 2
        assert mock_record.call_args.kwargs["capacity_source"] == "local"


class TestExpertAbsorbCommand:
    """Test 'expert absorb' command (verification-gated, mutating)."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def _stub_result(self, dry_run=False):
        from deepr.experts.report_absorber import AbsorbedClaim, AbsorptionResult

        return AbsorptionResult(
            expert_name="Test Expert",
            report_id="rep1",
            dry_run=dry_run,
            total_candidates=2,
            absorbed=[AbsorbedClaim("A grounded claim", 0.9, "abc123", "would_add" if dry_run else "added")],
            rejected=[],
            estimated_cost=0.03,
            actual_cost=0.0125,
            budget=0.10,
        )

    def test_absorb_help(self, runner):
        result = runner.invoke(cli, ["expert", "absorb", "--help"])
        assert result.exit_code == 0
        assert "report" in result.output.lower()

    def test_absorb_requires_name_and_report(self, runner):
        result = runner.invoke(cli, ["expert", "absorb", "Only Name"])
        assert result.exit_code != 0

    def test_absorb_handles_nonexistent_expert(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "absorb", "Nonexistent", "rep1", "--yes"])

            assert "not found" in result.output.lower()
            assert result.exit_code == 2

    def test_absorb_handles_missing_report(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(name="Test Expert")
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_content.return_value = None

            result = runner.invoke(cli, ["expert", "absorb", "Test Expert", "missing", "--yes"])

            assert "no report found" in result.output.lower()
            assert result.exit_code == 2

    @pytest.mark.parametrize("merges_blocked", [0, 1])
    def test_paid_absorb_dry_run_saves_cost_but_not_refresh(self, runner, merges_blocked):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.report_absorber.ReportAbsorber") as mock_absorber,
        ):
            mock_store = MagicMock()
            expert = MagicMock(name="Test Expert")
            expert.total_research_cost = 0.0
            expert.knowledge_cutoff_date = None
            expert.last_knowledge_refresh = None
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            absorption = self._stub_result(dry_run=True)
            absorption.merges_blocked = merges_blocked
            inst.absorb = AsyncMock(return_value=absorption)
            mock_absorber.return_value = inst

            with patch(
                "deepr.cli.commands.semantic.expert_maintenance.build_absorb_backend",
                return_value=SimpleNamespace(absorber=inst, cost_note="~$0.05"),
            ):
                result = runner.invoke(cli, ["expert", "absorb", "Test Expert", "rep1", "--api", "--dry-run", "--yes"])

            assert result.exit_code == 0
            assert "DRY RUN" in result.output
            if merges_blocked:
                assert "merges blocked: 1" in result.output
                assert "false merge" not in result.output
            assert expert.total_research_cost == 0.0125
            assert expert.knowledge_cutoff_date is None
            assert expert.last_knowledge_refresh is None
            mock_store.save.assert_called_once_with(expert)

    def test_absorb_applies_and_saves(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.report_absorber.ReportAbsorber") as mock_absorber,
        ):
            mock_store = MagicMock()
            expert = MagicMock(name="Test Expert")
            expert.total_research_cost = 0.0
            expert.knowledge_cutoff_date = None
            expert.last_knowledge_refresh = None
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.absorb = AsyncMock(return_value=self._stub_result(dry_run=False))
            mock_absorber.return_value = inst
            with patch(
                "deepr.cli.commands.semantic.expert_maintenance.build_absorb_backend",
                return_value=SimpleNamespace(absorber=inst, cost_note="~$0.05"),
            ):
                result = runner.invoke(cli, ["expert", "absorb", "Test Expert", "rep1", "--api", "--yes", "--json"])

            assert result.exit_code == 0
            import json

            payload = json.loads(result.output)
            assert payload["report_id"] == "rep1"
            assert expert.total_research_cost == 0.0125
            assert expert.knowledge_cutoff_date == inst.absorb.return_value.generated_at
            assert expert.last_knowledge_refresh == inst.absorb.return_value.generated_at
            mock_store.save.assert_called_once()

    def test_absorb_cancel_at_prompt(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
        ):
            mock_store = MagicMock()
            # MagicMock(name=...) sets the mock's repr, NOT a .name attribute; set
            # it explicitly so profile.name is the real string the canonical path
            # resolver (sanitize_name) needs.
            mock_profile = MagicMock()
            mock_profile.name = "Test Expert"
            mock_store.load.return_value = mock_profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_content.return_value = "report body"

            # The terminal gate is covered separately; this exercises the
            # command's genuine interactive-decline branch.
            with (
                patch(
                    "deepr.cli.commands.semantic.expert_maintenance.build_absorb_backend",
                    return_value=SimpleNamespace(absorber=MagicMock(), cost_note="~$0.05"),
                ),
                patch(
                    "deepr.cli.commands.semantic.expert_maintenance.confirm_interactively",
                    return_value=False,
                ),
            ):
                result = runner.invoke(cli, ["expert", "absorb", "Test Expert", "rep1", "--api"])

            assert "cancelled" in result.output.lower()


class TestExpertReflectCommand:
    """Test 'expert reflect' command (research-quality self-eval)."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    @pytest.fixture(autouse=True)
    def _enable_legacy_metered_path_for_characterization(self, monkeypatch):
        from deepr.experts import metered_mutation_gate

        monkeypatch.setattr(metered_mutation_gate, "METERED_EXPERT_MUTATIONS_ENABLED", True)

    def test_help(self, runner):
        result = runner.invoke(cli, ["expert", "reflect", "--help"])
        assert result.exit_code == 0
        assert "evaluate" in result.output.lower() or "verdict" in result.output.lower()
        assert "--scheduled" in result.output

    def test_nonexistent_expert(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "reflect", "Ghost", "job1"])
            assert result.exit_code == 2

    def test_missing_report(self, runner):
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = MagicMock(domain="ai")
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = None
            mock_idx.return_value.get_report_content.return_value = None
            result = runner.invoke(cli, ["expert", "reflect", "AI Expert", "missing"])
            assert result.exit_code == 2
            assert "no report found" in result.output.lower()

    def test_normal_reflection_fails_closed_before_engine(self, runner, monkeypatch):
        from deepr.experts import metered_mutation_gate

        monkeypatch.setattr(metered_mutation_gate, "METERED_EXPERT_MUTATIONS_ENABLED", False)
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
        ):
            profile = MagicMock(domain="ai", name="AI Expert")
            mock_store_class.return_value.load.return_value = profile
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"

            result = runner.invoke(cli, ["expert", "reflect", "AI Expert", "job1", "--json"])

        assert result.exit_code == 1
        assert "temporarily disabled" in result.output.lower()
        assert "--scheduled" in result.output
        mock_engine.assert_not_called()

    def test_json_output(self, runner):
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(question="Will X?", verdict="accept", overall_score=0.84, dimensions=[], followups=[])
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_complete"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(cli, ["expert", "reflect", "AI Expert", "job1", "--json"])
            assert result.exit_code == 0
            import json

            payload = json.loads(result.output)
            assert payload["verdict"] == "accept"
            assert payload["loop_run"]["run_id"] == "loop_reflect_complete"
            assert mock_record.call_args.kwargs["status"].value == "completed"
            assert mock_record.call_args.kwargs["stop_reason"].value == "verifier_passed"
            assert mock_record.call_args.kwargs["verifier_outcome"] == "accept"
            assert mock_record.call_args.kwargs["verifier_score"] == 0.84

    def test_scheduled_json_waits_before_reflection_engine(self, runner):
        from deepr.cli.commands.semantic.expert_reflect_schedule import (
            SCHEDULED_REFLECTION_WAIT_KIND,
            SCHEDULED_REFLECTION_WAIT_SCHEMA_VERSION,
        )

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "reflect",
                    "AI Expert",
                    "job1",
                    "--execute-followups",
                    "--scheduled",
                    "--json",
                ],
            )

        assert result.exit_code == 0
        mock_engine.assert_not_called()
        import json

        payload = json.loads(result.output)
        assert payload["schema_version"] == SCHEDULED_REFLECTION_WAIT_SCHEMA_VERSION
        assert payload["kind"] == SCHEDULED_REFLECTION_WAIT_KIND
        assert payload["status"] == "waiting_for_capacity"
        assert payload["expert_name"] == "AI Expert"
        assert payload["report_id"] == "job1"
        assert payload["pending_work"] == ["reflection_evaluation", "followup_research"]
        assert payload["next_actions"][0]["status"] == "wait"
        assert payload["loop_run"]["run_id"] == "loop_reflect"

    def test_scheduled_runs_on_admitted_local_capacity(self, runner):
        from deepr.cli.commands.semantic.expert_reflect_schedule import (
            SCHEDULED_REFLECTION_RUN_KIND,
            SCHEDULED_REFLECTION_RUN_SCHEMA_VERSION,
        )
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(question="Will X?", verdict="accept", overall_score=0.9, dimensions=[], followups=[])
        local_choice = SimpleNamespace(
            is_local=True, is_plan_quota=False, model="qwen-local", plan_backend_id=None, reason="admitted local"
        )
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.backends.waterfall.choose_maintenance_backend", return_value=local_choice) as mock_choose,
            patch("deepr.backends.local.ollama_chat_client", return_value=object()),
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_local"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                ["expert", "reflect", "AI Expert", "job1", "--scheduled", "--json"],
            )

        assert result.exit_code == 0, result.output
        mock_choose.assert_called_once_with("reflect")
        assert mock_engine.call_args.kwargs["model"] == "qwen-local"
        import json

        payload = json.loads(result.output)
        assert payload["schema_version"] == SCHEDULED_REFLECTION_RUN_SCHEMA_VERSION
        assert payload["kind"] == SCHEDULED_REFLECTION_RUN_KIND
        assert payload["capacity_source"] == "local"
        assert payload["report"]["verdict"] == "accept"
        assert payload["followups"]["status"] == "not_requested"
        assert payload["loop_run"]["run_id"] == "loop_reflect_local"
        assert mock_record.call_args.kwargs["capacity_source"] == "local"

    def test_scheduled_followups_wait_without_owned_gap_fill_capacity(self, runner):
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(
            question="Will X?",
            verdict="revise",
            overall_score=0.5,
            dimensions=[],
            followups=["What changed in Q2?"],
        )
        local_choice = SimpleNamespace(
            is_local=True, is_plan_quota=False, model="qwen-local", plan_backend_id=None, reason="admitted local"
        )
        metered_choice = SimpleNamespace(
            is_local=False, is_plan_quota=False, model=None, plan_backend_id=None, reason="no admitted capacity"
        )

        def choose(task_class):
            return local_choice if task_class == "reflect" else metered_choice

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.backends.waterfall.choose_maintenance_backend", side_effect=choose) as mock_choose,
            patch("deepr.backends.local.ollama_chat_client", return_value=object()),
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.gap_fill.GapFillEngine") as mock_fill,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_wait_fill"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                ["expert", "reflect", "AI Expert", "job1", "--scheduled", "--execute-followups", "--json"],
            )

        assert result.exit_code == 0, result.output
        assert [c.args[0] for c in mock_choose.call_args_list] == ["reflect", "gap_fill"]
        mock_fill.assert_not_called()
        import json

        payload = json.loads(result.output)
        assert payload["capacity_source"] == "local"
        assert payload["followups"]["status"] == "waiting_for_capacity"
        assert payload["followups"]["followup_count"] == 1
        assert "metered" in payload["followups"]["detail"]

    def test_scheduled_followups_execute_on_owned_gap_fill_capacity(self, runner):
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(
            question="Will X?",
            verdict="revise",
            overall_score=0.55,
            dimensions=[],
            followups=["What changed in Q2?"],
        )
        local_choice = SimpleNamespace(
            is_local=True, is_plan_quota=False, model="qwen-local", plan_backend_id=None, reason="admitted local"
        )
        fill_result = SimpleNamespace(
            total_cost=0.0,
            outcomes=[SimpleNamespace(topic="What changed in Q2?", status="filled", absorbed=1, flagged=0, cost=0.0)],
        )

        class FakeGapFillEngine:
            def __init__(self, profile, **kwargs):
                self.profile = profile

            async def execute(self, routes, *, budget, top):
                return fill_result

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.backends.waterfall.choose_maintenance_backend", return_value=local_choice),
            patch("deepr.backends.local.ollama_chat_client", return_value=object()),
            patch("deepr.backends.local.make_local_research_fn", lambda model: object()),
            patch("deepr.experts.report_absorber.ReportAbsorber", MagicMock()),
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_fill"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                ["expert", "reflect", "AI Expert", "job1", "--scheduled", "--execute-followups", "--json"],
            )

        assert result.exit_code == 0, result.output
        import json

        payload = json.loads(result.output)
        assert payload["followups"]["status"] == "executed"
        assert payload["followups"]["capacity_source"] == "local"
        assert payload["followups"]["outcomes"][0]["status"] == "filled"
        assert mock_record.call_args.kwargs["capacity_source"] == "local"
        assert mock_record.call_args.kwargs["trigger"] == "scheduled"

    def test_scheduled_overlap_records_single_waiting_run(self, runner):
        from contextlib import contextmanager

        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(
            question="Will X?",
            verdict="revise",
            overall_score=0.55,
            dimensions=[],
            followups=["What changed in Q2?"],
        )
        local_choice = SimpleNamespace(
            is_local=True, is_plan_quota=False, model="qwen-local", plan_backend_id=None, reason="admitted local"
        )

        @contextmanager
        def held_lock(name, verb):
            yield False

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.backends.waterfall.choose_maintenance_backend", return_value=local_choice) as mock_choose,
            patch("deepr.backends.local.ollama_chat_client", return_value=object()),
            patch("deepr.experts.loop_lock.expert_verb_lock", held_lock),
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock(run_id="loop_reflect_overlap")
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_overlap"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                ["expert", "reflect", "AI Expert", "job1", "--scheduled", "--execute-followups", "--json"],
            )

        assert result.exit_code == 0, result.output
        # Only the reflect-class waterfall call happens; the lock is checked
        # before any gap-fill capacity resolution or engine construction.
        mock_choose.assert_called_once_with("reflect")
        assert mock_record.call_count == 1
        assert mock_record.call_args.kwargs["stop_reason"].value == "overlap_locked"
        assert mock_record.call_args.kwargs["capacity_source"] == "local"
        import json

        payload = json.loads(result.output)
        assert payload["followups"]["status"] == "waiting_for_overlap"
        assert payload["loop_run"]["run_id"] == "loop_reflect_overlap"

    def test_scheduled_runs_on_admitted_plan_capacity(self, runner):
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(question="Will X?", verdict="accept", overall_score=0.8, dimensions=[], followups=[])
        plan_choice = SimpleNamespace(
            is_local=False, is_plan_quota=True, model=None, plan_backend_id="codex", reason="admitted plan"
        )
        adapter = SimpleNamespace(backend_id="codex", tos_note="")
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.backends.waterfall.choose_maintenance_backend", return_value=plan_choice),
            patch("deepr.backends.plan_quota.get_adapter", return_value=adapter) as mock_get_adapter,
            patch("deepr.backends.plan_quota.PlanQuotaChatClient") as mock_client,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_reflect_plan"}
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                ["expert", "reflect", "AI Expert", "job1", "--scheduled", "--json"],
            )

        assert result.exit_code == 0, result.output
        mock_get_adapter.assert_called_once_with("codex")
        assert mock_client.call_args.kwargs["operation"] == "plan_quota_reflection"
        assert mock_engine.call_args.kwargs["model"] == "codex"
        import json

        payload = json.loads(result.output)
        assert payload["capacity_source"] == "plan_quota:codex"
        assert mock_record.call_args.kwargs["capacity_source"] == "plan_quota:codex"

    def test_execute_followups_records_reflection_loop_metrics(self, runner):
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(
            question="Will X?",
            verdict="accept",
            overall_score=0.9,
            dimensions=[],
            followups=["alpha follow-up"],
        )
        fill_outcome = SimpleNamespace(
            status="filled",
            topic="alpha follow-up",
            absorbed=1,
            flagged=1,
            cost=0.05,
            detail="",
        )
        fill_result = SimpleNamespace(outcomes=[fill_outcome], total_cost=0.05)

        class FakeGapFillEngine:
            def __init__(self, profile):
                assert profile.name == "AI Expert"

            async def execute(self, routes, **kwargs):
                assert [route.topic for route in routes] == ["alpha follow-up"]
                assert kwargs["budget"] == 0.5
                return fill_result

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "reflect",
                    "AI Expert",
                    "job1",
                    "--execute-followups",
                    "--budget",
                    "0.50",
                    "--yes",
                ],
            )

        assert result.exit_code == 0
        assert "Follow-up execution" in result.output
        assert mock_record.call_args.kwargs["status"].value == "completed"
        assert mock_record.call_args.kwargs["stop_reason"].value == "verifier_passed"
        assert mock_record.call_args.kwargs["accepted_changes"] == 2
        assert mock_record.call_args.kwargs["budget_spent"] == 0.05

    def test_execute_followups_overlap_skips_before_gap_fill_engine(self, runner):
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason
        from deepr.experts.reflection import ReflectionReport

        stub = ReflectionReport(
            question="Will X?",
            verdict="accept",
            overall_score=0.9,
            dimensions=[],
            followups=["alpha follow-up"],
        )

        @contextmanager
        def held_lock(*args, **kwargs):
            yield False

        def forbidden_engine(*args, **kwargs):
            raise AssertionError("overlap skip must not build gap-fill engine")

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.services.context_index.ContextIndex") as mock_idx,
            patch("deepr.experts.reflection.ReflectionEngine") as mock_engine,
            patch("deepr.experts.gap_fill.GapFillEngine", forbidden_engine),
            patch("deepr.experts.loop_lock.expert_verb_lock", held_lock),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.run_id = "loop_reflect_locked"
            loop_run.to_dict.return_value = {
                "run_id": "loop_reflect_locked",
                "status": "waiting",
                "stop_reason": "overlap_locked",
            }
            mock_record.return_value = loop_run
            profile = MagicMock(domain="ai")
            profile.name = "AI Expert"
            mock_store = MagicMock()
            mock_store.load.return_value = profile
            mock_store_class.return_value = mock_store
            mock_idx.return_value.get_report_by_job_id.return_value = MagicMock(prompt="Will X?")
            mock_idx.return_value.get_report_content.return_value = "report body"
            inst = MagicMock()
            inst.reflect = AsyncMock(return_value=stub)
            mock_engine.return_value = inst

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "reflect",
                    "AI Expert",
                    "job1",
                    "--execute-followups",
                    "--budget",
                    "0.50",
                    "--yes",
                ],
            )

        assert result.exit_code == 0
        assert "already running" in result.output
        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.WAITING
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.OVERLAP_LOCKED
        assert mock_record.call_args.kwargs["trigger"] == "manual"
        assert mock_record.call_args.kwargs["budget_spent"] == 0.0

    def test_research_reflection_verdict_records_verifier_failure(self):
        from deepr.cli.commands.semantic.expert_reflection_loop import record_completed_reflection_loop
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        report = SimpleNamespace(
            verdict="re_research",
            overall_score=0.32,
            model="gpt-5-mini",
        )

        with patch("deepr.experts.loop_runs.record_loop_run") as mock_record:
            record_completed_reflection_loop(
                "AI Expert",
                "job1",
                report,
                budget=1.0,
                execute_followups=False,
            )

        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.FAILED
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.VERIFIER_FAILED
        assert mock_record.call_args.kwargs["rejected_changes"] == 1
        assert mock_record.call_args.kwargs["next_action"]["status"] == "revise_or_research"


class TestExpertRouteGapsCommand:
    """Test 'expert route-gaps' command (read-only gap-to-instrument routing)."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def test_help(self, runner):
        result = runner.invoke(cli, ["expert", "route-gaps", "--help"])
        assert result.exit_code == 0
        assert "route" in result.output.lower()
        assert "--scheduled" in result.output
        assert "--jitter" in result.output

    def test_local_engine_prefers_recorded_profile_model(self):
        from deepr.cli.commands.semantic.expert_gap_routes import _build_gap_fill_engine

        captured = {}
        profile = SimpleNamespace(name="AI Strategy Expert", provider="local", model="profile-model")

        class FakeGapFillEngine:
            def __init__(self, loaded_profile, *, research_fn, absorber):
                assert loaded_profile is profile
                captured["research_fn"] = research_fn
                captured["absorber"] = absorber

        def fake_research_fn(model):
            captured["research_model"] = model
            return "research-fn"

        def fake_absorber(loaded_profile, *, model, client, estimated_cost):
            assert loaded_profile is profile
            captured["absorber_model"] = model
            return "absorber"

        with (
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.backends.local.default_local_model", return_value="global-model"),
            patch("deepr.backends.local.make_local_research_fn", side_effect=fake_research_fn),
            patch("deepr.backends.local.ollama_chat_client", return_value="client"),
            patch("deepr.experts.report_absorber.ReportAbsorber", side_effect=fake_absorber),
        ):
            _engine, source = _build_gap_fill_engine(
                profile,
                use_local=True,
                local_model=None,
                use_plan=False,
                plan_backend_id=None,
                plan_model=None,
                selection_note="",
                json_output=True,
            )

        assert source == "local"
        assert captured["research_model"] == "profile-model"
        assert captured["absorber_model"] == "profile-model"
        assert captured["research_fn"] == "research-fn"
        assert captured["absorber"] == "absorber"

    def test_nonexistent_expert(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "route-gaps", "Ghost"])
            assert result.exit_code == 2
            assert "not found" in result.output.lower()

    def test_scheduled_gap_fill_rejects_metered_api_before_expert_access(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            result = runner.invoke(
                cli,
                ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--scheduled", "--api"],
            )

        assert result.exit_code == 2
        assert "--scheduled cannot use --api" in result.output
        assert "only for attended work" in " ".join(result.output.split())
        mock_store_class.assert_not_called()

    def test_json_output(self, runner):
        from deepr.core.contracts import ExpertManifest, Gap

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value = ExpertManifest(
            expert_name="AI Strategy Expert",
            domain="ai",
            gaps=[Gap.create(topic="hiring signals and competitive strategy", ev_cost_ratio=2.0)],
        )
        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.shutil.which", return_value="/usr/bin/x"),
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "route-gaps", "AI Strategy Expert", "--json"])
            assert result.exit_code == 0
            import json

            payload = json.loads(result.output)
            assert payload["expert_name"] == "AI Strategy Expert"
            assert payload["routes"][0]["instrument"] == "primr"

    def test_scheduled_execute_waits_without_starting_gap_fill_engine(self, runner):
        from deepr.cli.commands.semantic.expert_gap_routes import (
            SCHEDULED_GAP_FILL_WAIT_KIND,
            SCHEDULED_GAP_FILL_WAIT_SCHEMA_VERSION,
        )
        from deepr.core.contracts import ExpertManifest, Gap
        from deepr.experts.gap_router import GapRoute

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value = ExpertManifest(
            expert_name="AI Strategy Expert",
            domain="ai",
            gaps=[Gap.create(topic="open model benchmark drift", ev_cost_ratio=2.0)],
        )
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )

        class ExplodingGapFillEngine:
            def __init__(self, *args, **kwargs):
                raise AssertionError("scheduled wait must not start gap-fill execution")

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", ExplodingGapFillEngine),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_gap"}
            mock_record.return_value = loop_run
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--scheduled", "--json"],
            )

        assert result.exit_code == 0
        import json

        payload = json.loads(result.output)
        assert payload["schema_version"] == SCHEDULED_GAP_FILL_WAIT_SCHEMA_VERSION
        assert payload["kind"] == SCHEDULED_GAP_FILL_WAIT_KIND
        assert payload["status"] == "waiting_for_capacity"
        assert payload["routes"][0]["topic"] == "open model benchmark drift"
        assert payload["next_actions"][0]["status"] == "wait"
        assert payload["loop_run"]["run_id"] == "loop_gap"

    def test_rejects_plan_model_without_plan(self, runner):
        result = runner.invoke(
            cli,
            ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--plan-model", "gpt-5.5"],
        )

        assert result.exit_code == 2
        assert "Use --plan-model with --plan." in result.output

    def test_rejects_negative_jitter_before_store_work(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            result = runner.invoke(
                cli,
                ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--jitter", "-1"],
            )

        assert result.exit_code == 2
        assert "--jitter must be non-negative." in result.output
        mock_store_class.assert_not_called()

    def test_execute_overlap_lock_records_skip_without_building_engine(self, runner):
        from deepr.backends.local_capacity import LocalCapacityObservation, LocalCapacityState
        from deepr.experts.gap_router import GapRoute
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value.top_gaps.return_value = [MagicMock()]
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )
        captured = {}

        class ExplodingGapFillEngine:
            def __init__(self, *args, **kwargs):
                raise AssertionError("overlap skip must not build gap-fill engine")

        @contextmanager
        def fake_lock(expert_name, verb):
            captured["lock"] = (expert_name, verb)
            yield False

        def fake_jitter(expert_name, max_seconds):
            captured["jitter"] = (expert_name, max_seconds)

        def fake_record(**kwargs):
            captured["loop_run_kwargs"] = kwargs
            return SimpleNamespace(
                to_dict=lambda: {
                    "run_id": "loop_gap_locked",
                    "status": kwargs["status"].value,
                    "stop_reason": kwargs["stop_reason"].value,
                }
            )

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", ExplodingGapFillEngine),
            patch("deepr.experts.loop_lock.apply_startup_jitter", fake_jitter),
            patch("deepr.experts.loop_lock.expert_verb_lock", fake_lock),
            patch("deepr.experts.loop_runs.record_loop_run", side_effect=fake_record),
            patch(
                "deepr.backends.local_capacity.probe_local_gpu_occupancy",
                return_value=LocalCapacityObservation(
                    state=LocalCapacityState.FREE,
                    source="test",
                    detail="local GPU capacity is free",
                ),
            ),
        ):
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "route-gaps",
                    "AI Strategy Expert",
                    "--execute",
                    "--local",
                    "--scheduled",
                    "--jitter",
                    "30",
                    "--yes",
                    "--json",
                ],
            )

        assert result.exit_code == 0, result.output
        import json

        payload = json.loads(result.output)
        assert payload["outcomes"][0]["status"] == "skipped"
        assert payload["outcomes"][0]["detail"] == "another route-gaps execution for this expert is already running"
        assert payload["total_cost"] == 0.0
        assert payload["loop_run"]["run_id"] == "loop_gap_locked"
        assert payload["loop_run"]["status"] == "waiting"
        assert payload["loop_run"]["stop_reason"] == "overlap_locked"
        assert captured["jitter"] == ("AI Strategy Expert", 30.0)
        assert captured["lock"] == ("AI Strategy Expert", "route-gaps")
        assert captured["loop_run_kwargs"]["status"] == LoopRunStatus.WAITING
        assert captured["loop_run_kwargs"]["stop_reason"] == LoopStopReason.OVERLAP_LOCKED
        assert captured["loop_run_kwargs"]["trigger"] == "scheduled"
        assert captured["loop_run_kwargs"]["capacity_source"] == "local"
        assert captured["loop_run_kwargs"]["budget_spent"] == 0.0

    def test_execute_records_completed_gap_fill_loop(self, runner):
        from deepr.experts.gap_router import GapRoute
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value.top_gaps.return_value = [MagicMock()]
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )
        outcome = SimpleNamespace(status="filled", topic=route.topic, absorbed=2, flagged=1, cost=0.17, detail="")

        class FakeResult:
            outcomes = [outcome]
            total_cost = 0.17

            def to_dict(self):
                return {
                    "expert_name": "AI Strategy Expert",
                    "outcomes": [{"topic": route.topic, "status": "filled"}],
                    "total_cost": 0.17,
                    "filled_count": 1,
                }

        class FakeGapFillEngine:
            def __init__(self, profile, *, spend_decision_fn=None):
                assert profile is expert
                assert spend_decision_fn is None

            async def execute(self, received_routes, **kwargs):
                assert received_routes == [route]
                assert kwargs["budget"] == 0.5
                assert kwargs["dry_run"] is False
                return FakeResult()

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            loop_run = MagicMock()
            loop_run.to_dict.return_value = {"run_id": "loop_gap_complete"}
            mock_record.return_value = loop_run
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "route-gaps",
                    "AI Strategy Expert",
                    "--execute",
                    "--api",
                    "--budget",
                    "0.50",
                    "--yes",
                    "--json",
                ],
            )

        assert result.exit_code == 0
        import json

        payload = json.loads(result.output)
        assert payload["loop_run"]["run_id"] == "loop_gap_complete"
        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.COMPLETED
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.VERIFIER_PASSED
        assert mock_record.call_args.kwargs["budget_spent"] == 0.17
        assert mock_record.call_args.kwargs["capacity_source"] == "api_metered"
        assert mock_record.call_args.kwargs["accepted_changes"] == 3

    def test_explicit_api_gap_fill_bypasses_automatic_value_gate(self, runner):
        from deepr.experts.gap_router import GapRoute

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value.top_gaps.return_value = [MagicMock()]
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )

        class FakeResult:
            outcomes = [
                SimpleNamespace(status="filled", topic=route.topic, absorbed=1, flagged=0, cost=0.17, detail="")
            ]
            total_cost = 0.17

            def to_dict(self):
                return {"outcomes": [], "total_cost": 0.17}

        class FakeGapFillEngine:
            def __init__(self, profile, *, spend_decision_fn=None):
                assert profile is expert
                assert spend_decision_fn is None

            async def execute(self, received_routes, **kwargs):
                assert received_routes == [route]
                return FakeResult()

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_record.return_value = MagicMock(to_dict=lambda: {"run_id": "loop_api"})
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--api", "--yes", "--json"],
            )

        assert result.exit_code == 0, result.output
        assert mock_record.call_args.kwargs["capacity_source"] == "api_metered"

    def test_execute_synthetic_plan_runs_on_prepaid_capacity(self, runner, monkeypatch):
        from deepr.backends.plan_quota.adapters import REGISTRY
        from deepr.experts.gap_router import GapRoute

        monkeypatch.setitem(REGISTRY, "claude", replace(REGISTRY["claude"], execution_block_reason=""))
        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value.top_gaps.return_value = [MagicMock()]
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )
        captured = {}

        class FakeResult:
            outcomes = [SimpleNamespace(status="filled", topic=route.topic, absorbed=1, flagged=0, cost=0.0, detail="")]
            total_cost = 0.0

            def to_dict(self):
                return {"outcomes": [], "total_cost": 0.0}

        class FakeGapFillEngine:
            def __init__(self, profile, *, research_fn=None, absorber=None):
                captured["research_fn"] = research_fn
                captured["absorber"] = absorber

            async def execute(self, received_routes, **kwargs):
                return FakeResult()

        for var in ("ANTHROPIC_API_KEY",):
            monkeypatch.delenv(var, raising=False)

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.report_absorber.ReportAbsorber", MagicMock()),
            patch("deepr.backends.plan_quota.PlanQuotaChatClient", lambda adapter, *, model=None: object()),
            patch(
                "deepr.backends.plan_quota.make_plan_quota_research_fn",
                lambda adapter, *, model=None, client=None: object(),
            ),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_record.return_value = MagicMock(to_dict=lambda: {"run_id": "loop_plan"})
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                ["expert", "route-gaps", "AI Strategy Expert", "--execute", "--plan", "claude", "--yes", "--json"],
            )

        assert result.exit_code == 0, result.output
        assert mock_record.call_args.kwargs["capacity_source"] == "plan_quota:claude"
        assert captured["research_fn"] is not None
        assert captured["absorber"] is not None

    def test_scheduled_execute_uses_auto_selected_plan_capacity(self, runner, monkeypatch):
        from deepr.experts.gap_router import GapRoute

        expert = MagicMock()
        expert.name = "AI Strategy Expert"
        expert.get_manifest.return_value.top_gaps.return_value = [MagicMock()]
        route = GapRoute(
            topic="open model benchmark drift",
            instrument="research",
            available=True,
            estimated_cost=0.25,
            rationale="general research",
            suggestion="",
            ev_cost_ratio=2.0,
        )
        captured = {}

        class PlanChoice:
            is_local = False
            is_plan_quota = True
            model = None
            plan_backend_id = "codex"
            reason = "plan-quota backend 'codex' (operator-admitted, quota-observed)"

        class FakeResult:
            outcomes = [SimpleNamespace(status="filled", topic=route.topic, absorbed=1, flagged=0, cost=0.0, detail="")]
            total_cost = 0.0

            def to_dict(self):
                return {"outcomes": [], "total_cost": 0.0}

        class FakeGapFillEngine:
            def __init__(self, profile, *, research_fn=None, absorber=None):
                assert profile is expert
                captured["research_fn"] = research_fn
                captured["absorber"] = absorber

            async def execute(self, received_routes, **kwargs):
                assert received_routes == [route]
                assert kwargs["dry_run"] is False
                return FakeResult()

        for var in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"):
            monkeypatch.delenv(var, raising=False)

        with (
            patch("deepr.experts.profile.ExpertStore") as mock_store_class,
            patch("deepr.experts.gap_router.GapRouter") as mock_router_class,
            patch("deepr.experts.gap_fill.GapFillEngine", FakeGapFillEngine),
            patch("deepr.experts.report_absorber.ReportAbsorber", MagicMock()),
            patch("deepr.backends.waterfall.choose_maintenance_backend", return_value=PlanChoice()) as mock_choose,
            patch("deepr.backends.plan_quota.PlanQuotaChatClient", lambda adapter, *, model=None: object()),
            patch(
                "deepr.backends.plan_quota.make_plan_quota_research_fn",
                lambda adapter, *, model=None, client=None: object(),
            ),
            patch("deepr.experts.loop_runs.record_loop_run") as mock_record,
        ):
            mock_record.return_value = MagicMock(to_dict=lambda: {"run_id": "loop_auto_plan"})
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            mock_router_class.return_value.route.return_value = [route]

            result = runner.invoke(
                cli,
                [
                    "expert",
                    "route-gaps",
                    "AI Strategy Expert",
                    "--execute",
                    "--scheduled",
                    "--yes",
                    "--json",
                ],
            )

        assert result.exit_code == 0, result.output
        mock_choose.assert_called_once_with("gap_fill")
        assert mock_record.call_args.kwargs["capacity_source"] == "plan_quota:codex"
        assert mock_record.call_args.kwargs["trigger"] == "scheduled"
        assert captured["research_fn"] is not None
        assert captured["absorber"] is not None

    def test_failed_gap_fill_records_tool_failure(self):
        from deepr.cli.commands.semantic.expert_gap_routes import _record_completed_gap_fill_loop
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        result = SimpleNamespace(
            total_cost=0.02,
            outcomes=[SimpleNamespace(status="failed", absorbed=0, flagged=0, detail="provider down")],
        )

        with patch("deepr.experts.loop_runs.record_loop_run") as mock_record:
            _record_completed_gap_fill_loop(
                "AI Strategy Expert", result, budget=0.5, scheduled=False, capacity_source="api_metered"
            )

        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.FAILED
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.TOOL_FAILURE
        assert mock_record.call_args.kwargs["rejected_changes"] == 1
        assert mock_record.call_args.kwargs["next_action"]["status"] == "inspect"
        assert mock_record.call_args.kwargs["capacity_source"] == "api_metered"

    def test_metered_deferred_gap_fill_records_capacity_wait(self):
        from deepr.cli.commands.semantic.expert_gap_routes import _record_completed_gap_fill_loop
        from deepr.experts.loop_runs import LoopRunStatus, LoopStopReason

        result = SimpleNamespace(
            total_cost=0.0,
            outcomes=[
                SimpleNamespace(
                    status="skipped",
                    absorbed=0,
                    flagged=0,
                    detail="metered deferred: value 0.010 below conserve hurdle 0.400; defer or use local",
                )
            ],
        )

        with patch("deepr.experts.loop_runs.record_loop_run") as mock_record:
            _record_completed_gap_fill_loop(
                "AI Strategy Expert", result, budget=0.5, scheduled=False, capacity_source="api_metered"
            )

        assert mock_record.call_args.kwargs["status"] == LoopRunStatus.WAITING
        assert mock_record.call_args.kwargs["stop_reason"] == LoopStopReason.CAPACITY_UNAVAILABLE
        assert mock_record.call_args.kwargs["next_action"]["status"] == "deferred_for_value"
        assert "--api" in mock_record.call_args.kwargs["next_action"]["command"]


class TestExpertExportSkillCommand:
    """Test 'expert export-skill' command (agentskills.io distribution)."""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def test_help(self, runner):
        result = runner.invoke(cli, ["expert", "export-skill", "--help"])
        assert result.exit_code == 0
        assert "skill" in result.output.lower()

    def test_requires_name(self, runner):
        result = runner.invoke(cli, ["expert", "export-skill"])
        assert result.exit_code != 0

    def test_nonexistent_expert(self, runner):
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "export-skill", "Ghost"])
            assert result.exit_code == 2
            assert "not found" in result.output.lower()

    def test_print_only_emits_skill_md(self, runner):
        from deepr.experts.profile import ExpertProfile

        expert = ExpertProfile(name="AI Strategy Expert", vector_store_id="vs", description="d", domain="ai")
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "export-skill", "AI Strategy Expert", "--print"])
            assert result.exit_code == 0
            assert 'name: "deepr-expert-ai-strategy-expert"' in result.output
            assert "deepr_query_expert" in result.output

    def test_writes_file_to_output_dir(self, runner, tmp_path):
        from deepr.experts.profile import ExpertProfile

        expert = ExpertProfile(name="AI Strategy Expert", vector_store_id="vs", description="d", domain="ai")
        out = tmp_path / "myskill"
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = expert
            mock_store_class.return_value = mock_store
            result = runner.invoke(cli, ["expert", "export-skill", "AI Strategy Expert", "-o", str(out)])
            assert result.exit_code == 0
            assert (out / "deepr-expert-ai-strategy-expert" / "SKILL.md").exists()


class TestExpertDeleteCommand:
    """Test 'expert delete' command."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_expert_delete_help(self, runner):
        """Test that 'expert delete' help works."""
        result = runner.invoke(cli, ["expert", "delete", "--help"])
        assert result.exit_code == 0

    def test_expert_delete_requires_name(self, runner):
        """Test that 'expert delete' requires a name argument."""
        result = runner.invoke(cli, ["expert", "delete"])
        assert result.exit_code != 0

    def test_expert_delete_accepts_yes_flag(self, runner):
        """Test that 'expert delete' accepts --yes/-y flag."""
        result = runner.invoke(cli, ["expert", "delete", "--help"])
        output = result.output.lower()
        assert "--yes" in output or "-y" in output

    def test_expert_delete_handles_nonexistent_expert(self, runner):
        """Test that 'expert delete' handles nonexistent expert."""
        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = None
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "delete", "Nonexistent", "--yes"])

            assert result.exit_code == 2
            assert "not found" in result.output.lower()

    def test_expert_delete_with_yes_flag(self, runner):
        """Test that 'expert delete' with --yes skips confirmation."""
        from datetime import UTC, datetime

        from deepr.experts.profile import ExpertProfile

        mock_expert = ExpertProfile(
            name="Delete Me", vector_store_id="vs_delete", total_documents=5, updated_at=datetime.now(UTC)
        )

        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = mock_expert
            mock_store.delete.return_value = True
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "delete", "Delete Me", "--yes"])

            # Should not prompt for confirmation
            assert "delete expert?" not in result.output.lower()
            assert "[ok]" in result.output.lower() or "deleted" in result.output.lower()

    def test_expert_delete_shows_vector_store_cleanup(self, runner):
        """Test that delete command mentions vector store cleanup."""
        from datetime import UTC, datetime

        from deepr.experts.profile import ExpertProfile

        mock_expert = ExpertProfile(
            name="Test Expert", vector_store_id="vs_test123", total_documents=5, updated_at=datetime.now(UTC)
        )

        with patch("deepr.experts.profile.ExpertStore") as mock_store_class:
            mock_store = MagicMock()
            mock_store.load.return_value = mock_expert
            mock_store.delete.return_value = True
            mock_store_class.return_value = mock_store

            result = runner.invoke(cli, ["expert", "delete", "Test Expert", "--yes"])

            output = result.output.lower()
            # Should mention how to delete vector store
            assert "knowledge" in output or "vector" in output
            assert "vs_test123" in result.output


class TestSemanticCommandsIntegration:
    """Test that semantic commands include expert."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_research_command_exists(self, runner):
        """Test that 'research' semantic command exists."""
        result = runner.invoke(cli, ["research", "--help"])
        assert result.exit_code == 0

    def test_learn_command_exists(self, runner):
        """Test that 'learn' semantic command exists."""
        result = runner.invoke(cli, ["learn", "--help"])
        assert result.exit_code == 0

    def test_team_command_exists(self, runner):
        """Test that 'team' semantic command exists."""
        result = runner.invoke(cli, ["team", "--help"])
        assert result.exit_code == 0

    def test_top_level_help_shows_semantic_commands(self, runner):
        """Test that top-level help shows semantic commands."""
        result = runner.invoke(cli, ["--help"])
        output = result.output.lower()

        # Should show semantic commands
        assert "research" in output
        assert "learn" in output
        assert "team" in output
        assert "expert" in output


class TestKnowledgeAliases:
    """Test that knowledge alias works."""

    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()

    def test_knowledge_alias_exists(self, runner):
        """Test that 'knowledge' is an alias for 'vector'."""
        result = runner.invoke(cli, ["knowledge", "--help"])
        assert result.exit_code == 0
        assert "knowledge" in result.output.lower() or "vector" in result.output.lower()

    def test_knowledge_has_same_subcommands_as_vector(self, runner):
        """Test that knowledge has same subcommands as vector."""
        vector_result = runner.invoke(cli, ["vector", "--help"])
        knowledge_result = runner.invoke(cli, ["knowledge", "--help"])

        # Should have similar help text
        assert "list" in knowledge_result.output.lower()
        assert "create" in knowledge_result.output.lower()
        assert "delete" in knowledge_result.output.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
