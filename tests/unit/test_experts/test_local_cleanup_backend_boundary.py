"""A pinned llama.cpp study must not unload an unrelated Ollama model."""

import importlib
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from deepr.backends.local import ollama_cleanup_model, snapshot_ollama_cleanup_model
from deepr.experts import formation

from .test_formation import environment  # noqa: F401


@pytest.mark.parametrize(
    ("capacity", "model", "expected"),
    [
        ("local:fixture", "fixture", "fixture"),
        ("local:family:tag", "family:tag", "family:tag"),
        ("local:llama_cpp:fixture", "fixture", None),
        ("local:llama_cpp:fixture", "llama_cpp:fixture", None),
        ("local:other", "fixture", None),
        ("local:", "", None),
        ("plan:fixture", "fixture", None),
        (None, "fixture", None),
        (23, "fixture", None),
        ("local:23", 23, None),
        ("local:None", None, None),
        ("local: bad", " bad", None),
        ("local:bad tag", "bad tag", None),
        ("local:bad\t", "bad\t", None),
        ("local:bad\x00", "bad\x00", None),
        ("local:bad\u202e", "bad\u202e", None),
        ("local:bad\u00a0", "bad\u00a0", None),
        ("local:org/model:tag", "org/model:tag", "org/model:tag"),
    ],
)
def test_cleanup_targets_only_native_ollama_contract(capacity, model, expected):
    assert ollama_cleanup_model(capacity, model) == expected


