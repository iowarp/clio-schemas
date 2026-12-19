"""Canonical secret-storage posture, credential provenance, revocation, and policy contracts.

Shared across clio-agent, clio-relay, and gact-tui so every surface reports
where credentials live, whether an encrypted vault is locked, whether a
managed policy blocks file fallback, and how sign-out revocation completed,
without ever carrying secret values on the wire.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SecretBackendKind = Literal[
    "os_keyring",
    "encrypted_file",
    "owner_file",
    "memory",
    "environment",
    "external_cli",
    "remote_broker",
    "policy_blocked",
]

IssuerLocation = Literal[
    "in_process_local",
    "laptop_relay",
    "org_hub",
]

SecretStorageMode = Literal[
    "os_preferred",
    "encrypted_or_os",
    "os_required",
]

RevocationStatus = Literal[
    "revoked",
    "local_purged_public_client",
    "network_failed_local_purged",
]


class _SecretStorageContract(BaseModel):
    """Immutable wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class SecretStoragePolicy(_SecretStorageContract):
    """Managed policy constraints governing how CLIO stores user secrets."""

    mode: SecretStorageMode = Field(
        default="os_preferred",
        description=(
            "Allowed secret storage mode: os_preferred (OS store with headless file fallback), "
            "encrypted_or_os (OS store or passphrase-encrypted vault only), or "
            "os_required (verified OS store required; fails closed otherwise)."
        ),
    )
    forbid_plaintext_file_fallback: bool = Field(
        default=False,
        description=(
            "When true, unencrypted owner-only file fallback is forbidden "
            "(compiles to at least encrypted_or_os)."
        ),
    )
    allow_env_credential_seeding: bool = Field(
        default=True,
        description=(
            "When true, credentials may be seeded from environment variables "
            "(for example GH_TOKEN in isolated test homes)."
        ),
    )
    require_revoke_on_signout: bool = Field(
        default=True,
        description=(
            "When true, sign-out attempts upstream token revocation before purging local state."
        ),
    )
    allow_remote_grant_forwarding: bool = Field(
        default=True,
        description=(
            "When true, credentials may be forwarded to remote agents over a Grant Issuer "
            "(such as laptop_relay over clio-relay). When false, forwarding fails closed."
        ),
    )
    allowed_issuer_locations: list[IssuerLocation] = Field(
        default_factory=lambda: ["in_process_local", "laptop_relay", "org_hub"],
        description=("Permitted Grant Issuer locations enforced at placement and issuance time."),
    )
    max_remote_grant_ttl_s: int | None = Field(
        default=None,
        ge=60,
        description=(
            "Optional hard ceiling in seconds on remote grant calendar lifetime "
            "(None leaves lifetime governed by provider and request bounds)."
        ),
    )


class SecretStorePosture(_SecretStorageContract):
    """Current runtime posture of the host secret store."""

    active_backend: SecretBackendKind = Field(
        description="Active secret storage backend, or policy_blocked when fail-closed.",
    )
    store_label: str = Field(
        min_length=1,
        description=(
            "Human-readable label for the active store "
            "(for example Windows Credential Manager or Owner-Only File)."
        ),
    )
    locked: bool = Field(
        default=False,
        description="True when an encrypted file vault is locked and requires passphrase unlock.",
    )
    policy_mode: SecretStorageMode = Field(
        default="os_preferred",
        description="Effective secret storage policy mode governing this host.",
    )
    policy_locked: bool = Field(
        default=False,
        description="True when the secret storage policy is locked by a managed policy.",
    )
    host_reason: str = Field(
        default="",
        description=(
            "Structured or plain-language reason explaining fallback or policy block on this host."
        ),
    )
    home_scope: str = Field(
        default="default",
        min_length=1,
        description="Deterministic CLIO home isolation scope (default or home-<12hex>).",
    )


class CredentialLocationInfo(_SecretStorageContract):
    """Non-secret provenance describing where one credential is stored or resolved."""

    backend: SecretBackendKind = Field(
        description="Backend or external source holding this credential.",
    )
    store_label: str = Field(
        min_length=1,
        description="Human-readable store label shown in UI and diagnostics.",
    )
    scope: str = Field(
        default="",
        description=(
            "Non-secret scope key, environment variable name, or external CLI path "
            "identifying provenance."
        ),
    )
    locked: bool = Field(
        default=False,
        description="True when the underlying encrypted vault is currently locked.",
    )
    policy_locked: bool = Field(
        default=False,
        description="True when a managed policy governs or blocks this credential's backend.",
    )
    detail: str = Field(
        default="",
        description="Optional plain-language detail or remediation note (never a secret value).",
    )


class RevocationOutcome(_SecretStorageContract):
    """Result of a sign-out attempt covering upstream revocation and local purge."""

    provider: str = Field(
        min_length=1,
        description="Provider identifier that was signed out (for example github, globus, ndp).",
    )
    status: RevocationStatus = Field(
        description=(
            "Upstream revocation outcome: revoked, local_purged_public_client, "
            "or network_failed_local_purged."
        ),
    )
    local_purged: bool = Field(
        default=True,
        description=(
            "True once local secret chunks, metadata, and materialized grant files are removed."
        ),
    )
    tokens_revoked: int = Field(
        default=0,
        ge=0,
        description="Count of upstream tokens revoked (including Globus child collection tokens).",
    )
    manage_url: str | None = Field(
        default=None,
        description=(
            "Optional provider account URL where the user can revoke a public-client grant "
            "manually."
        ),
    )
    detail: str = Field(
        default="",
        description="Optional non-secret diagnostic note explaining a partial or offline outcome.",
    )
