"""Decode current Google Interactions objects without submitting any jobs."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai.interactions import Interaction

from deepr.providers.gemini_provider import GeminiProvider


@pytest.fixture
def provider():
    instance = GeminiProvider.__new__(GeminiProvider)
    instance.client = MagicMock()
    instance._cleanup_file_search_store = AsyncMock()
    instance.deep_research_cost_estimate = 5.0
    instance._deep_research_jobs = {"job": {"status": "in_progress", "file_store_name": "store"}}
    return instance


async def test_final_model_step_owns_the_report_and_its_citations(provider):
    provider.client.interactions.get.return_value = Interaction.model_validate(
        {
            "id": "job",
            "status": "completed",
            "steps": [
                {"type": "user_input", "content": [{"type": "text", "text": "Prompt"}]},
                {
                    "type": "model_output",
                    "content": [
                        {
                            "type": "text",
                            "text": "Draft",
                            "annotations": [{"type": "url_citation", "url": "https://example.org/draft"}],
                        }
                    ],
                },
                {"type": "google_search_call", "id": "q", "arguments": {"queries": ["first", "second"]}},
                {
                    "type": "model_output",
                    "content": [
                        {
                            "type": "text",
                            "text": "Final report",
                            "annotations": [
                                {"type": "url_citation", "url": "https://example.org/current", "title": "Current"},
                                {"type": "url_citation", "url": "javascript:noop"},
                            ],
                        },
                    ],
                },
                {"type": "model_output", "content": [{"type": "text", "text": "Limits"}]},
            ],
        }
    )
    response = await provider.get_status("job")
    assert response.status == "completed"
    assert response.output[0]["content"][0]["text"] == "Final report\nLimits"
    assert response.metadata["citations"] == [{"url": "https://example.org/current", "title": "Current"}]
    assert provider._deep_research_jobs["job"]["search_queries_count"] == 2
    provider._cleanup_file_search_store.assert_awaited_once_with("store")


async def test_output_text_without_steps(provider):
    # The current SDK derives output_text from steps. A text-only response
    # from a wrapper therefore needs a standalone object to exercise this path.
    provider.client.interactions.get.return_value = SimpleNamespace(status="completed", output_text="Final")
    result = await provider.get_status("job")
    assert result.output[0]["content"][0]["text"] == "Final"


@pytest.mark.parametrize(
    "status", ["cancelled", "incomplete", "budget_exceeded", "requires_action", "requires_continuation"]
)
async def test_unattended_continuation_and_terminal_states_stop_polling(provider, status):
    provider.client.interactions.get.return_value = Interaction(id="job", status=status)
    for _ in range(2):
        result = await provider.get_status("job")
        assert result.status == "failed"
        assert status in result.error
    provider.client.interactions.get.assert_called_once_with("job")
    provider.client.interactions.create.assert_not_called()
    provider._cleanup_file_search_store.assert_awaited_once_with("store")


async def test_completed_without_answer_cannot_return_a_draft(provider):
    provider.client.interactions.get.return_value = Interaction.model_validate(
        {
            "id": "job",
            "status": "completed",
            "steps": [
                {"type": "model_output", "content": [{"type": "text", "text": "Draft"}]},
                {"type": "google_search_call", "id": "q", "arguments": {"queries": ["unfinished"]}},
            ],
        }
    )
    result = await provider.get_status("job")
    assert result.status == "failed"
    assert result.output is None
    provider._cleanup_file_search_store.assert_awaited_once_with("store")
