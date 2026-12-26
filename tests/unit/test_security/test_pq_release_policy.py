"""Offline verification tests for #488 post-quantum release and transport policy."""

from __future__ import annotations

import base64
import hashlib
import importlib
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from deepr.security.pq_release_policy import (
    PRODUCTION_PQ_SIGNING_ENABLED,
    RELEASE_MANIFEST_SCHEMA_VERSION,
    ReleaseManifestPayload,
    RuntimeTLSCapability,
    TrustAnchorPolicy,
    canonical_manifest_bytes,
    generate_disposable_signing_bundle,
    probe_local_tls_pq_capability,
    qualify_transport_pq_route,
    sign_release_manifest_disposable,
    summarize_artifact_hashes,
    verify_release_manifest,
)

_WHEEL_BYTES = b"synthetic-wheel-bytes-v2.51.33"
_CHECKSUM_BYTES = b"deadbeef  deepr_research-2.51.33-py3-none-any.whl\n"


def _payload(key_id: str, *, mode: str = "mldsa65", seq: int = 2, version: str = "2.51.33") -> ReleaseManifestPayload:
    return ReleaseManifestPayload(
        schema_version=RELEASE_MANIFEST_SCHEMA_VERSION,
        package="deepr-research",
        version=version,
        tag=f"v{version}",
        release_seq=seq,
        released_at="2026-12-25T23:00:00+00:00",
        artifacts={
            "deepr_research-2.51.33-py3-none-any.whl": hashlib.sha256(_WHEEL_BYTES).hexdigest(),
            "SHA256SUMS": hashlib.sha256(_CHECKSUM_BYTES).hexdigest(),
        },
        signing_key_id=key_id,
        policy_mode=mode,  # type: ignore[arg-type]
    )


def test_disposable_mldsa65_and_hybrid_signing_verify_independently(tmp_path: Path) -> None:
    assert PRODUCTION_PQ_SIGNING_ENABLED is False

    wheel_path = tmp_path / "deepr_research-2.51.33-py3-none-any.whl"
    wheel_path.write_bytes(_WHEEL_BYTES)
    digests = summarize_artifact_hashes({"deepr_research-2.51.33-py3-none-any.whl": wheel_path})
    assert digests["deepr_research-2.51.33-py3-none-any.whl"] == hashlib.sha256(_WHEEL_BYTES).hexdigest()

    bundle = generate_disposable_signing_bundle("root-2026-k1")
    anchor = bundle.public_anchor()
    policy = TrustAnchorPolicy(trusted_keys={anchor.key_id: anchor}, min_version="2.51.32", min_release_seq=1)
    artifacts = {"deepr_research-2.51.33-py3-none-any.whl": _WHEEL_BYTES, "SHA256SUMS": _CHECKSUM_BYTES}

    # Single ML-DSA-65 verification + independent signed bytes SHA-256 check
    p_pq = _payload(anchor.key_id, mode="mldsa65", seq=2)
    signed_pq = sign_release_manifest_disposable(p_pq, bundle)
    res_pq = verify_release_manifest(
        signed_pq,
        artifact_bytes_by_name=artifacts,
        policy=policy,
        installed_version="2.51.32",
    )
    assert res_pq.verified is True
    assert res_pq.code == "verified"
    assert res_pq.verified_algorithms == ("mldsa65",)
    assert res_pq.signed_bytes_sha256 == hashlib.sha256(canonical_manifest_bytes(p_pq)).hexdigest()

    # Hybrid ML-DSA-65 + Ed25519 verification requires both algorithms
    p_hybrid = _payload(anchor.key_id, mode="hybrid_mldsa65_ed25519", seq=2)
    signed_hybrid = sign_release_manifest_disposable(p_hybrid, bundle)
    hybrid_policy = replace(policy, require_hybrid=True)
    res_hybrid = verify_release_manifest(
        signed_hybrid,
        artifact_bytes_by_name=artifacts,
        policy=hybrid_policy,
        installed_version="2.51.32",
    )
    assert res_hybrid.verified is True
    assert res_hybrid.verified_algorithms == ("mldsa65", "ed25519")

    # Hybrid policy refuses single-signature manifest and keeps installed version
    res_single_rejected = verify_release_manifest(
        signed_pq,
        artifact_bytes_by_name=artifacts,
        policy=hybrid_policy,
        installed_version="2.51.32",
    )
    assert res_single_rejected.verified is False
    assert res_single_rejected.code == "hybrid_policy_required"
    assert res_single_rejected.retain_installed_version is True


