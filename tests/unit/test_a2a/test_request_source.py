"""A2A refuses requests that a web page, not an agent client, would send."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import MagicMock

import pytest

from deepr.a2a.server import A2AServer
from deepr.a2a.task_manager import TaskManager

BODY = '{"skill":"deepr_research","input":"hello"}'


class _Writer:
    def __init__(self) -> None:
        self.buf = bytearray()

    def write(self, data: bytes) -> None:
        self.buf.extend(data)

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        return None

    async def wait_closed(self) -> None:
        return None


def _server(*, token: str | None) -> tuple[A2AServer, TaskManager]:
    card = MagicMock()
    card.to_dict.return_value = {"name": "test-agent"}
    tasks = TaskManager()
    server = A2AServer(
        card_generator=card,
        task_manager=tasks,
        auth_token=token,
        allow_unauthenticated_loopback=token is None,
    )
    return server, tasks


async def _send(
    server: A2AServer, *, method: str = "POST", path: str = "/tasks", headers: list[str]
) -> tuple[int, dict]:
    body = BODY if method == "POST" else ""
    lines = [f"{method} {path} HTTP/1.1", *headers, f"Content-Length: {len(body)}", "", body]
    reader = asyncio.StreamReader()
    reader.feed_data("\r\n".join(lines).encode())
    reader.feed_eof()
    writer = _Writer()
    await server._handle_connection(reader, writer)  # type: ignore[arg-type]
    head, _, payload = writer.buf.decode().partition("\r\n\r\n")
    return int(head.split()[1]), json.loads(payload)


@pytest.mark.asyncio
@pytest.mark.parametrize("token", [None, "secret-123"])
@pytest.mark.parametrize(
    "origin",
    ["https://evil.example.com", "null", "http://localhost.evil.example.com", "http://evil.example.com\\@localhost"],
)
async def test_cross_site_origin_creates_no_task(token, origin):
    server, tasks = _server(token=token)
    headers = ["Host: 127.0.0.1:8080", f"Origin: {origin}"]
    if token:
        headers.append(f"Authorization: Bearer {token}")

    status, body = await _send(server, headers=headers)

    assert status == 403
    assert body == {"error": "Origin not allowed"}
    assert len(tasks._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("host", ["attacker.example.com:8080", "attacker.example.com", "192.168.1.20:8080"])
@pytest.mark.parametrize(("method", "path"), [("POST", "/tasks"), ("GET", "/.well-known/agent.json")])
async def test_open_loopback_refuses_a_rebound_host(host, method, path):
    server, tasks = _server(token=None)

    status, body = await _send(server, method=method, path=path, headers=[f"Host: {host}"])

    assert status == 403
    assert body == {"error": "Host not allowed"}
    assert len(tasks._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        [],
        ["Host: 127.0.0.1:8080"],
        ["Host: localhost:8080"],
        ["Host: [::1]:8080"],
        ["host: LOCALHOST:8080", "origin: http://localhost:8080"],
    ],
)
async def test_open_loopback_still_serves_local_agent_clients(headers):
    server, tasks = _server(token=None)

    status, _body = await _send(server, headers=headers)

    assert status == 201
    assert len(tasks._tasks) == 1


@pytest.mark.asyncio
async def test_token_protected_server_accepts_a_proxied_host_name():
    server, tasks = _server(token="secret-123")

    status, _body = await _send(
        server, headers=["Host: agents.internal.example:8443", "Authorization: Bearer secret-123"]
    )

    assert status == 201
    assert len(tasks._tasks) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        ["Host: 127.0.0.1:8080", "Host: attacker.example.com"],
        ["Host: attacker.example.com", "Host: 127.0.0.1:8080"],
        ["Host: 127.0.0.1:8080", "Origin: http://localhost:1", "Origin: https://evil.example.com"],
    ],
)
async def test_repeated_source_headers_are_refused(headers):
    server, tasks = _server(token=None)

    status, _body = await _send(server, headers=headers)

    assert status == 403
    assert len(tasks._tasks) == 0
