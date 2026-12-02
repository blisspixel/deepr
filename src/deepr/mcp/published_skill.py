"""Read-only MCP Skills extension for the packaged research instructions."""

from __future__ import annotations

import hashlib
from typing import Any

from deepr.mcp.protocol_modern import INVALID_PARAMS_CODE, JsonRpcProtocolError
from deepr.skills.bundled_research import RESEARCH_SKILL_NAME, research_skill_bytes
from deepr.skills.contract import parse_skill_frontmatter

_BASE_URI = f"skill://{RESEARCH_SKILL_NAME}/"
_ENTRY_URI = _BASE_URI + "SKILL.md"


def _entry() -> dict[str, Any]:
    contents = research_skill_bytes()
    fields, error = parse_skill_frontmatter(contents["SKILL.md"].decode("utf-8"))
    if error:
        raise ValueError(f"Invalid bundled research skill: {error}")
    return {
        "uri": _ENTRY_URI,
        "frontmatter": fields,
        "resources": [
            {"uri": _BASE_URI + name, "size": len(raw), "digest": "sha256:" + hashlib.sha256(raw).hexdigest()}
            for name, raw in contents.items()
        ],
    }


def list_skills(params: dict[str, Any]) -> dict[str, Any]:
    if "cursor" in params:
        raise JsonRpcProtocolError(INVALID_PARAMS_CODE, "Unknown skills cursor")
    return {"skills": [_entry()]}


def get_skill(params: dict[str, Any]) -> dict[str, Any]:
    if params.get("uri") != _ENTRY_URI:
        raise JsonRpcProtocolError(INVALID_PARAMS_CODE, "Unknown skill URI")
    return {"skill": _entry()}


def read_skill_file(uri: str) -> dict[str, Any]:
    # Only fixed, packaged names can select bytes. The request is never a filesystem path.
    raw = research_skill_bytes().get(uri.removeprefix(_BASE_URI)) if uri.startswith(_BASE_URI) else None
    if raw is None:
        raise JsonRpcProtocolError(INVALID_PARAMS_CODE, "Unknown skill resource", data={"uri": uri})
    return {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": raw.decode("utf-8")}]}