def test_strict_verification_rejects_tamper_downgrade_rollback_and_revocation() -> None:
    bundle1 = generate_disposable_signing_bundle("root-2026-k1")
    bundle2 = generate_disposable_signing_bundle("root-2026-k2")
    artifacts = {"deepr_research-2.51.33-py3-none-any.whl": _WHEEL_BYTES, "SHA256SUMS": _CHECKSUM_BYTES}
    policy = TrustAnchorPolicy(
        trusted_keys={bundle1.key_id: bundle1.public_anchor(), bundle2.key_id: bundle2.public_anchor()},
        revoked_key_ids=frozenset(),
        min_version="2.51.32",
        min_release_seq=5,
    )

    p_hybrid = _payload(bundle1.key_id, mode="hybrid_mldsa65_ed25519", seq=6)
    signed = sign_release_manifest_disposable(p_hybrid, bundle1)

    # 1. Absent signature
    no_sig = replace(signed, mldsa65_signature_b64="")
    r1 = verify_release_manifest(no_sig, artifact_bytes_by_name=artifacts, policy=policy, installed_version="2.51.32")
    assert (r1.verified, r1.code, r1.retain_installed_version) == (False, "missing_signature", True)

    # 2. Corrupted ML-DSA-65 signature
    bad_pq = replace(signed, mldsa65_signature_b64=base64.b64encode(b"tampered" * 400).decode("ascii"))
    r2 = verify_release_manifest(bad_pq, artifact_bytes_by_name=artifacts, policy=policy, installed_version="2.51.32")
    assert (r2.verified, r2.code, r2.retain_installed_version) == (False, "invalid_mldsa_signature", True)

    # 3. Corrupted Ed25519 signature in hybrid mode fails even when ML-DSA-65 passes
    bad_cl = replace(signed, ed25519_signature_b64=base64.b64encode(b"x" * 64).decode("ascii"))
    r3 = verify_release_manifest(bad_cl, artifact_bytes_by_name=artifacts, policy=policy, installed_version="2.51.32")
    assert (r3.verified, r3.code, r3.retain_installed_version) == (False, "invalid_ed25519_signature", True)

    # 4. Altered manifest payload mismatching signed bytes
    tampered_payload = replace(p_hybrid, tag="v2.51.99")
    r4 = verify_release_manifest(
        replace(signed, payload=tampered_payload),
        artifact_bytes_by_name=artifacts,
        policy=policy,
        installed_version="2.51.32",
    )
    assert (r4.verified, r4.code, r4.retain_installed_version) == (False, "manifest_bytes_mismatch", True)

    # 5. Altered wheel bytes
    altered_artifacts = {**artifacts, "deepr_research-2.51.33-py3-none-any.whl": b"evil-wheel"}
    r5 = verify_release_manifest(
        signed, artifact_bytes_by_name=altered_artifacts, policy=policy, installed_version="2.51.32"
    )
    assert (r5.verified, r5.code, r5.retain_installed_version) == (False, "artifact_hash_mismatch", True)

    # 6. Version downgrade (< installed_version)
    p_old = _payload(bundle1.key_id, mode="mldsa65", seq=6, version="2.51.31")
    r6 = verify_release_manifest(
        sign_release_manifest_disposable(p_old, bundle1),
        artifact_bytes_by_name=artifacts,
        policy=policy,
        installed_version="2.51.32",
    )
    assert (r6.verified, r6.code, r6.retain_installed_version) == (False, "version_downgrade", True)

    # 7. Sequence rollback (<= min_release_seq)
    p_rollback = _payload(bundle1.key_id, mode="mldsa65", seq=5, version="2.51.33")
    r7 = verify_release_manifest(
        sign_release_manifest_disposable(p_rollback, bundle1),
        artifact_bytes_by_name=artifacts,
        policy=policy,
        installed_version="2.51.32",
    )
    assert (r7.verified, r7.code, r7.retain_installed_version) == (False, "rollback_sequence", True)

    # 8. Key revocation blocks rotated-out key1 while accepting key2
    rotated_policy = replace(policy, revoked_key_ids=frozenset({bundle1.key_id}))
    r8 = verify_release_manifest(
        signed, artifact_bytes_by_name=artifacts, policy=rotated_policy, installed_version="2.51.32"
    )
    assert (r8.verified, r8.code, r8.retain_installed_version) == (False, "revoked_key", True)

    signed_k2 = sign_release_manifest_disposable(
        _payload(bundle2.key_id, mode="hybrid_mldsa65_ed25519", seq=6), bundle2
    )
    r9 = verify_release_manifest(
        signed_k2, artifact_bytes_by_name=artifacts, policy=rotated_policy, installed_version="2.51.32"
    )
    assert r9.verified is True

    # 9. Missing cryptography library degrades cleanly without raising
    real_import = importlib.import_module
    with patch("deepr.security.pq_release_policy.importlib.import_module") as mock_imp:

        def _fail_crypto(name: str, package: str | None = None):
            if name.startswith("cryptography"):
                raise ImportError("missing cryptography")
            return real_import(name, package)

        mock_imp.side_effect = _fail_crypto
        r10 = verify_release_manifest(
            signed, artifact_bytes_by_name=artifacts, policy=policy, installed_version="2.51.32"
        )
    assert (r10.verified, r10.code, r10.retain_installed_version) == (False, "pq_crypto_unavailable", True)


