"""Read the same fixed, versioned skill through the public MCP contract."""

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

from deepr.mcp import protocol_modern as pm
from deepr.mcp.protocol_dispatch import dispatch_protocol_method, registered_method_names

META = {"_meta": {pm.META_PROTOCOL_VERSION: pm.MODERN_PROTOCOL_VERSION, pm.META_CLIENT_CAPABILITIES: {}}}
BASE = "skill://deepr-research/"
PLUGIN = Path(__file__).resolve().parents[3] / "packages/deepr-agent-plugin"


@pytest.mark.asyncio
async def test_published_skill_matches_every_plugin_file_and_frontmatter():
    server = MagicMock()

    async def call(method, **params):
        return await dispatch_protocol_method(server, method, dict(META, **params))

    cap = (await call("server/discover"))["capabilities"]
    assert cap["extensions"] == {
        "io.modelcontextprotocol/skills": {},
        "io.modelcontextprotocol/tasks": {},
    }
    assert {"skills/list", "skills/get"} <= set(registered_method_names())
    listed = await call("skills/list")
    (entry,) = listed["skills"]
    fetched = await call("skills/get", uri=BASE + "SKILL.md")
    assert fetched["skill"] == entry
    assert entry["uri"] == BASE + "SKILL.md"
    for result in (listed, fetched):
        assert result["resultType"] == "complete" and result["ttlMs"] > 0 and result["cacheScope"] == "public"
    source = PLUGIN / "skills/deepr-research"
    assert entry["frontmatter"] == yaml.safe_load((source / "SKILL.md").read_text().split("---\n", 2)[1])
    expected = {BASE + f.relative_to(source).as_posix(): f.read_bytes() for f in source.rglob("*.md")}
    assert len(entry["resources"]) == len(expected)
    assert {r["uri"] for r in entry["resources"]} == expected.keys()
    for resource in entry["resources"]:
        uri = resource["uri"]
        (content,) = (await call("resources/read", uri=uri))["contents"]
        assert content["mimeType"] == "text/markdown" and content["uri"] == uri
        raw = content["text"].encode()
        assert raw == expected[uri]
        assert resource == {"uri": uri, "size": len(raw), "digest": "sha256:" + hashlib.sha256(raw).hexdigest()}
    assert not server.mock_calls


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,params,code",
    [
        ("skills/list", {}, -32601),
        ("skills/get", {"uri": BASE + "SKILL.md"}, -32601),
        ("skills/list", dict(META, cursor="unissued"), -32602),
        ("skills/get", dict(META, uri=BASE + "references/capability_boundary.md"), -32602),
        ("skills/get", dict(META, uri=[]), -32602),
        ("resources/read", dict(META, uri=BASE + "../SKILL.md"), -32602),
    ],
)
async def test_rejects_legacy_methods_and_unknown_skill_identifiers(method, params, code):
    with pytest.raises(pm.JsonRpcProtocolError) as error:
        await dispatch_protocol_method(MagicMock(), method, params)
    assert error.value.code == code


@pytest.mark.parametrize("method", ["skills/list", "skills/get"])
def test_http_scoped_accounting_treats_skill_reads_as_resources(method):
    from deepr.mcp.protocol_compat import HttpMessage
    from deepr.mcp.transport.http_scoped import scoped_operation_parts

    assert scoped_operation_parts(HttpMessage(method=method, params={"_scoped_key": "ignored"})) == (method, {}, None)