@pytest.mark.asyncio
async def test_formation_on_pinned_llama_cpp_does_not_unload_same_named_ollama(environment):
    _directory, profile, backend = environment
    backend.capacity_source = f"local:llama_cpp:{backend.model}"
    result = await formation.form_expert(profile, backend)
    assert result["status"] == "research_complete", result
    assert result["model_calls"] == 3
    from deepr.backends.local import release_local_model

    release_local_model.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("capacity", "keep_warm", "expected"),
    [
        ("local:fixture", False, True),
        ("local:fixture", True, False),
        ("local:llama_cpp:fixture", False, False),
        ("local:llama_cpp:fixture", True, False),
    ],
)
async def test_study_cleanup_uses_backend_kind(capacity, keep_warm, expected, monkeypatch):
    study_cli = importlib.import_module("deepr.cli.commands.semantic.expert_study")
    profile = SimpleNamespace(name="Example")
    backend = SimpleNamespace(model="fixture", capacity_source=capacity, chunk_chars=160, completion=AsyncMock())
    result = SimpleNamespace(outcomes=[])
    prepare = AsyncMock(return_value=(None, None))
    monkeypatch.setattr(study_cli, "expert_verb_lock", lambda *args, **kwargs: nullcontext(True))
    monkeypatch.setattr(study_cli, "_prepare_local_chunk_run", prepare)
    monkeypatch.setattr(study_cli, "companion_work", lambda *args, **kwargs: nullcontext(None))
    monkeypatch.setattr(study_cli, "_checkpoint_study", lambda name: None)
    monkeypatch.setattr(study_cli, "_resume_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(study_cli, "run_study", AsyncMock(return_value=result))
    release = AsyncMock()
    monkeypatch.setattr("deepr.backends.local.release_local_model", release)

    observed = await study_cli._run_study_with_capacity(
        profile,
        [],
        SimpleNamespace(),
        backend,
        max_corpus_chars=1000,
        as_json=True,
        rebuild=False,
        keep_warm=keep_warm,
    )

    assert observed is result
    prepare.assert_awaited_once()
    if expected:
        release.assert_awaited_once_with("fixture")
    else:
        release.assert_not_awaited()


@pytest.mark.asyncio
async def test_study_malformed_cleanup_metadata_preserves_original_failure(monkeypatch):
    study_cli = importlib.import_module("deepr.cli.commands.semantic.expert_study")
    profile = SimpleNamespace(name="Example")
    backend = SimpleNamespace(model="fixture", capacity_source="local:fixture", chunk_chars=160, completion=AsyncMock())

    async def fail_study(**kwargs):
        backend.capacity_source = None
        backend.model = 23
        raise RuntimeError("original study failure")

    monkeypatch.setattr(study_cli, "expert_verb_lock", lambda *args, **kwargs: nullcontext(True))
    monkeypatch.setattr(study_cli, "_prepare_local_chunk_run", AsyncMock(return_value=(None, None)))
    monkeypatch.setattr(study_cli, "companion_work", lambda *args, **kwargs: nullcontext(None))
    monkeypatch.setattr(study_cli, "_checkpoint_study", lambda name: None)
    monkeypatch.setattr(study_cli, "_resume_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(study_cli, "run_study", fail_study)
    release = AsyncMock()
    monkeypatch.setattr("deepr.backends.local.release_local_model", release)

    with pytest.raises(RuntimeError, match="original study failure"):
        await study_cli._run_study_with_capacity(
            profile,
            [],
            SimpleNamespace(),
            backend,
            max_corpus_chars=1000,
            as_json=True,
            rebuild=False,
            keep_warm=False,
        )
    release.assert_not_awaited()


def test_cleanup_snapshot_refuses_changed_or_failed_metadata():
    backend = SimpleNamespace(capacity_source="local:fixture", model="fixture")
    assert snapshot_ollama_cleanup_model(backend, "local:fixture") == "fixture"
    backend.capacity_source = "local:other"
    backend.model = "other"
    assert snapshot_ollama_cleanup_model(backend, "local:fixture") is None
    assert snapshot_ollama_cleanup_model(backend, "local:llama_cpp:fixture") is None

    class FailedRead:
        capacity_source = "local:fixture"

        @property
        def model(self):
            raise RuntimeError("late metadata read")

    assert snapshot_ollama_cleanup_model(FailedRead(), "local:fixture") is None


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_capacity", ["local:fixture", "local:llama_cpp:fixture"])
@pytest.mark.parametrize("change_at", ["preflight", "dispatch"])
async def test_study_cleanup_cannot_retarget_mutated_backend(initial_capacity, change_at, monkeypatch):
    study_cli = importlib.import_module("deepr.cli.commands.semantic.expert_study")
    profile = SimpleNamespace(name="Example")
    backend = SimpleNamespace(
        model="fixture", capacity_source=initial_capacity, chunk_chars=160, completion=AsyncMock()
    )
    result = SimpleNamespace(outcomes=[])

    async def prepare(*args, **kwargs):
        if change_at == "preflight":
            backend.capacity_source = "local:other"
            backend.model = "other"
        return None, None

    async def study(**kwargs):
        if change_at == "dispatch":
            backend.capacity_source = "local:other"
            backend.model = "other"
        return result

    monkeypatch.setattr(study_cli, "expert_verb_lock", lambda *args, **kwargs: nullcontext(True))
    monkeypatch.setattr(study_cli, "_prepare_local_chunk_run", prepare)
    monkeypatch.setattr(study_cli, "companion_work", lambda *args, **kwargs: nullcontext(None))
    monkeypatch.setattr(study_cli, "_checkpoint_study", lambda name: None)
    monkeypatch.setattr(study_cli, "_resume_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(study_cli, "run_study", study)
    release = AsyncMock()
    monkeypatch.setattr("deepr.backends.local.release_local_model", release)
    assert (
        await study_cli._run_study_with_capacity(
            profile,
            [],
            SimpleNamespace(),
            backend,
            max_corpus_chars=1000,
            as_json=True,
            rebuild=False,
            keep_warm=False,
        )
        is result
    )
    release.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_capacity", ["local:fixture", "local:llama_cpp:fixture"])
@pytest.mark.parametrize("change_at", ["preflight", "dispatch"])
async def test_formation_cleanup_cannot_retarget_mutated_backend(environment, initial_capacity, change_at):
    _directory, profile, backend = environment
    backend.capacity_source = initial_capacity

    def retarget():
        backend.capacity_source = "local:other"
        backend.model = "other"

    if change_at == "preflight":
        backend.preflight = AsyncMock(side_effect=retarget)
    else:

        async def completion(prompt):
            retarget()
            return "local result"

        backend.completion = AsyncMock(side_effect=completion)
    result = await formation.form_expert(profile, backend)
    assert result["model_calls"] > 0, result
    from deepr.backends.local import release_local_model

    release_local_model.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("capacity", ["local:fixture", "local:llama_cpp:fixture"])
async def test_local_study_warns_about_cpu_only_for_ollama(capacity, monkeypatch):
    command = importlib.import_module("deepr.cli.commands.semantic.expert_study")
    warn = AsyncMock()
    monkeypatch.setattr(command, "_warn_if_cpu_bound", warn)
    backend = SimpleNamespace(capacity_source=capacity, model="fixture", preflight=AsyncMock(), model_contract=None)
    assert await command._prepare_local_chunk_run("fixture", backend, False, False) == (None, None)
    backend.preflight.assert_awaited_once()
    if capacity == "local:fixture":
        warn.assert_awaited_once_with("fixture", quiet=False)
    else:
        warn.assert_not_awaited()