def test_transport_pq_qualification_distinguishes_local_prefer_and_required() -> None:
    local_probe = probe_local_tls_pq_capability()
    assert isinstance(local_probe.openssl_version, str)

    local_res = qualify_transport_pq_route("local_only", "required", runtime_capability=local_probe)
    assert local_res.allowed is True
    assert local_res.status == "local_loopback_not_applicable"
    assert local_res.pq_certificate_auth_established is False

    capable = RuntimeTLSCapability(
        openssl_version="OpenSSL 3.5.9",
        set_groups_supported=True,
        supported_pq_groups=("X25519MLKEM768", "SecP256r1MLKEM768"),
        classical_groups_present=True,
    )
    hybrid_ok = qualify_transport_pq_route(
        "long_horizon_private",
        "required",
        runtime_capability=capable,
        negotiated_group="X25519MLKEM768",
    )
    assert hybrid_ok.allowed is True
    assert hybrid_ok.pq_kex_active is True
    assert hybrid_ok.status == "hybrid_pq_kex"
    # Hybrid KEX is never labeled PQ certificate authentication
    assert hybrid_ok.pq_certificate_auth_established is False

    strict_downgraded = qualify_transport_pq_route(
        "long_horizon_private",
        "required",
        runtime_capability=capable,
        negotiated_group="X25519",
    )
    assert strict_downgraded.allowed is False
    assert strict_downgraded.status == "pq_transport_unsupported"

    prefer_downgraded = qualify_transport_pq_route(
        "hosted_api_provider",
        "prefer",
        runtime_capability=capable,
        negotiated_group="X25519",
    )
    assert prefer_downgraded.allowed is True
    assert prefer_downgraded.status == "classical_fallback"
    assert prefer_downgraded.pq_kex_active is False

    no_pq_runtime = RuntimeTLSCapability(
        openssl_version="OpenSSL 3.0.13",
        set_groups_supported=True,
        supported_pq_groups=(),
        classical_groups_present=True,
    )
    strict_unavailable = qualify_transport_pq_route(
        "long_horizon_private",
        "required",
        runtime_capability=no_pq_runtime,
        negotiated_group="X25519",
    )
    assert strict_unavailable.allowed is False
    assert strict_unavailable.status == "pq_transport_unavailable"


