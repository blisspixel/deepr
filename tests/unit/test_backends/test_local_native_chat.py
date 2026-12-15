"""Unit tests for native Ollama /api/chat adapter on ollama_chat_client."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from deepr.backends import local
from deepr.backends.local_native_chat import (
    DEFAULT_LOCAL_NUM_CTX,
    NativeOllamaChatCompletions,
    build_native_ollama_chat_payload,
    parse_native_ollama_chat_response,
)


def test_build_native_payload_enforces_num_ctx_and_disables_thinking_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DEEPR_LOCAL_NUM_CTX", raising=False)
    payload = build_native_ollama_chat_payload(
        model="qwen3.6:27b",
        messages=[{"role": "user", "content": "Extract claims"}],
        keep_alive="30m",
        temperature=0.1,
        max_tokens=1024,
        response_format={"type": "json_object"},
    )
    assert payload["model"] == "qwen3.6:27b"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["keep_alive"] == "30m"
    assert payload["format"] == "json"
    assert payload["options"]["num_ctx"] == DEFAULT_LOCAL_NUM_CTX
    assert payload["options"]["num_predict"] == 1024
    assert payload["options"]["temperature"] == pytest.approx(0.1)


def test_build_native_payload_respects_env_and_explicit_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPR_LOCAL_NUM_CTX", "32768")
    payload = build_native_ollama_chat_payload(
        model="qwen3.6:27b",
        messages=[{"role": "user", "content": [{"type": "text", "text": "Hello"}]}],
        keep_alive="10m",
        extra_body={"think": True, "keep_alive": "5m", "options": {"num_ctx": 8192}},
        response_format={"type": "json_schema", "json_schema": {"schema": {"type": "object"}}},
    )
    assert payload["think"] is True
    assert payload["keep_alive"] == "5m"
    assert payload["options"]["num_ctx"] == 8192
    assert payload["format"] == {"type": "object"}
    assert payload["messages"] == [{"role": "user", "content": "Hello"}]


def test_parse_native_ollama_chat_response_maps_content_usage_and_finish_reason() -> None:
    completion = parse_native_ollama_chat_response(
        {
            "model": "qwen3.6:27b",
            "created_at": "2026-12-15T00:00:00Z",
            "message": {"role": "assistant", "content": '{"claims": []}'},
            "done_reason": "stop",
            "prompt_eval_count": 412,
            "eval_count": 38,
        },
        requested_model="qwen3.6:27b",
    )
    assert completion.choices[0].message.content == '{"claims": []}'
    assert completion.choices[0].finish_reason == "stop"
    assert completion.usage is not None
    assert completion.usage.prompt_tokens == 412
    assert completion.usage.completion_tokens == 38
    assert completion.usage.total_tokens == 450


@pytest.mark.asyncio
async def test_native_ollama_chat_completions_posts_to_api_chat_and_rejects_stream() -> None:
    posted: list[tuple[str, dict[str, Any]]] = []

    class _FakeHttpClient:
        async def post(self, url: str, *, json: dict[str, Any]) -> Any:
            posted.append((url, json))
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {
                    "model": json["model"],
                    "message": {"role": "assistant", "content": "OK"},
                    "done_reason": "stop",
                    "prompt_eval_count": 10,
                    "eval_count": 2,
                },
            )

    completions = NativeOllamaChatCompletions(
        base_url="http://127.0.0.1:11434",
        http_client=_FakeHttpClient(),
        keep_alive="30m",
    )
    result = await completions.create(model="qwen3.6:27b", messages=[{"role": "user", "content": "Reply OK"}])
    assert result.choices[0].message.content == "OK"
    assert posted[0][0] == "http://127.0.0.1:11434/api/chat"
    assert posted[0][1]["think"] is False
    assert posted[0][1]["options"]["num_ctx"] == DEFAULT_LOCAL_NUM_CTX

    with pytest.raises(ValueError, match="Streaming is not supported"):
        await completions.create(model="qwen3.6:27b", messages=[], stream=True)


def test_real_ollama_chat_client_binds_native_chat_namespace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    client = local.ollama_chat_client()
    assert isinstance(client.chat.completions, NativeOllamaChatCompletions)
    assert client.chat.completions._endpoint == "http://127.0.0.1:11434/api/chat"
