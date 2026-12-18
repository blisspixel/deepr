"""Expert profile storage and CRUD operations.

This module provides the ExpertStore class for persisting and managing
expert profiles. Separated from profile.py to follow Single Responsibility
Principle - profile.py contains data classes, this module contains storage
operations.

Features:
- CRUD operations for ExpertProfile
- Schema versioning with migration support
- Directory structure management
- Legacy hosted vector-store integration, execution-gated in v2.36

Requirements: 1.2 - ExpertProfile Refactoring
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import unicodedata
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from filelock import FileLock

from deepr.experts.metered_mutation_gate import require_metered_expert_mutation
from deepr.experts.paths import expert_names_lock, expert_slug
from deepr.utils.paths import is_junction
from deepr.utils.security import InvalidInputError, is_contained_path

if TYPE_CHECKING:
    from deepr.experts.profile import ExpertProfile

logger = logging.getLogger(__name__)

# Current schema version - increment when profile structure changes
PROFILE_SCHEMA_VERSION = 5
_PROFILE_DIRECTORIES = ("documents", "knowledge", "conversations", "beliefs")

# Migration registry: maps (from_version, to_version) -> migration function
_MIGRATIONS: dict[tuple, Callable[[dict[str, Any]], dict[str, Any]]] = {}


def migration(from_version: int, to_version: int):
    """Decorator to register a schema migration function.

    Usage:
        @migration(1, 2)
        def migrate_v1_to_v2(data: dict) -> dict:
            # Transform data from v1 to v2 schema
            return data
    """

    def decorator(func: Callable[[dict[str, Any]], dict[str, Any]]):
        _MIGRATIONS[(from_version, to_version)] = func
        return func

    return decorator


# =============================================================================
# Schema migrations
# =============================================================================


@migration(1, 2)
def migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate from schema v1 to v2.

    Changes in v2:
    - Added schema_version field
    - Added provider and model fields with defaults
    - Added refresh_history field
    - Renamed learning_budget to monthly_learning_budget
    """
    # Add schema version
    data["schema_version"] = 2

    # Add provider/model if missing
    if "provider" not in data:
        data["provider"] = "openai"
    if "model" not in data:
        data["model"] = "gpt-6.1-terra"

    # Add refresh_history if missing
    if "refresh_history" not in data:
        data["refresh_history"] = []

    # Handle renamed field
    if "learning_budget" in data and "monthly_learning_budget" not in data:
        data["monthly_learning_budget"] = data.pop("learning_budget")

    return data


