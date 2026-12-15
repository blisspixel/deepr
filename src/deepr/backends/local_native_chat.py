"""Native Ollama ``/api/chat`` adapter for OpenAI-shaped local chat clients.

Ollama's OpenAI-compatible ``/v1/chat/completions`` endpoint ignores
``options.num_ctx`` and ``think: false`` on modern reasoning and long-context
models (for example Qwen 3.6 27B with a 262K default context). That causes
Ollama to allocate oversized KV caches that spill off 24 GB GPUs onto CPU RAM
and lets thinking models spend the entire output budget on hidden reasoning
tokens while returning an empty ``content`` string.

Routing ``client.chat.completions.create(...)`` to Ollama's native
``/api/chat`` endpoint over the same cloud-disable-guarded loopback HTTP client
fixes both issues in one owning seam while preserving the exact OpenAI SDK
response shape expected across Deepr.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

DEFAULT_LOCAL_NUM_CTX = 16_384


def default_local_num_ctx() -> int:
    """Resolve the default local context window from ``DEEPR_LOCAL_NUM_CTX``."""
    raw = os.getenv("DEEPR_LOCAL_NUM_CTX", "").strip()
    if not raw:
        return DEFAULT_LOCAL_NUM_CTX
    try:
        parsed = int(raw)
    except ValueError:
        return DEFAULT_LOCAL_NUM_CTX
    return max(1024, parsed)


@dataclass(frozen=True)
class LocalChatMessage:
    """OpenAI-compatible assistant message returned by native Ollama chat."""

    role: str
    content: str
    tool_calls: list[Any] = field(default_factory=list)


@dataclass(frozen=True)
class LocalChatChoice:
    """OpenAI-compatible single choice wrapper."""

    index: int
    message: LocalChatMessage
    finish_reason: str


@dataclass(frozen=True)
class LocalChatUsage:
    """OpenAI-compatible token usage counters derived from native Ollama fields."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass(frozen=True)
class LocalChatCompletion:
    """OpenAI-compatible completion object returned by ``completions.create``."""

    id: str
    model: str
    choices: tuple[LocalChatChoice, ...]
    usage: LocalChatUsage | None = None


def _map_response_format(response_format: Any) -> Any | None:
    """Translate OpenAI ``response_format`` into Ollama's native ``format`` field."""
    if not isinstance(response_format, dict):
        return None
    kind = str(response_format.get("type") or "").strip().lower()
    if kind == "json_object":
        return "json"
    if kind == "json_schema":
        schema_block = response_format.get("json_schema")
        if isinstance(schema_block, dict) and isinstance(schema_block.get("schema"), dict):
            return schema_block["schema"]
        return "json"
    return None


def _normalize_messages(messages: Any) -> list[dict[str, Any]]:
    """Coerce message inputs into native Ollama ``{role, content}`` dicts."""
    normalized: list[dict[str, Any]] = []
    for item in messages or ():
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user")
        raw_content = item.get("content", "")
        if isinstance(raw_content, list):
            parts = [
                str(part.get("text", ""))
                for part in raw_content
                if isinstance(part, dict) and part.get("type") in (None, "text")
            ]
            content = "\n".join(p for p in parts if p)
        else:
            content = str(raw_content or "")
        normalized.append({"role": role, "content": content})
    return normalized


