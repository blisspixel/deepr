"""Offline post-quantum release manifest verification and transport PQ policy (#488).

Planning/contract verification module (`PRODUCTION_PQ_SIGNING_ENABLED = False`).
Uses NIST FIPS 204 ML-DSA-65 and optional hybrid ML-DSA-65 + Ed25519 over
canonical JSON manifest bytes, strictly tested offline with disposable keys,
alongside local TLS hybrid-KEX (`X25519MLKEM768` / `SecP256r1MLKEM768`) posture
classification.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import importlib
import json
import re
import ssl
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from packaging.version import InvalidVersion, Version

RELEASE_MANIFEST_SCHEMA_VERSION = "deepr-release-manifest-v1"
PRODUCTION_PQ_SIGNING_ENABLED = False
HYBRID_PQ_KEX_GROUPS = ("X25519MLKEM768", "SecP256r1MLKEM768")
_ALLOWED_POLICY_MODES = frozenset({"mldsa65", "hybrid_mldsa65_ed25519"})
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")

PQSignatureMode = Literal["mldsa65", "hybrid_mldsa65_ed25519"]
TransportRouteClass = Literal["local_only", "hosted_api_provider", "long_horizon_private"]
TransportPQProfile = Literal["prefer", "required"]


class PQCryptoUnavailableError(RuntimeError):
    """Raised when FIPS 204 / Ed25519 primitives are unavailable in this runtime."""


def _load_pq_crypto() -> tuple[Any, Any, Any, type[Exception]]:
    """Lazily load cryptography primitives so core-only installs stay clean."""
    try:
        mldsa = importlib.import_module("cryptography.hazmat.primitives.asymmetric.mldsa")
        ed25519 = importlib.import_module("cryptography.hazmat.primitives.asymmetric.ed25519")
        serialization = importlib.import_module("cryptography.hazmat.primitives.serialization")
        exceptions = importlib.import_module("cryptography.exceptions")
    except ImportError as exc:
        raise PQCryptoUnavailableError("cryptography with FIPS 204 ML-DSA support is unavailable") from exc
    if not hasattr(mldsa, "MLDSA65PrivateKey") or not hasattr(mldsa, "MLDSA65PublicKey"):
        raise PQCryptoUnavailableError("Installed cryptography package lacks MLDSA65 primitives")
    return mldsa, ed25519, serialization, exceptions.InvalidSignature


@dataclass(frozen=True)
class TrustedSigningKey:
    """Public verification anchor for one release signing key ID."""

    key_id: str
    mldsa65_public_pem: str
    ed25519_public_pem: str = ""
    description: str = ""


@dataclass(frozen=True)
class TrustAnchorPolicy:
    """Pinned trust policy for release verification, rotation, and revocation."""

    trusted_keys: Mapping[str, TrustedSigningKey]
    revoked_key_ids: frozenset[str] = frozenset()
    revoked_spki_sha256s: frozenset[str] = frozenset()
    min_version: str = "0.0.0"
    min_release_seq: int = 0
    require_hybrid: bool = False
    expected_package: str | None = None


@dataclass(frozen=True)
class ReleaseManifestPayload:
    """Canonical versioned release manifest payload covered by PQ signatures."""

    schema_version: str
    package: str
    version: str
    tag: str
    release_seq: int
    released_at: str
    artifacts: Mapping[str, str]
    signing_key_id: str
    policy_mode: PQSignatureMode = "mldsa65"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "package": self.package,
            "version": self.version,
            "tag": self.tag,
            "release_seq": self.release_seq,
            "released_at": self.released_at,
            "artifacts": dict(sorted(self.artifacts.items())),
            "signing_key_id": self.signing_key_id,
            "policy_mode": self.policy_mode,
        }


@dataclass(frozen=True)
class SignedReleaseManifest:
    """Versioned manifest carrying detached canonical bytes and PQ/hybrid signatures."""

    payload: ReleaseManifestPayload
    signed_bytes_b64: str
    mldsa65_signature_b64: str
    ed25519_signature_b64: str = ""


@dataclass(frozen=True)
class ReleaseVerificationResult:
    """Outcome of strict offline release manifest and artifact verification."""

    verified: bool
    code: str
    reason: str
    retain_installed_version: bool
    signed_bytes_sha256: str
    verified_algorithms: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DisposableSigningBundle:
    """Ephemeral signing keys strictly for offline tests (never production custody)."""

    key_id: str
    mldsa65_private_key: Any
    mldsa65_public_pem: str
    ed25519_private_key: Any
    ed25519_public_pem: str

    def public_anchor(self, description: str = "disposable test anchor") -> TrustedSigningKey:
        return TrustedSigningKey(
            key_id=self.key_id,
            mldsa65_public_pem=self.mldsa65_public_pem,
            ed25519_public_pem=self.ed25519_public_pem,
            description=description,
        )


@dataclass(frozen=True)
class RuntimeTLSCapability:
    """Detected OpenSSL and TLS hybrid key-exchange capabilities on this host."""

    openssl_version: str
    set_groups_supported: bool
    supported_pq_groups: tuple[str, ...]
    classical_groups_present: bool


@dataclass(frozen=True)
class TransportQualificationResult:
    """Explicit classification separating PQ KEX confidentiality from PQ cert auth."""

    route_class: TransportRouteClass
    profile: TransportPQProfile
    allowed: bool
    status: str
    negotiated_group: str
    pq_kex_active: bool
    pq_certificate_auth_established: bool = False
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canonical_manifest_bytes(payload: ReleaseManifestPayload) -> bytes:
    """Return deterministic UTF-8 canonical JSON bytes covered by signatures."""
    return json.dumps(
        payload.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")


def _parse_version(version: str) -> Version:
    if not isinstance(version, str) or not version.strip():
        raise InvalidVersion("empty version")
    return Version(version.strip())


def _fail(code: str, reason: str, *, signed_bytes_sha256: str = "") -> ReleaseVerificationResult:
    return ReleaseVerificationResult(
        verified=False,
        code=code,
        reason=reason,
        retain_installed_version=True,
        signed_bytes_sha256=signed_bytes_sha256,
        verified_algorithms=(),
    )


def generate_disposable_signing_bundle(key_id: str) -> DisposableSigningBundle:
    """Create disposable ML-DSA-65 + Ed25519 test keys cleanly in memory."""
    if not key_id.strip():
        raise ValueError("key_id must be non-empty")
    mldsa, ed25519, serialization, _ = _load_pq_crypto()
    pq_priv = mldsa.MLDSA65PrivateKey.generate()
    pq_pem = (
        pq_priv.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    cl_priv = ed25519.Ed25519PrivateKey.generate()
    cl_pem = (
        cl_priv.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    return DisposableSigningBundle(
        key_id=key_id,
        mldsa65_private_key=pq_priv,
        mldsa65_public_pem=pq_pem,
        ed25519_private_key=cl_priv,
        ed25519_public_pem=cl_pem,
    )


def sign_release_manifest_disposable(
    payload: ReleaseManifestPayload,
    bundle: DisposableSigningBundle,
) -> SignedReleaseManifest:
    """Sign canonical release manifest bytes using a disposable test key bundle."""
    msg = canonical_manifest_bytes(payload)
    pq_sig = base64.b64encode(bundle.mldsa65_private_key.sign(msg)).decode("ascii")
    cl_sig = ""
    if payload.policy_mode == "hybrid_mldsa65_ed25519":
        cl_sig = base64.b64encode(bundle.ed25519_private_key.sign(msg)).decode("ascii")
    return SignedReleaseManifest(
        payload=payload,
        signed_bytes_b64=base64.b64encode(msg).decode("ascii"),
        mldsa65_signature_b64=pq_sig,
        ed25519_signature_b64=cl_sig,
    )


def _decode_b64(value: str) -> bytes | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return base64.b64decode(value.encode("ascii"), validate=True)
    except (binascii.Error, ValueError, TypeError):
        return None


def _resolve_trusted_anchor(
    payload: ReleaseManifestPayload,
    policy: TrustAnchorPolicy,
    digest_hex: str,
) -> tuple[TrustedSigningKey | None, ReleaseVerificationResult | None]:
    key_id = payload.signing_key_id
    if key_id in policy.revoked_key_ids:
        return None, _fail("revoked_key", f"Signing key '{key_id}' is revoked", signed_bytes_sha256=digest_hex)
    key = policy.trusted_keys.get(key_id)
    if key is None or key.key_id != key_id:
        return None, _fail(
            "untrusted_key", f"Signing key '{key_id}' is not in trust anchor policy", signed_bytes_sha256=digest_hex
        )
    if key.key_id in policy.revoked_key_ids:
        return None, _fail("revoked_key", f"Signing key '{key.key_id}' is revoked", signed_bytes_sha256=digest_hex)
    return key, None


def _check_policy_metadata(
    payload: ReleaseManifestPayload,
    policy: TrustAnchorPolicy,
    installed_version: str,
    digest_hex: str,
) -> tuple[TrustedSigningKey | None, ReleaseVerificationResult | None]:
    if payload.schema_version != RELEASE_MANIFEST_SCHEMA_VERSION:
        return None, _fail(
            "unsupported_manifest_schema", "Unsupported release manifest schema", signed_bytes_sha256=digest_hex
        )
    if policy.expected_package and payload.package != policy.expected_package:
        return None, _fail(
            "package_mismatch", "Release manifest package does not match policy", signed_bytes_sha256=digest_hex
        )
    if payload.policy_mode not in _ALLOWED_POLICY_MODES:
        return None, _fail(
            "unsupported_policy_mode", "Unsupported manifest signature policy_mode", signed_bytes_sha256=digest_hex
        )
    if policy.require_hybrid and payload.policy_mode != "hybrid_mldsa65_ed25519":
        return None, _fail(
            "hybrid_policy_required", "Policy requires hybrid ML-DSA-65 + Ed25519", signed_bytes_sha256=digest_hex
        )
    key, key_err = _resolve_trusted_anchor(payload, policy, digest_hex)
    if key_err is not None or key is None:
        return None, key_err
    if type(payload.release_seq) is not int or payload.release_seq <= policy.min_release_seq:
        return None, _fail(
            "rollback_sequence", "Release sequence does not advance past policy floor", signed_bytes_sha256=digest_hex
        )
    try:
        candidate_ver = _parse_version(payload.version)
        installed_ver = _parse_version(installed_version)
        min_ver = _parse_version(policy.min_version)
    except InvalidVersion:
        return None, _fail("invalid_version", "Invalid release version syntax", signed_bytes_sha256=digest_hex)
    if candidate_ver < installed_ver or candidate_ver < min_ver:
        return None, _fail(
            "version_downgrade", "Candidate version downgrades below allowed floor", signed_bytes_sha256=digest_hex
        )
    return key, None


def _spki_sha256(pub_key: Any, serialization: Any) -> str:
    der = pub_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return hashlib.sha256(der).hexdigest()


def _verify_ed25519_hybrid(
    signed_manifest: SignedReleaseManifest,
    raw_signed_bytes: bytes,
    anchor: TrustedSigningKey,
    revoked_spki_sha256s: frozenset[str],
    digest_hex: str,
    ed25519: Any,
    serialization: Any,
    invalid_sig: type[Exception],
) -> ReleaseVerificationResult | None:
    cl_sig = _decode_b64(signed_manifest.ed25519_signature_b64)
    if cl_sig is None or not anchor.ed25519_public_pem.strip():
        return _fail(
            "missing_classical_signature",
            "Hybrid mode requires Ed25519 anchor & signature",
            signed_bytes_sha256=digest_hex,
        )
    try:
        cl_pub = serialization.load_pem_public_key(anchor.ed25519_public_pem.encode("ascii"))
        if not isinstance(cl_pub, ed25519.Ed25519PublicKey):
            return _fail("invalid_key_type", "Trusted classical anchor is not Ed25519", signed_bytes_sha256=digest_hex)
        if _spki_sha256(cl_pub, serialization) in revoked_spki_sha256s:
            return _fail("revoked_key", "Classical public key SPKI is revoked", signed_bytes_sha256=digest_hex)
        cl_pub.verify(cl_sig, raw_signed_bytes)
    except (invalid_sig, ValueError, TypeError):
        return _fail(
            "invalid_ed25519_signature",
            "Ed25519 hybrid signature verification failed",
            signed_bytes_sha256=digest_hex,
        )
    return None


def _verify_signatures(
    payload: ReleaseManifestPayload,
    signed_manifest: SignedReleaseManifest,
    raw_signed_bytes: bytes,
    anchor: TrustedSigningKey,
    revoked_spki_sha256s: frozenset[str],
    digest_hex: str,
) -> tuple[tuple[str, ...], ReleaseVerificationResult | None]:
    pq_sig = _decode_b64(signed_manifest.mldsa65_signature_b64)
    if pq_sig is None:
        return (), _fail(
            "missing_signature", "Missing or malformed ML-DSA-65 signature", signed_bytes_sha256=digest_hex
        )
    try:
        mldsa, ed25519, serialization, invalid_sig = _load_pq_crypto()
    except PQCryptoUnavailableError as exc:
        return (), _fail("pq_crypto_unavailable", str(exc), signed_bytes_sha256=digest_hex)

    try:
        pq_pub = serialization.load_pem_public_key(anchor.mldsa65_public_pem.encode("ascii"))
        if not isinstance(pq_pub, mldsa.MLDSA65PublicKey):
            return (), _fail("invalid_key_type", "Trusted anchor key is not ML-DSA-65", signed_bytes_sha256=digest_hex)
        if _spki_sha256(pq_pub, serialization) in revoked_spki_sha256s:
            return (), _fail("revoked_key", "Signing public key SPKI is revoked", signed_bytes_sha256=digest_hex)
        pq_pub.verify(pq_sig, raw_signed_bytes)
    except (invalid_sig, ValueError, TypeError):
        return (), _fail(
            "invalid_mldsa_signature", "ML-DSA-65 signature verification failed", signed_bytes_sha256=digest_hex
        )

    verified = ["mldsa65"]
    if payload.policy_mode == "hybrid_mldsa65_ed25519":
        cl_err = _verify_ed25519_hybrid(
            signed_manifest,
            raw_signed_bytes,
            anchor,
            revoked_spki_sha256s,
            digest_hex,
            ed25519,
            serialization,
            invalid_sig,
        )
        if cl_err is not None:
            return (), cl_err
        verified.append("ed25519")
    return tuple(verified), None


def _verify_artifacts(
    payload: ReleaseManifestPayload,
    artifact_bytes_by_name: Mapping[str, bytes],
    digest_hex: str,
) -> ReleaseVerificationResult | None:
    if not payload.artifacts:
        return _fail(
            "empty_artifacts", "Manifest must enumerate at least one signed artifact", signed_bytes_sha256=digest_hex
        )
    extra = set(artifact_bytes_by_name.keys()) - set(payload.artifacts.keys())
    if extra:
        return _fail(
            "unexpected_artifact",
            "Supplied artifact set includes unsigned files",
            signed_bytes_sha256=digest_hex,
        )
    for name, expected_sha in payload.artifacts.items():
        if not isinstance(name, str) or not name.strip() or "/" in name or "\\" in name or ".." in name:
            return _fail("invalid_artifact_name", "Manifest artifact name is unsafe", signed_bytes_sha256=digest_hex)
        if not isinstance(expected_sha, str) or not _SHA256_HEX_RE.fullmatch(expected_sha.strip().lower()):
            return _fail(
                "invalid_artifact_digest", f"Malformed digest for artifact '{name}'", signed_bytes_sha256=digest_hex
            )
        data = artifact_bytes_by_name.get(name)
        if data is None:
            return _fail("artifact_missing", f"Signed artifact '{name}' is absent", signed_bytes_sha256=digest_hex)
        actual_sha = hashlib.sha256(data).hexdigest()
        if not hmac.compare_digest(actual_sha, expected_sha.strip().lower()):
            return _fail(
                "artifact_hash_mismatch",
                f"Artifact '{name}' digest does not match manifest",
                signed_bytes_sha256=digest_hex,
            )
    return None


def verify_release_manifest(
    signed_manifest: SignedReleaseManifest,
    *,
    artifact_bytes_by_name: Mapping[str, bytes],
    policy: TrustAnchorPolicy,
    installed_version: str,
) -> ReleaseVerificationResult:
    """Strictly verify canonical bytes, trust anchor, anti-rollback, signatures, and artifact digests."""
    try:
        expected_bytes = canonical_manifest_bytes(signed_manifest.payload)
    except (TypeError, ValueError):
        return _fail("malformed_manifest", "Manifest payload contains non-JSON-compliant values")
    supplied_bytes = _decode_b64(signed_manifest.signed_bytes_b64)
    digest_hex = hashlib.sha256(expected_bytes).hexdigest()
    if supplied_bytes is None or not hmac.compare_digest(supplied_bytes, expected_bytes):
        return _fail(
            "manifest_bytes_mismatch", "Signed bytes differ from canonical manifest", signed_bytes_sha256=digest_hex
        )

    anchor, meta_err = _check_policy_metadata(signed_manifest.payload, policy, installed_version, digest_hex)
    if meta_err is not None or anchor is None:
        return (
            meta_err
            if meta_err is not None
            else _fail("untrusted_key", "Missing anchor", signed_bytes_sha256=digest_hex)
        )

    verified_algs, sig_err = _verify_signatures(
        signed_manifest.payload,
        signed_manifest,
        supplied_bytes,
        anchor,
        policy.revoked_spki_sha256s,
        digest_hex,
    )
    if sig_err is not None:
        return sig_err

    artifact_err = _verify_artifacts(signed_manifest.payload, artifact_bytes_by_name, digest_hex)
    if artifact_err is not None:
        return artifact_err

    return ReleaseVerificationResult(
        verified=True,
        code="verified",
        reason="Canonical manifest signatures and artifact digests verified",
        retain_installed_version=False,
        signed_bytes_sha256=digest_hex,
        verified_algorithms=verified_algs,
    )


def probe_local_tls_pq_capability() -> RuntimeTLSCapability:
    """Offline check of OpenSSL version and RFC 10024 hybrid KEX group support."""
    ctx = ssl.create_default_context()
    set_groups = getattr(ctx, "set_groups", None)
    set_groups_supported = callable(set_groups)
    supported: list[str] = []
    classical = False
    if callable(set_groups):
        for group in HYBRID_PQ_KEX_GROUPS:
            try:
                set_groups(group)
                supported.append(group)
            except (ssl.SSLError, ValueError):
                continue
        try:
            set_groups("X25519")
            classical = True
        except (ssl.SSLError, ValueError):
            classical = False
    return RuntimeTLSCapability(
        openssl_version=str(getattr(ssl, "OPENSSL_VERSION", "unknown")),
        set_groups_supported=set_groups_supported,
        supported_pq_groups=tuple(supported),
        classical_groups_present=classical,
    )


def qualify_transport_pq_route(
    route_class: TransportRouteClass,
    profile: TransportPQProfile,
    *,
    runtime_capability: RuntimeTLSCapability | None = None,
    negotiated_group: str | None = None,
) -> TransportQualificationResult:
    """Classify runtime confidentiality posture; required profile fails closed without hybrid KEX."""
    if route_class not in {"local_only", "hosted_api_provider", "long_horizon_private"} or profile not in {
        "prefer",
        "required",
    }:
        return TransportQualificationResult(
            route_class=route_class,
            profile=profile,
            allowed=False,
            status="invalid_transport_policy",
            negotiated_group=(negotiated_group or "").strip() or "none",
            pq_kex_active=False,
            pq_certificate_auth_established=False,
            reason="Unrecognized transport route_class or profile; failing closed",
        )
    if route_class == "local_only":
        return TransportQualificationResult(
            route_class=route_class,
            profile=profile,
            allowed=True,
            status="local_loopback_not_applicable",
            negotiated_group="loopback",
            pq_kex_active=False,
            pq_certificate_auth_established=False,
            reason="Owned local loopback execution stays on host without external TLS traffic",
        )

    cap = runtime_capability or probe_local_tls_pq_capability()
    group = (negotiated_group or "").strip()
    is_hybrid = group in HYBRID_PQ_KEX_GROUPS and group in cap.supported_pq_groups
    if not cap.set_groups_supported or not cap.supported_pq_groups:
        if profile == "required":
            return TransportQualificationResult(
                route_class=route_class,
                profile=profile,
                allowed=False,
                status="pq_transport_unavailable",
                negotiated_group=group or "none",
                pq_kex_active=False,
                pq_certificate_auth_established=False,
                reason="Runtime SSLContext lacks supported hybrid PQ KEX groups under required profile",
            )
        return TransportQualificationResult(
            route_class=route_class,
            profile=profile,
            allowed=True,
            status="classical_fallback",
            negotiated_group=group or "classical",
            pq_kex_active=False,
            pq_certificate_auth_established=False,
            reason="Hybrid PQ KEX unavailable in runtime; prefer profile permits classical confidentiality",
        )

    if is_hybrid:
        return TransportQualificationResult(
            route_class=route_class,
            profile=profile,
            allowed=True,
            status="hybrid_pq_kex",
            negotiated_group=group,
            pq_kex_active=True,
            pq_certificate_auth_established=False,
            reason="Hybrid PQ KEX protects recorded confidentiality only; certificate auth remains classical",
        )

    if profile == "required":
        return TransportQualificationResult(
            route_class=route_class,
            profile=profile,
            allowed=False,
            status="pq_transport_unsupported",
            negotiated_group=group or "none",
            pq_kex_active=False,
            pq_certificate_auth_established=False,
            reason="Strict long-horizon route refused classical-only or unverified TLS group negotiation",
        )
    return TransportQualificationResult(
        route_class=route_class,
        profile=profile,
        allowed=True,
        status="classical_fallback",
        negotiated_group=group or "classical",
        pq_kex_active=False,
        pq_certificate_auth_established=False,
        reason="Peer negotiated classical group under prefer profile",
    )


def summarize_artifact_hashes(paths: Mapping[str, Path]) -> dict[str, str]:
    """Compute sorted SHA-256 hex digests for local release artifact paths cleanly."""
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(paths.items())}


__all__ = [
    "HYBRID_PQ_KEX_GROUPS",
    "PRODUCTION_PQ_SIGNING_ENABLED",
    "RELEASE_MANIFEST_SCHEMA_VERSION",
    "DisposableSigningBundle",
    "PQCryptoUnavailableError",
    "PQSignatureMode",
    "ReleaseManifestPayload",
    "ReleaseVerificationResult",
    "RuntimeTLSCapability",
    "SignedReleaseManifest",
    "TransportPQProfile",
    "TransportQualificationResult",
    "TransportRouteClass",
    "TrustAnchorPolicy",
    "TrustedSigningKey",
    "canonical_manifest_bytes",
    "generate_disposable_signing_bundle",
    "probe_local_tls_pq_capability",
    "qualify_transport_pq_route",
    "sign_release_manifest_disposable",
    "summarize_artifact_hashes",
    "verify_release_manifest",
]
