"""Create a local profile and start its bounded research foundation."""

from __future__ import annotations

import logging
from pathlib import Path

from flask import jsonify

from deepr.experts.paths import expert_names_lock, expert_slug
from deepr.utils.security import InvalidInputError
from deepr.web.expert_formation_api import start_formation

logger = logging.getLogger(__name__)


def _creation_fields(data, validate_name):
    if not isinstance(data, dict) or not data:
        return None, "JSON object required"
    raw_name = data.get("name", "")
    name = raw_name.strip() if isinstance(raw_name, str) else ""
    if not name:
        return None, "Name required"
    if error := validate_name(name):
        return None, error
    try:
        # A name can pass the character check and still have no usable
        # directory name, for example punctuation only.
        expert_slug(name)
    except InvalidInputError:
        return None, "Name must contain unaccented letters or numbers"
    for field in ("description", "domain"):
        if not isinstance(data.get(field, ""), str):
            return None, f"{field} must be a string"
    profile_only = data.get("profile_only", False)
    if not isinstance(profile_only, bool):
        return None, "profile_only must be a boolean"
    return (name, data.get("description", "").strip()[:1000], data.get("domain", "").strip()[:200], profile_only), None


def create_local_expert_request(data, experts_dir, validate_name):
    try:
        from deepr.backends.local import default_local_model
        from deepr.experts.profile import ExpertProfile
        from deepr.experts.profile_store import ExpertStore

        fields, error = _creation_fields(data, validate_name)
        if error:
            return jsonify({"error": error}), 400
        name, description, domain, profile_only = fields

        store = ExpertStore(str(experts_dir))
        profile = ExpertProfile(
            name=name,
            vector_store_id=f"local-only:{expert_slug(name)}",
            description=description,
            domain=domain,
            provider="local",
            model=default_local_model() or "ollama",
            monthly_learning_budget=0.0,
        )
        # Two requests for one name must not both pass the existence check.
        root = Path(experts_dir)
        root.mkdir(parents=True, exist_ok=True)
        with expert_names_lock(root):
            if store.exists(name):
                return jsonify({"error": "Expert already exists"}), 409
            if other := store.name_collision(name):
                # A differently named expert already owns the folder this name maps to.
                return jsonify({"error": f"Name is too close to the existing expert '{other}'"}), 409
            store.save(profile)
        if not profile_only:
            start_formation(profile)

        return jsonify(
            {
                "expert": {
                    "name": profile.name,
                    "formation_requested": not profile_only,
                    "description": profile.description or "",
                    "document_count": 0,
                    "finding_count": 0,
                    "gap_count": 0,
                    "total_cost": 0,
                    "last_active": profile.updated_at.isoformat(),
                    "created_at": profile.created_at.isoformat(),
                }
            }
        ), 201
    except ImportError:
        return jsonify({"error": "Expert system not available"}), 500
    except Exception as e:
        logger.error(f"Error creating expert: {e}")
        return jsonify({"error": "Internal server error"}), 500