@migration(2, 3)
def migrate_v2_to_v3(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate from schema v2 to v3.

    Changes in v3:
    - Added installed_skills field for expert skills system
    """
    data["schema_version"] = 3
    data.setdefault("installed_skills", [])
    return data


@migration(3, 4)
def migrate_v3_to_v4(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate from schema v3 to v4.

    Changes in v4:
    - Added portrait_url field for AI-generated expert portraits
    """
    data["schema_version"] = 4
    data.setdefault("portrait_url", None)
    return data


@migration(4, 5)
def migrate_v4_to_v5(data: dict[str, Any]) -> dict[str, Any]:
    """Add explicit operator-curated roster placement."""
    data["schema_version"] = 5
    data.setdefault("roster_tier", "standard")
    return data


def migrate_profile_data(data: dict[str, Any]) -> dict[str, Any]:
    """Apply all necessary migrations to bring profile data to current schema.

    Args:
        data: Profile data dictionary (may be from any schema version)

    Returns:
        Migrated profile data at current schema version
    """
    # Determine current version (default to 1 if not present)
    current_version = _profile_schema_version(data)

    if current_version > PROFILE_SCHEMA_VERSION:
        raise ValueError(
            f"profile schema_version {current_version} is newer than supported version {PROFILE_SCHEMA_VERSION}"
        )
    if current_version == PROFILE_SCHEMA_VERSION:
        return data

    # Apply migrations sequentially
    while current_version < PROFILE_SCHEMA_VERSION:
        next_version = current_version + 1
        migration_key = (current_version, next_version)

        if migration_key not in _MIGRATIONS:
            logger.warning("No migration found for %d -> %d, skipping", current_version, next_version)
            current_version = next_version
            continue

        migration_func = _MIGRATIONS[migration_key]
        logger.info("Migrating profile from v%d to v%d", current_version, next_version)
        data = migration_func(data)
        current_version = next_version

    return data


def _profile_schema_version(data: dict[str, Any]) -> int:
    """Return the normalized integral schema version used by migrations."""
    raw_version = data.get("schema_version")
    if raw_version is None or raw_version == "":
        return 1
    if isinstance(raw_version, bool):
        raise ValueError("profile schema_version must be an integer")
    try:
        numeric_version = float(raw_version)
    except (TypeError, ValueError) as exc:
        raise ValueError("profile schema_version must be an integer") from exc
    if not numeric_version.is_integer() or numeric_version < 1:
        raise ValueError("profile schema_version must be an integer")
    return int(numeric_version)


# =============================================================================
# ExpertStore class
# =============================================================================


class ExpertNameCollision(ValueError):
    """A new name maps to the directory of an expert filed under another name."""

    def __init__(self, requested: str, filed: str):
        super().__init__(
            f"Expert name {requested!r} is too close to the existing expert {filed!r}. "
            "They would share one directory. Choose a more distinct name."
        )
        self.requested = requested
        self.filed = filed


_NAME_SEPARATORS = re.compile(r"[\s_\-]+")


def _name_key(name: str) -> str:
    return _NAME_SEPARATORS.sub(" ", unicodedata.normalize("NFKC", name).casefold()).strip()


def same_expert_name(requested: str, filed: str) -> bool:
    """Whether ``requested`` refers to the expert filed as ``filed``.

    Case, spacing, hyphens and underscores are not identity, so the directory
    form of a plain name still finds its expert. Other characters are: the
    directory name drops them, which is why "C# Expert" and "C++ Expert" can
    land in one directory while being different experts. The exact directory
    name of the filed expert is always accepted, because interfaces address
    an expert by it.
    """
    if not isinstance(requested, str) or not isinstance(filed, str):
        return False
    if _name_key(requested) == _name_key(filed):
        return True
    try:
        return requested.strip().lower() == expert_slug(filed)
    except InvalidInputError:
        return False


class ExpertStore:
    """Storage layer for expert profiles.

    Handles persistence, directory management, and schema migrations.
    Separated from ExpertProfile for clean separation of concerns.

    Usage:
        store = ExpertStore()
        profile = store.load("my-expert")
        store.save(profile)
        all_experts = store.list_all()
    """

    def __init__(self, base_path: str | None = None, *, create: bool = True):
        """Initialize the expert store.

        Args:
            base_path: Base directory for storing expert data (default: the
                configured experts root, deepr.config.experts_root).
            create: Create the experts root when it does not exist. Read-only
                callers set this to false to avoid hidden filesystem writes.
        """
        from deepr.config import experts_root

        self.base_path = Path(base_path) if base_path else experts_root()
        if create:
            self.base_path.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # Path helpers
    # =========================================================================

    def _get_expert_dir(self, name: str) -> Path:
        """Get directory path for expert with security validation.

        Args:
            name: Expert name (will be sanitized)

        Returns:
            Validated path to expert directory
        """
        from deepr.experts.paths import canonical_expert_dir

        return canonical_expert_dir(name, self.base_path)

    def _get_profile_path(self, name: str) -> Path:
        """Get file path for expert profile.

        Args:
            name: Expert name

        Returns:
            Path to profile.json file
        """
        return self._get_expert_dir(name) / "profile.json"

    def find_existing_dir(self, name: str) -> Path | None:
        """Resolve an existing expert directory without constructing a path from input."""
        from deepr.experts.paths import expert_slug
        from deepr.utils.security import validate_path

        if not self.base_path.is_dir():
            return None
        expected = expert_slug(name)
        for candidate in self.base_path.iterdir():
            if candidate.name == expected and candidate.is_dir():
                return validate_path(
                    candidate,
                    base_dir=self.base_path,
                    must_exist=True,
                    allow_create=False,
                )
        return None

    def get_documents_dir(self, name: str) -> Path:
        """Get documents directory for expert.

        Args:
            name: Expert name

        Returns:
            Path to documents directory
        """
        return self._get_expert_dir(name) / "documents"

    def get_knowledge_dir(self, name: str) -> Path:
        """Get knowledge directory for expert.

        Args:
            name: Expert name

        Returns:
            Path to knowledge directory
        """
        return self._get_expert_dir(name) / "knowledge"

    def get_conversations_dir(self, name: str) -> Path:
        """Get conversations directory for expert.

        Args:
            name: Expert name

        Returns:
            Path to conversations directory
        """
        return self._get_expert_dir(name) / "conversations"

    def get_beliefs_dir(self, name: str) -> Path:
        """Get beliefs directory for expert.

        Args:
            name: Expert name

        Returns:
            Path to beliefs directory
        """
        return self._get_expert_dir(name) / "beliefs"

    # =========================================================================
    # CRUD operations
    # =========================================================================

    def filed_name(self, name: str) -> str | None:
        """The name recorded in the directory ``name`` maps to, if one is readable."""
        directory = self.find_existing_dir(name)
        if directory is None:
            return None
        try:
            with open(directory / "profile.json", encoding="utf-8") as handle:
                stored = json.load(handle).get("name")
        except (OSError, ValueError, AttributeError):
            return None
        return stored if isinstance(stored, str) and stored.strip() else None

    def _other_owner(self, name: str) -> str | None:
        """Return the filed name when ``name`` maps to a different expert's directory."""
        stored = self.filed_name(name)
        return stored if stored is not None and not same_expert_name(name, stored) else None

    def save(self, profile: ExpertProfile) -> None:
        """Save expert profile to disk.

        Creates directory structure if it doesn't exist.
        Updates the updated_at timestamp.

        Args:
            profile: ExpertProfile instance to save

        Raises:
            ExpertNameCollision: another expert is already filed in the
                directory this name maps to.
        """
        # A write is held to the name itself. The directory form is a lookup
        # convenience and must not let a new "Caf" replace a filed "Café".
        filed = self.filed_name(profile.name)
        if filed is not None and _name_key(filed) != _name_key(profile.name):
            raise ExpertNameCollision(profile.name, filed)

        profile.updated_at = datetime.now(UTC)

        expert_dir = self._get_expert_dir(profile.name)
        expert_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        for subdirectory in _PROFILE_DIRECTORIES:
            (expert_dir / subdirectory).mkdir(exist_ok=True)

        # Serialize with schema version
        profile.schema_version = PROFILE_SCHEMA_VERSION
        data = profile.to_dict()
        data["schema_version"] = PROFILE_SCHEMA_VERSION

        path = self._get_profile_path(profile.name)
        # Crash-safe write: tempfile + rename so a crash mid-write can't
        # leave a half-written profile.json. Expert profiles are
        # load-bearing identity data; corruption silently hides experts
        # from list_all().
        # Serialize profile writes across processes. A timeout fails closed so
        # competing CLI/MCP/web writes do not silently clobber profile.json.
        lock_path = path.with_suffix(path.suffix + ".lock")
        from deepr.utils.atomic_io import atomic_write_json

        with FileLock(str(lock_path), timeout=10):
            atomic_write_json(path, data)

    def load(
        self,
        name: str,
        migrate: bool = True,
        *,
        persist_migration: bool = True,
    ) -> ExpertProfile | None:
        """Load expert profile from disk.

        Automatically migrates old schema versions if migrate=True.

        Args:
            name: Expert name
            migrate: Apply schema migrations to the in-memory profile.
            persist_migration: Write a migrated profile back to disk. Read-only
                callers disable persistence while retaining compatibility with
                legacy schemas.

        Returns:
            ExpertProfile instance or None if not found
        """
        from deepr.experts.profile import ExpertProfile

        path = self._get_profile_path(name)
        if not path.exists():
            return None

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        # Different names can map to one directory. Answering a request for
        # one expert with another expert's record is worse than not found.
        stored_name = data.get("name") if isinstance(data, dict) else None
        if isinstance(stored_name, str) and stored_name.strip() and not same_expert_name(name, stored_name):
            return None

        # Apply migrations if needed
        if migrate:
            original_version = _profile_schema_version(data)
            data = migrate_profile_data(data)

            # Save migrated data if version changed
            if persist_migration and _profile_schema_version(data) > original_version:
                from deepr.utils.atomic_io import atomic_write_json

                lock_path = path.with_suffix(path.suffix + ".lock")
                with FileLock(str(lock_path), timeout=10):
                    # A normal save may have completed after the first read.
                    # Re-read under the shared lock so migration cannot replace
                    # a newer profile with the stale pre-lock document.
                    with open(path, encoding="utf-8") as f:
                        locked_data = json.load(f)
                    locked_version = _profile_schema_version(locked_data)
                    data = migrate_profile_data(locked_data)
                    if _profile_schema_version(data) > locked_version:
                        atomic_write_json(path, data)
                        logger.info(
                            "Migrated profile '%s' from v%d to v%d",
                            name,
                            locked_version,
                            data["schema_version"],
                        )

        return ExpertProfile.from_dict(data)

    def list_all(self, include_errors: bool = False, *, log_errors: bool = True) -> list[ExpertProfile]:
        """List all expert profiles.

        Args:
            include_errors: Retained for backward compatibility. Load errors
                are always attached to the returned list.
            log_errors: Emit raw path and exception diagnostics. Callers that
                return a bounded typed error contract can disable this.

        Returns:
            List of ExpertProfile instances, sorted by updated_at (newest first)
        """
        from deepr.experts.profile import ExpertProfile

        # Use a list subclass so we can attach the ``.errors`` attribute
        # without changing the public return type (plain ``list`` rejects
        # attribute assignment in CPython).
        class _ProfileList(list[ExpertProfile]):
            errors: list[tuple[Path, str]] = []

        profiles = _ProfileList()
        profiles.errors = []
        if not self.base_path.exists():
            return profiles
        if not self.base_path.is_dir():
            raise NotADirectoryError("The configured experts root is not a directory")
        for expert_dir in self.base_path.iterdir():
            if expert_dir.is_dir() and not expert_dir.name.endswith(".backup"):
                profile_path = expert_dir / "profile.json"
                if profile_path.exists():
                    try:
                        with open(profile_path, encoding="utf-8") as f:
                            data = json.load(f)
                            data = migrate_profile_data(data)
                            profiles.append(ExpertProfile.from_dict(data))
                    except Exception as e:
                        # Log at ERROR - the previous WARNING was easy to
                        # miss, so corrupted profiles silently disappeared
                        # from the UI's expert list. Operators saw their
                        # expert "deleted" with no indication of why.
                        if log_errors:
                            logger.error(
                                "Failed to load expert profile %s: %s. "
                                "This expert will be hidden until the file is repaired.",
                                profile_path,
                                e,
                            )
                        profiles.errors.append((profile_path, str(e)))

        sorted_profiles = _ProfileList(sorted(profiles, key=lambda p: p.updated_at, reverse=True))
        sorted_profiles.errors = profiles.errors
        return sorted_profiles

    def delete(self, name: str, remove_directory: bool = False) -> bool:
        """Delete expert profile.

        Args:
            name: Expert name
            remove_directory: If True, remove entire expert directory (including documents)

        Returns:
            True if profile was deleted, False if not found
        """
        profile_path = self._get_profile_path(name)

        if not profile_path.exists():
            return False

        if remove_directory:
            expert_dir = self._get_expert_dir(name)
            shutil.rmtree(expert_dir)
        else:
            profile_path.unlink()

        return True

    def exists(self, name: str) -> bool:
        """Check if expert exists.

        Args:
            name: Expert name

        Returns:
            True if a profile for this expert exists. A different expert
            filed in the directory this name maps to does not count.
        """
        directory = self.find_existing_dir(name)
        if directory is None or not (directory / "profile.json").exists():
            return False
        return self._other_owner(name) is None

    def name_collision(self, name: str) -> str | None:
        """The filed name of a different expert that already occupies this name's directory."""
        return self._other_owner(name)

    @staticmethod
    def _require_profile_only(directory: Path) -> None:
        """A directory move cannot migrate records bound to the original owner."""
        for item in directory.iterdir():
            if item.is_symlink() or is_junction(item):
                raise ValueError("Cannot rename an expert with redirected files")
            if item.name in {"profile.json", "profile.json.lock"} and item.is_file() and item.stat().st_nlink == 1:
                continue
            if item.name in _PROFILE_DIRECTORIES and item.is_dir() and not any(item.iterdir()):
                continue
            raise ValueError("Cannot rename an expert with retained work. Keep using its original filed name.")

    def rename(self, old_name: str, new_name: str) -> bool:
        """Rename a profile before it acquires separate records. Run with the expert idle."""
        from deepr.utils.atomic_io import atomic_write_json

        root = self.base_path.resolve()
        with expert_names_lock(root):
            old_dir = self._get_expert_dir(old_name)
            new_dir = self._get_expert_dir(new_name)
            if old_dir != root / expert_slug(old_name) or new_dir != root / expert_slug(new_name):
                raise ValueError("Cannot rename through a redirected expert directory")
            if not (old_dir / "profile.json").is_file():
                raise ValueError(f"Expert '{old_name}' not found")
            if new_dir.exists() or new_dir.is_symlink():
                raise ValueError(f"Target directory for expert '{new_name}' already exists")

            self._require_profile_only(old_dir)
            # Validate the old record before moving anything. Preserve unknown
            # fields and the schema version, even for an older registration.
            raw = (old_dir / "profile.json").read_bytes()
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get("name") != old_name:
                raise ValueError("The stored expert name must match the original filed name")
            self.load(old_name, persist_migration=False)
            data.update(name=new_name, updated_at=datetime.now(UTC).isoformat())
            old_dir.rename(new_dir)
            try:
                with FileLock(str(new_dir / "profile.json.lock"), timeout=10):
                    self._require_profile_only(new_dir)
                    target = new_dir / "profile.json"
                    if target.read_bytes() != raw:
                        raise ValueError("Expert changed during rename")
                    atomic_write_json(target, data, fsync=True)
            except Exception:
                if not old_dir.exists():
                    new_dir.rename(old_dir)
                raise
            return True

    def backup(self, name: str, backup_suffix: str = ".backup") -> Path | None:
        """Create a backup of an expert profile.

        Args:
            name: Expert name
            backup_suffix: Suffix to add to backup directory

        Returns:
            Path to backup directory or None if expert doesn't exist
        """
        if not self.exists(name):
            return None

        if not isinstance(backup_suffix, str) or not backup_suffix.strip():
            raise ValueError("backup_suffix must be a non-empty string")
        if any(sep in backup_suffix for sep in ("/", "\\", "\x00")) or ".." in backup_suffix:
            raise ValueError("backup_suffix must not contain path separators or traversal segments")

        expert_dir = self._get_expert_dir(name)
        backup_dir = Path(str(expert_dir) + backup_suffix)
        if backup_dir.resolve() == expert_dir.resolve() or not is_contained_path(backup_dir, self.base_path):
            raise ValueError("backup_dir must resolve to a distinct path inside the experts directory")

        # Remove existing backup if present
        if backup_dir.exists():
            shutil.rmtree(backup_dir)

        shutil.copytree(expert_dir, backup_dir)
        return backup_dir

    # =========================================================================
    # Vector store operations
    # =========================================================================

    async def add_documents_to_vector_store(
        self, profile: ExpertProfile, file_paths: list[str], provider_client=None
    ) -> dict[str, Any]:
        """Add documents to expert's vector store.

        Args:
            profile: ExpertProfile instance
            file_paths: List of file paths to upload
            provider_client: Optional provider client (created if not provided)

        Returns:
            Dictionary with uploaded, failed, and skipped lists
        """
        require_metered_expert_mutation(
            "hosted_expert_vector_upload",
            safe_alternative="use local source packs and expert absorb --local",
        )
        if not provider_client:
            from deepr.core.settings import get_settings
            from deepr.providers import create_provider

            settings = get_settings()
            provider = create_provider("openai", api_key=settings.get_api_key("openai"))
            provider_client = provider.client

        results: dict[str, list[Any]] = {"uploaded": [], "failed": [], "skipped": []}

        for file_path in file_paths:
            path = Path(file_path)
            if str(file_path) in profile.source_files:
                results["skipped"].append(str(file_path))
                continue

            try:
                with open(path, "rb") as f:
                    file_obj = await provider_client.files.create(file=f, purpose="assistants")
                await provider_client.vector_stores.files.create(
                    vector_store_id=profile.vector_store_id, file_id=file_obj.id
                )
                profile.source_files.append(str(file_path))
                profile.total_documents += 1
                results["uploaded"].append({"path": str(file_path), "file_id": file_obj.id})
            except Exception as e:
                results["failed"].append({"path": str(file_path), "error": str(e)})

        if results["uploaded"]:
            from deepr.experts.knowledge_freshness import advance_knowledge_freshness

            advance_knowledge_freshness(profile, datetime.now(UTC))
            self.save(profile)
        return results

    async def refresh_expert_knowledge(self, name: str, provider_client=None) -> dict[str, Any]:
        """Scan documents folder and add any missing files to vector store.

        Args:
            name: Expert name
            provider_client: Optional provider client

        Returns:
            Dictionary with upload results and message

        Raises:
            ValueError: If expert doesn't exist
        """
        profile = self.load(name)
        if not profile:
            raise ValueError(f"Expert '{name}' not found")

        docs_dir = self.get_documents_dir(name)
        if not docs_dir.exists():
            return {
                "uploaded": [],
                "failed": [],
                "skipped": [],
                "message": "No documents directory found",
            }

        all_files = list(docs_dir.glob("*.md"))
        new_files = [str(f) for f in all_files if str(f) not in profile.source_files]

        if not new_files:
            return {
                "uploaded": [],
                "failed": [],
                "skipped": [],
                "message": f"All {len(all_files)} documents already in vector store",
            }

        results = await self.add_documents_to_vector_store(profile, new_files, provider_client)
        results["message"] = f"Found {len(new_files)} new documents out of {len(all_files)} total"
        return results

    # =========================================================================
    # Bulk operations
    # =========================================================================

    def get_stale_experts(self) -> list[ExpertProfile]:
        """Get all experts with stale knowledge.

        Returns:
            List of experts that need knowledge refresh
        """
        stale = []
        for profile in self.list_all():
            if profile.is_knowledge_stale():
                stale.append(profile)
        return stale

    def get_experts_by_domain(self, domain: str) -> list[ExpertProfile]:
        """Get all experts in a specific domain.

        Args:
            domain: Domain to filter by

        Returns:
            List of experts in the specified domain
        """
        return [p for p in self.list_all() if p.domain == domain]

    def get_total_research_cost(self) -> float:
        """Get total research cost across all experts.

        Returns:
            Sum of all expert research costs
        """
        return sum(p.total_research_cost for p in self.list_all())

    def export_all(self, output_dir: Path) -> int:
        """Export all expert profiles to a directory.

        Args:
            output_dir: Directory to export profiles to

        Returns:
            Number of profiles exported
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        count = 0

        for profile in self.list_all():
            output_path = output_dir / f"{expert_slug(profile.name)}.json"
            with open(output_path, "w", encoding="utf-8") as f:
                data = profile.to_dict()
                data["schema_version"] = PROFILE_SCHEMA_VERSION
                json.dump(data, f, indent=2)
            count += 1

        return count