def build_native_ollama_chat_payload(
    *,
    model: str,
    messages: Any,
    keep_alive: str,
    temperature: float | None = None,
    top_p: float | None = None,
    max_tokens: int | None = None,
    max_completion_tokens: int | None = None,
    stop: str | list[str] | None = None,
    seed: int | None = None,
    response_format: Any = None,
    extra_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build an Ollama ``/api/chat`` JSON body from OpenAI-style parameters."""
    extra = dict(extra_body) if isinstance(extra_body, dict) else {}
    raw_options = extra.pop("options", None)
    options: dict[str, Any] = {"num_ctx": default_local_num_ctx()}
    if isinstance(raw_options, dict):
        options.update(raw_options)

    if temperature is not None:
        options.setdefault("temperature", temperature)
    if top_p is not None:
        options.setdefault("top_p", top_p)
    if seed is not None:
        options.setdefault("seed", int(seed))

    predict_cap = max_completion_tokens if max_completion_tokens is not None else max_tokens
    if predict_cap is not None and int(predict_cap) > 0:
        options.setdefault("num_predict", int(predict_cap))

    if isinstance(stop, str) and stop:
        options.setdefault("stop", [stop])
    elif isinstance(stop, list) and stop:
        options.setdefault("stop", [str(item) for item in stop if item])

    think_value = extra.pop("think", False)
    resolved_keep_alive = extra.pop("keep_alive", keep_alive)

    payload: dict[str, Any] = {
        "model": model,
        "messages": _normalize_messages(messages),
        "stream": False,
        "think": bool(think_value),
        "keep_alive": resolved_keep_alive,
        "options": options,
    }
    fmt = _map_response_format(response_format)
    if fmt is not None:
        payload["format"] = fmt
    elif "format" in extra:
        payload["format"] = extra.pop("format")
    return payload


def parse_native_ollama_chat_response(data: dict[str, Any], *, requested_model: str) -> LocalChatCompletion:
    """Convert Ollama ``/api/chat`` JSON into an OpenAI-compatible completion."""
    raw_msg = data.get("message")
    msg_dict = raw_msg if isinstance(raw_msg, dict) else {}
    role = str(msg_dict.get("role") or "assistant")
    content = str(msg_dict.get("content") or "")

    done_reason = str(data.get("done_reason") or "").strip().lower()
    if done_reason in {"length", "max_tokens"}:
        finish_reason = "length"
    elif done_reason:
        finish_reason = done_reason
    else:
        finish_reason = "stop"

    prompt_eval = data.get("prompt_eval_count")
    eval_count = data.get("eval_count")
    usage: LocalChatUsage | None = None
    if isinstance(prompt_eval, int) and not isinstance(prompt_eval, bool):
        completion_tokens = int(eval_count) if isinstance(eval_count, int) and not isinstance(eval_count, bool) else 0
        usage = LocalChatUsage(
            prompt_tokens=int(prompt_eval),
            completion_tokens=completion_tokens,
            total_tokens=int(prompt_eval) + completion_tokens,
        )

    model_name = str(data.get("model") or requested_model)
    created = str(data.get("created_at") or "")
    return LocalChatCompletion(
        id=f"ollama-{created}" if created else "ollama-local",
        model=model_name,
        choices=(
            LocalChatChoice(
                index=0,
                message=LocalChatMessage(role=role, content=content),
                finish_reason=finish_reason,
            ),
        ),
        usage=usage,
    )


class NativeOllamaChatCompletions:
    """Async ``client.chat.completions`` surface backed by native ``/api/chat``."""

    def __init__(self, *, base_url: str, http_client: Any, keep_alive: str) -> None:
        self._endpoint = f"{base_url.rstrip('/')}/api/chat"
        self._http_client = http_client
        self._keep_alive = keep_alive

    async def create(
        self,
        *,
        model: str,
        messages: Any,
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
        stop: str | list[str] | None = None,
        seed: int | None = None,
        response_format: Any = None,
        extra_body: dict[str, Any] | None = None,
        stream: bool = False,
        **_ignored: Any,
    ) -> LocalChatCompletion:
        if stream:
            raise ValueError("Streaming is not supported on the local native Ollama chat client.")
        payload = build_native_ollama_chat_payload(
            model=model,
            messages=messages,
            keep_alive=self._keep_alive,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            stop=stop,
            seed=seed,
            response_format=response_format,
            extra_body=extra_body,
        )
        response = await self._http_client.post(self._endpoint, json=payload)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Owned local Ollama /api/chat response must be a JSON object.")
        return parse_native_ollama_chat_response(data, requested_model=model)


class NativeOllamaChatNamespace:
    """Namespace providing ``client.chat.completions``."""

    def __init__(self, *, base_url: str, http_client: Any, keep_alive: str) -> None:
        self.completions = NativeOllamaChatCompletions(
            base_url=base_url,
            http_client=http_client,
            keep_alive=keep_alive,
        )


__all__ = [
    "DEFAULT_LOCAL_NUM_CTX",
    "LocalChatChoice",
    "LocalChatCompletion",
    "LocalChatMessage",
    "LocalChatUsage",
    "NativeOllamaChatCompletions",
    "NativeOllamaChatNamespace",
    "build_native_ollama_chat_payload",
    "default_local_num_ctx",
    "parse_native_ollama_chat_response",
]
