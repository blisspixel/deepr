"""Web API route for expert loop-status rollups."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request

from deepr.experts.dashboard_telemetry import build_expert_dashboard_telemetry
from deepr.experts.loop_status_rollup import build_loop_status_rollup
from deepr.experts.profile_store import ExpertStore
from deepr.utils.security import is_contained_path
from deepr.web.expert_handoff_api import register_expert_handoff_api
from deepr.web.expert_v2_api import register_expert_v2_api

_CAMPAIGN_MANIFEST_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json$")


def _find_campaign_manifest(campaigns_dir: Path, filename: str) -> Path | None:
    """Resolve an existing non-symlink JSON manifest inside ``campaigns_dir`` by listing entries."""
    if campaigns_dir.is_symlink() or not campaigns_dir.is_dir():
        return None
    root = campaigns_dir.resolve()
    for entry in root.iterdir():
        if entry.name == filename and not entry.is_symlink() and entry.is_file():
            resolved = entry.resolve()
            if is_contained_path(resolved, root):
                return resolved
    return None


def _register_campaign_status_route(app: Flask, experts_dir: Path, logger: logging.Logger) -> None:
    """Register strictly read-only $0 campaign receipt endpoint (never launches workers)."""

    @app.route("/api/fleet/campaign-status", methods=["GET"])
    def get_fleet_campaign_status():
        from deepr.config import runtime_data_path
        from deepr.experts.campaign_receipt import build_campaign_receipt, load_campaign_manifest

        raw_manifest = str(request.args.get("manifest") or "").strip()
        if ".." in raw_manifest or _CAMPAIGN_MANIFEST_NAME_RE.fullmatch(raw_manifest) is None:
            return jsonify({"error": "Query parameter 'manifest' must be a .json filename under campaigns/."}), 400
        matched = _find_campaign_manifest(runtime_data_path("campaigns"), raw_manifest)
        if matched is None:
            return jsonify({"error": "Campaign manifest not found."}), 404
        try:
            manifest = load_campaign_manifest(matched)
            wave_raw = request.args.get("wave")
            wave_filter = int(wave_raw) if wave_raw else None
            status_filter = str(request.args.get("status") or "").strip() or None
            receipt = build_campaign_receipt(
                manifest,
                experts_root=experts_dir,
                include_private_paths=False,
                wave_filter=wave_filter,
                status_filter=status_filter,
            )
            return jsonify(receipt)
        except ValueError as exc:
            logger.warning("Invalid campaign status request: %s", exc)
            return jsonify({"error": "Invalid campaign manifest or filter."}), 400
        except Exception as exc:
            logger.error("Error computing campaign status: %s", exc)
            return jsonify({"error": "Internal server error"}), 500


def register_expert_loop_status_api(
    app: Flask,
    experts_dir: Path,
    decode_expert_name: Callable[[str], tuple[str, Any]],
    safe_int: Callable[[Any, int], int],
    max_query_limit: int,
    logger: logging.Logger,
) -> None:
    """Register read-only loop-status rollup routes."""

    @app.route("/api/experts/<name>/loop-status", methods=["GET"])
    def get_expert_loop_status_rollup(name: str):
        try:
            decoded_name, err = decode_expert_name(name)
            if err:
                return err

            route_limit = min(max_query_limit, 100)
            limit = min(max(safe_int(request.args.get("limit", 20), 20), 1), route_limit)
            store = ExpertStore(str(experts_dir))
            profile = store.load(decoded_name)
            if not profile:
                return jsonify({"error": "Expert not found"}), 404

            resolved_name = getattr(profile, "name", decoded_name) or decoded_name
            rollup = build_loop_status_rollup(str(resolved_name), limit=limit)
            rollup["expert_state"] = build_expert_dashboard_telemetry(profile)
            return jsonify({"loop_status": rollup})
        except ImportError:
            return jsonify({"error": "Expert system not available"}), 404
        except Exception as exc:
            logger.error("Error getting loop status for expert %s: %s", name, exc)
            return jsonify({"error": "Internal server error"}), 500


def register_expert_read_apis(
    app: Flask,
    experts_dir: Path,
    decode_expert_name: Callable[[str], tuple[str, Any]],
    safe_int: Callable[[Any, int], int],
    max_query_limit: int,
    logger: logging.Logger,
) -> None:
    """Register read-only expert state API routes."""
    register_expert_loop_status_api(app, experts_dir, decode_expert_name, safe_int, max_query_limit, logger)
    _register_campaign_status_route(app, experts_dir, logger)
    register_expert_handoff_api(app, experts_dir, decode_expert_name, safe_int, max_query_limit, logger)
    from deepr.web.capacity_readiness_api import register_capacity_readiness_api
    from deepr.web.expert_formation_api import register_expert_formation_api

    register_expert_formation_api(app, decode_expert_name, logger)
    register_capacity_readiness_api(app, logger)
    register_expert_v2_api(app, decode_expert_name, logger)
