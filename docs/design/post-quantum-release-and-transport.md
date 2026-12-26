# Plan: Post-Quantum Release Verification and Confidential Transport Qualification (#488)

Status: planning, provenance inventory, and offline disposable-key verification
contract only (`PRODUCTION_PQ_SIGNING_ENABLED = False`). No production key
enrollment, live key generation, CI workflow changes, or new remote services
are enabled here.

Reference context: December 2026 NSA post-quantum migration guidance
prioritizing long-lived trust roots and recorded confidentiality (this is
architecture/migration planning, not a claim of an active cryptographic break or
formal compliance certification).

## 1. Repository Provenance, Integrity, and Transport Inventory (2026-12-25)

Measured against exact current source on `main`:

| Component | Exact mechanism today | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| Release workflow (`.github/workflows/release.yml`, `scripts/write_release_checksums.py`) | Publishes wheel, sdist, `deepr-agent-plugin` tarball, and GNU `SHA256SUMS` on tagged builds. | Reproducible SHA-256 digests published alongside GitHub release assets. | Does not provide an independent, project-held offline signing root separate from GitHub repository/workflow custody. |
| Self-update & installers (`src/deepr/cli/commands/upgrade.py`, `scripts/install.sh`, `scripts/install.ps1`) | `upgrade.py` fetches GitHub Release API + `SHA256SUMS` over HTTPS (`_RELEASE_ASSET_PREFIX`), verifies exact wheel SHA-256 (`digest_from_checksums`, `_checked_wheel_file`), and passes `#sha256=` or checked local file to `uv`/`pipx`/`pip`. | Transfer integrity over TLS against exact published SHA-256 before package manager execution. | Not signed release provenance, not rollback/downgrade protected via sequence numbers or independent PQ signatures. |
| Pinned HTTP (`src/deepr/utils/pinned_http.py`) | `PinnedAddressAdapter` binds one pre-validated IP while preserving TLS SNI/`assert_hostname`, with redirects disabled. | SSRF and DNS-rebinding address protection on security-sensitive GET/HEAD fetches. | Does not negotiate or enforce hybrid PQ TLS key exchange groups (`X25519MLKEM768` / `SecP256r1MLKEM768`). |
| MCP instruction signing (`src/deepr/mcp/security/instruction_signing.py`) | `InstructionSigner` computes symmetric `HMAC-SHA256` with `DEEPR_SIGNING_KEY` plus nonce/timestamp window. | Shared-secret authenticity/replay protection between cooperating local processes. | Symmetric MAC, not an asymmetric classical signature to replace blindly with PQ signatures. |
| Crypto & TLS runtime (`.venv` / `uv.lock`) | `cryptography 50.0.0` exposes FIPS 204 `MLDSA44`/`MLDSA65`/`MLDSA87` (`cryptography.hazmat.primitives.asymmetric.mldsa`) and `Ed25519`; CPython `3.15` links `OpenSSL 3.5.9` supporting `X25519MLKEM768` and `SecP256r1MLKEM768` via `SSLContext.set_groups(...)`. | Local primitives exist in the full Python environment for offline verification and hybrid PQ KEX capability checks. | Core-only installs omitting `[full]` / `cryptography` and older OS OpenSSL builds may lack PQ algorithms and must report unavailable or fail closed under strict profiles. |

## 2. Independently Anchored Release Manifest Contract (`deepr-release-manifest-v1`)

Implemented offline prototype in `src/deepr/security/pq_release_policy.py`
with `PRODUCTION_PQ_SIGNING_ENABLED = False`:

- **Signed payload (`ReleaseManifestPayload`):** canonical sorted ASCII JSON
  bytes binding `schema_version` (`deepr-release-manifest-v1`), `package`,
  `version`, `tag`, monotonic integer `release_seq`, `released_at`, exact
  `artifacts` (`{artifact_name: sha256}`), `signing_key_id`, and `policy_mode`
  (`mldsa65` or `hybrid_mldsa65_ed25519`).
- **Reviewed FIPS 204 signatures + optional hybrid policy:**
  - `mldsa65`: verifies canonical JSON bytes using NIST FIPS 204 `ML-DSA-65`
    (`MLDSA65PublicKey.verify`).
  - `hybrid_mldsa65_ed25519`: requires BOTH `ML-DSA-65` AND `Ed25519`
    signatures over the exact same canonical manifest bytes; failing either
    signature refuses the entire release.