def test_pq_release_policy_anti_downgrade_nan_revocation_artifacts_and_fail_closed_transport() -> None:
    import hashlib

    from cryptography.hazmat.primitives import serialization

    from deepr.security.pq_release_policy import SignedReleaseManifest

    bundle = generate_disposable_signing_bundle("root-2026-k1")
    anchor = bundle.public_anchor()
    artifacts = {"deepr_research-2.51.33-py3-none-any.whl": _WHEEL_BYTES, "SHA256SUMS": _CHECKSUM_BYTES}

    # 1. Pre-release version must NOT bypass version_downgrade against installed stable 2.51.33
    p_alpha = _payload(anchor.key_id, mode="mldsa65", seq=6, version="2.51.33-alpha.1")
    pol = TrustAnchorPolicy(trusted_keys={anchor.key_id: anchor}, min_version="2.51.32", min_release_seq=1)
    r_alpha = verify_release_manifest(
        sign_release_manifest_disposable(p_alpha, bundle),
        artifact_bytes_by_name=artifacts,
        policy=pol,
        installed_version="2.51.33",
    )
    assert (r_alpha.verified, r_alpha.code) == (False, "version_downgrade")

    # 2. float('nan') release_seq and non-RFC JSON refused
    p_nan = replace(_payload(anchor.key_id, mode="mldsa65", seq=6), release_seq=float("nan"))  # type: ignore[arg-type]
    r_nan = verify_release_manifest(
        SignedReleaseManifest(payload=p_nan, signed_bytes_b64="e30=", mldsa65_signature_b64="QQ=="),
        artifact_bytes_by_name=artifacts,
        policy=pol,
        installed_version="2.51.32",
    )
    assert (r_nan.verified, r_nan.code) == (False, "malformed_manifest")

    # 3. Expected package mismatch, key_id alias mismatch, SPKI revocation, and unexpected extra artifacts rejected
    p_ok = _payload(anchor.key_id, mode="mldsa65", seq=6)
    signed_ok = sign_release_manifest_disposable(p_ok, bundle)

    r_pkg = verify_release_manifest(
        signed_ok,
        artifact_bytes_by_name=artifacts,
        policy=replace(pol, expected_package="other-package"),
        installed_version="2.51.32",
    )
    assert (r_pkg.verified, r_pkg.code) == (False, "package_mismatch")

    r_alias = verify_release_manifest(
        signed_ok,
        artifact_bytes_by_name=artifacts,
        policy=replace(pol, trusted_keys={anchor.key_id: replace(anchor, key_id="aliased-key")}),
        installed_version="2.51.32",
    )
    assert (r_alias.verified, r_alias.code) == (False, "untrusted_key")

    pq_pub = serialization.load_pem_public_key(anchor.mldsa65_public_pem.encode("ascii"))
    spki_sha = hashlib.sha256(
        pq_pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    ).hexdigest()
    r_spki = verify_release_manifest(
        signed_ok,
        artifact_bytes_by_name=artifacts,
        policy=replace(pol, revoked_spki_sha256s=frozenset({spki_sha})),
        installed_version="2.51.32",
    )
    assert (r_spki.verified, r_spki.code) == (False, "revoked_key")

    r_extra = verify_release_manifest(
        signed_ok,
        artifact_bytes_by_name={**artifacts, "unsigned-extra.bin": b"extra"},
        policy=pol,
        installed_version="2.51.32",
    )
    assert (r_extra.verified, r_extra.code) == (False, "unexpected_artifact")

    # 4. Unrecognized transport profile or unsupported PQ group fails closed
    bad_profile = qualify_transport_pq_route("hosted_api_provider", "invalid_profile")  # type: ignore[arg-type]
    assert bad_profile.allowed is False
    assert bad_profile.status == "invalid_transport_policy"

    capable_one = RuntimeTLSCapability(
        openssl_version="OpenSSL 3.5.9",
        set_groups_supported=True,
        supported_pq_groups=("X25519MLKEM768",),
        classical_groups_present=True,
    )
    unverified_group = qualify_transport_pq_route(
        "long_horizon_private",
        "required",
        runtime_capability=capable_one,
        negotiated_group="SecP256r1MLKEM768",
    )
    assert unverified_group.allowed is False
