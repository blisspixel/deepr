"""Read-only local text and image readiness web API route (#482)."""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify

from deepr.backends.local_readiness import collect_local_readiness


def _is_demo_mode() -> bool:
    return os.environ.get("DEEPR_DEMO", "").strip().lower() in ("1", "true", "yes", "on")


def register_capacity_readiness_api(app: Flask, logger: logging.Logger) -> None:
    """Register strictly read-only $0 local readiness status endpoint."""

    @app.route("/api/capacity/local-readiness", methods=["GET"])
    def get_local_readiness():
        try:
            payload = collect_local_readiness(
                skip_connectivity=_is_demo_mode(),
                include_private_paths=False,
            )
            return jsonify({"readiness": payload})
        except Exception as exc:
            logger.error("Error collecting local readiness: %s", exc)
            return jsonify({"error": "Local readiness unavailable"}), 500