- **Key custody, rotation, and revocation plan:**
  - Signing keys live under project-held offline custody, independent of GitHub
    Actions `GITHUB_TOKEN` or release upload tokens.
  - `TrustAnchorPolicy` tracks `trusted_keys` (by `key_id` + public SPKI PEM)
    and explicit `revoked_key_ids`, checked before trust lookup so key rotation
    retires compromised/old keys immediately without touching historical artifacts.
- **Fail-closed verification rules (always `retain_installed_version=True`):**
  1. Keep current explicit upgrade triggers (`deepr upgrade`) and exact wheel
     SHA-256 pinning (`digest_from_checksums`); never add silent auto-upgrades.
  2. Refuse when `cryptography` FIPS 204/Ed25519 support is absent
     (`pq_crypto_unavailable`).
  3. Refuse absent signatures (`missing_signature`), corrupted/wrong `ML-DSA-65`
     (`invalid_mldsa_signature`), or missing/wrong `Ed25519` under hybrid mode
     (`missing_classical_signature`, `invalid_ed25519_signature`).
  4. Recompute `canonical_manifest_bytes` independently and refuse any mismatch
     against the supplied signed byte blob (`manifest_bytes_mismatch`).
  5. Refuse untrusted or revoked signing keys (`untrusted_key`, `revoked_key`).
  6. Refuse version downgrades below installed version or policy floor
     (`version_downgrade`) and monotonic sequence rollbacks
     (`rollback_sequence`).
  7. Hash actual wheel/archive bytes independently and refuse missing or altered
     artifacts (`artifact_missing`, `artifact_hash_mismatch`).

## 3. Confidential Transport Qualification (`prefer` vs `required`)

Separate from release provenance verification, `qualify_transport_pq_route` in
`src/deepr/security/pq_release_policy.py` classifies runtime TLS posture for:

- `local_only`: loopback owned-hardware inference (Ollama / native `llama.cpp`,
  `127.0.0.1` / `::1`). No external WAN network leaves the host; PQ WAN KEX is
  not required (`allowed=True`, `status="local_loopback_not_applicable"`).
- `hosted_api_provider`: optional explicitly authorized remote APIs/registries.
- `long_horizon_private`: strict confidentiality-sensitive remote routes.

Contract invariants:

- **Hybrid KEX is not PQ certificate authentication.** Even when RFC 10024 /
  OpenSSL 3.5 hybrid KEX (`X25519MLKEM768` or `SecP256r1MLKEM768`) succeeds,
  `TransportQualificationResult.pq_certificate_auth_established` remains
  explicitly `False` until peer certificate chains themselves use standardized
  PQ X.509 roots.
- **`prefer` profile:** configures hybrid PQ KEX groups when `SSLContext.set_groups`
  and OpenSSL support them, records whether the negotiated peer actually used a
  hybrid PQ group (`hybrid_pq_kex`) or fell back classically (`classical_fallback`).
- **`required` profile (mandatory for strict `long_horizon_private` routes):**
  fails closed (`allowed=False`, `status="pq_transport_unavailable"` or
  `"pq_transport_unsupported"`) if `SSLContext.set_groups` is missing, neither
  `X25519MLKEM768` nor `SecP256r1MLKEM768` is supported locally, or the
  negotiated TLS group is absent/classical-only (`X25519`).

## 4. Offline Verification Summary (`tests/unit/test_security/test_pq_release_policy.py`)

Verified offline with disposable ephemeral keys and sockets disabled:
- Canonical signed-bytes determinism and independent byte verification.
- Single `ML-DSA-65` and hybrid `ML-DSA-65 + Ed25519` acceptance & rejection of
  partial/corrupt dual signatures.
- Rejection of absent signatures, wrong signatures, tampered manifests, altered
  wheel bytes, missing artifacts, untrusted keys, revoked keys, key rotation,
  version downgrade, and `release_seq` rollback while retaining installed
  version.
- Offline OpenSSL TLS capability probing (`probe_local_tls_pq_capability()`)
  and strict fail-closed classification on classical/unavailable routes with zero
  network calls and `$0.00` spend.
