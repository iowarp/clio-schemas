"""Canonical Grant, ProviderAuthSpec, and Issuer wire protocol contracts (§8).

Shared across clio-agent, clio-relay, and gact-tui so local and remote agents
speak one deterministic capability and Issuer protocol without carrying root
secrets on the wire or branching on provider identity in runtime code.
"""

from __future__ import annotations

from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from clio_schemas.secret_storage import IssuerLocation

GRANT_SCHEMA_VERSION: Literal["clio.grant.v1"] = "clio.grant.v1"
ISSUER_WIRE_SCHEMA_VERSION: Literal["clio.issuer.v1"] = "clio.issuer.v1"

ProviderAuthMode = Literal[
    "delegated_token",
    "gateway_proxy",
    "ephemeral_run_service",
    "personal_single_holder",
]

MintCoalescingMode = Literal[
    "none",
    "per_grant_scope",
]

GrantStatus = Literal[
    "pending",
    "active",
    "revoked",
    "expired",
]

IssuerMethod = Literal[
    "issue",
    "acquire_credential",
    "revoke",
]

IssuerPushKind = Literal["grant_revoked"]

IssuerFrameType = Literal[
    "request",
    "response",
    "push",
]

CredentialMaterialType = Literal[
    "bearer",
    "gateway_ticket",
    "grant_proof",
    "api_key",
]

GrantErrorCode = Literal[
    "grant_invalid_signature",
    "grant_malformed",
    "grant_attenuation_violation",
    "grant_revoked",
    "grant_expired",
    "grant_budget_exhausted",
    "grant_epoch_superseded",
    "grant_depth_exceeded",
    "grant_permission_denied",
    "grant_slot_violation",
    "grant_not_found",
    "grant_pending_approval",
    "issuer_placement_unavailable",
    "issuer_policy_denied",
    "provider_not_supported",
    "provider_disallowed",
    "provider_holder_limit_exceeded",
    "provider_credential_unavailable",
    "vault_locked",
    "vault_policy_blocked",
    "upstream_mint_failed",
    "transport_unavailable",
]


class _GrantContract(BaseModel):
    """Immutable wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class SlotRange(_GrantContract):
    """Half-open integer holder-slot interval ``[start, end)`` for offline splitting."""

    start: int = Field(
        default=0,
        ge=0,
        description="Inclusive lower bound of the holder-slot slice.",
    )
    end: int = Field(
        default=1,
        gt=0,
        description="Exclusive upper bound of the holder-slot slice (strictly greater than start).",
    )

    @model_validator(mode="after")
    def _validate_non_empty(self) -> Self:
        if self.end <= self.start:
            raise ValueError(
                f"SlotRange end ({self.end}) must be strictly greater than start ({self.start})"
            )
        return self

    @property
    def width(self) -> int:
        return self.end - self.start


class GrantPermission(_GrantContract):
    """One typed resource pattern and allowed action set authorized by a Grant."""

    resource: str = Field(
        min_length=1,
        description=(
            "Typed resource pattern, e.g. github:repo/org/repo, "
            "globus:collection/<uuid>/path/*, or model:reasoning."
        ),
    )
    actions: list[str] = Field(
        min_length=1,
        description=(
            "Allowed action verbs on the resource (for example contents:read, read, complete)."
        ),
    )


class GrantBudget(_GrantContract):
    """Optional hard resource ceilings attenuated monotonically down a Grant chain."""

    max_cost_micro_usd: int | None = Field(
        default=None,
        ge=0,
        description="Optional hard spending cap in micro-USD (1 USD = 1_000_000).",
    )
    max_tokens: int | None = Field(
        default=None,
        ge=0,
        description="Optional hard model token ceiling across requests on this grant.",
    )
    max_requests: int | None = Field(
        default=None,
        ge=0,
        description="Optional hard request count ceiling on this grant.",
    )


class GrantLifetime(_GrantContract):
    """Run compute cap kept separate from wall-clock deadline for queue slack."""

    active_compute_cap_s: int = Field(
        gt=0,
        description="Active execution budget in seconds, independent of batch queue wait.",
    )
    calendar_expires_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC wall-clock expiration timestamp for this grant.",
    )


class GrantBlock(_GrantContract):
    """One Ed25519-signed attenuation block in a chained Grant."""

    block_index: int = Field(
        ge=0,
        description="Zero-based index in the chain (0 is signed by the Issuer root key).",
    )
    permissions: list[GrantPermission] = Field(
        min_length=1,
        description="Authorized resource/action set at this block (subset of previous block).",
    )
    holder_slots: SlotRange = Field(
        description="Authorized half-open holder-slot interval [start, end) at this block.",
    )
    budget: GrantBudget = Field(
        default_factory=GrantBudget,
        description="Hard budget ceilings at this block (each <= previous block).",
    )
    lifetime: GrantLifetime = Field(
        description="Active compute cap and wall-clock expiration at this block.",
    )
    epoch: int = Field(
        default=0,
        ge=0,
        description="Monotonic checkpoint/restart epoch (>= previous block).",
    )
    max_delegation_depth: int = Field(
        default=0,
        ge=0,
        description="Remaining offline attenuations permitted after this block (0 = leaf).",
    )
    next_public_key_b64: str = Field(
        min_length=1,
        description=(
            "Base64url Ed25519 raw 32-byte public key authorized to sign the next block or PoP."
        ),
    )
    signature_b64: str = Field(
        min_length=1,
        description="Base64url Ed25519 signature over the canonical block payload.",
    )


class Grant(_GrantContract):
    """Signed capability chain authorizing short-lived credential acquisition."""

    schema_version: Literal["clio.grant.v1"] = Field(
        default=GRANT_SCHEMA_VERSION,
        description="Grant wire schema identifier.",
    )
    grant_id: str = Field(
        min_length=1,
        description="Unique root grant ID inherited by every attenuated sub-grant.",
    )
    issuer_id: str = Field(
        min_length=1,
        description="Identifier of the Issuer that signed block 0.",
    )
    issuer_public_key_b64: str = Field(
        min_length=1,
        description="Base64url Ed25519 raw 32-byte public key of the signing Issuer.",
    )
    accountable: str = Field(
        min_length=1,
        description=(
            "Accountable principal (for example person:<seat_id> or org:<id>/project:<id>)."
        ),
    )
    approved_by: str | None = Field(
        default=None,
        description="Optional human approver identifier for remote or org grants.",
    )
    target_site: str = Field(
        default="local",
        min_length=1,
        description="Target execution host or site identifier (local, ares, etc.).",
    )
    issued_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when block 0 was signed.",
    )
    blocks: list[GrantBlock] = Field(
        min_length=1,
        description="Ordered Ed25519-chained blocks starting at block 0.",
    )


class GrantProofOfPossession(_GrantContract):
    """Short-lived Ed25519 proof signed by the leaf holder key ``sk_leaf``."""

    nonce: str = Field(
        min_length=1,
        description="Unique per-request nonce preventing replay.",
    )
    timestamp: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when the proof was signed.",
    )
    signature_b64: str = Field(
        min_length=1,
        description="Base64url Ed25519 signature by sk_leaf over the canonical request tuple.",
    )


class GrantSummary(_GrantContract):
    """Non-secret grant metadata returned by management and UI listing endpoints."""

    grant_id: str = Field(min_length=1)
    status: GrantStatus
    accountable: str = Field(min_length=1)
    approved_by: str | None = None
    issuer_location: IssuerLocation
    target_site: str = Field(min_length=1)
    providers: list[str] = Field(default_factory=list)
    permissions: list[GrantPermission] = Field(min_length=1)
    holder_slots: SlotRange
    budget: GrantBudget = Field(default_factory=GrantBudget)
    lifetime: GrantLifetime
    epoch: int = Field(default=0, ge=0)
    max_delegation_depth: int = Field(default=0, ge=0)
    issued_at: str = Field(min_length=1)
    revoked_at: str | None = None
    revocation_reason: str = Field(default="")
    last_used_at: str | None = None
    requests_used: int = Field(default=0, ge=0)


class ProviderAuthSpec(_GrantContract):
    """Declarative catalog entry governing how an Issuer serves one provider."""

    provider_id: str = Field(
        min_length=1,
        description="Canonical provider identifier in the catalog.",
    )
    display_name: str = Field(
        min_length=1,
        description="Human-readable provider name.",
    )
    mode: ProviderAuthMode = Field(
        description=(
            "Auth fulfillment mode: delegated_token, gateway_proxy, "
            "ephemeral_run_service, or personal_single_holder."
        ),
    )
    allowed_issuer_locations: list[IssuerLocation] = Field(
        default_factory=list,
        description="Issuer locations permitted for this provider (empty means banned everywhere).",
    )
    max_holders: int | None = Field(
        default=None,
        ge=1,
        description=(
            "Optional maximum concurrent holder slots permitted (None = unbounded by provider)."
        ),
    )
    default_ttl_s: int = Field(
        default=3600,
        ge=60,
        description="Default minted credential lifetime in seconds.",
    )
    max_ttl_s: int = Field(
        default=3600,
        ge=60,
        description="Maximum minted credential lifetime in seconds.",
    )
    mint_coalescing: MintCoalescingMode = Field(
        default="none",
        description="Whether upstream token mints are coalesced per (grant_id, resource, scope).",
    )
    resource_prefixes: list[str] = Field(
        default_factory=list,
        description=(
            "Typed resource prefixes mapped to this provider (for example globus:, github:)."
        ),
    )
    secret_store_prefix: str = Field(
        default="",
        description="Prefix in SecretStore where root credentials for this provider reside.",
    )
    disallow_reason: str = Field(
        default="",
        description=(
            "Plain-language explanation surfaced at plan time when this provider is disallowed."
        ),
    )


class IssuerError(_GrantContract):
    """Typed, non-secret Issuer failure payload (no silent fallback)."""

    code: GrantErrorCode = Field(description="Deterministic machine-readable failure code.")
    message: str = Field(min_length=1, description="Human-readable diagnostic explanation.")
    retryable: bool = Field(
        default=False,
        description=(
            "True only when retrying the same request without changing the grant may succeed."
        ),
    )
    detail: dict[str, str] = Field(
        default_factory=dict,
        description="Optional non-secret structured fields (for example provider_id, grant_id).",
    )


class IssueGrantRequest(_GrantContract):
    """Wire payload for Issuer ``issue`` requests."""

    accountable: str = Field(min_length=1)
    approved_by: str | None = None
    target_site: str = Field(default="local", min_length=1)
    permissions: list[GrantPermission] = Field(min_length=1)
    holder_slots: SlotRange = Field(default_factory=lambda: SlotRange(start=0, end=1))
    budget: GrantBudget = Field(default_factory=GrantBudget)
    lifetime: GrantLifetime
    epoch: int = Field(default=0, ge=0)
    max_delegation_depth: int = Field(default=0, ge=0)
    leaf_public_key_b64: str = Field(min_length=1)
    grant_id: str | None = None


class IssueGrantResponse(_GrantContract):
    """Wire payload for Issuer ``issue`` responses."""

    grant: Grant
    issuer_location: IssuerLocation
    summary: GrantSummary


class AcquireCredentialRequest(_GrantContract):
    """Wire payload for Issuer ``acquire_credential`` requests."""

    grant: Grant
    proof: GrantProofOfPossession
    resource: str = Field(min_length=1)
    actions: list[str] = Field(min_length=1)
    min_ttl_s: int = Field(default=0, ge=0)
    provider_id: str | None = None
    resource_server: str | None = None


class AcquireCredentialResponse(_GrantContract):
    """Wire payload for Issuer ``acquire_credential`` responses."""

    provider_id: str = Field(min_length=1)
    mode: ProviderAuthMode
    endpoint: str = Field(default="")
    credential: str = Field(default="")
    credential_type: CredentialMaterialType = Field(default="bearer")
    expires_at: str = Field(min_length=1)
    grant_id: str = Field(min_length=1)
    epoch: int = Field(default=0, ge=0)
    headers: dict[str, str] = Field(default_factory=dict)


class RevokeGrantRequest(_GrantContract):
    """Wire payload for Issuer ``revoke`` requests."""

    grant_id: str = Field(min_length=1)
    reason: str = Field(default="user_revoked")
    revoke_upstream: bool = Field(default=True)


class RevokeGrantResponse(_GrantContract):
    """Wire payload for Issuer ``revoke`` responses."""

    grant_id: str = Field(min_length=1)
    revoked: bool = Field(default=True)
    revoked_at: str = Field(min_length=1)
    upstream_revoked: int = Field(default=0, ge=0)
    detail: str = Field(default="")


class GrantRevokedPush(_GrantContract):
    """Asynchronous revocation notification pushed from Issuer to remote brokers."""

    kind: Literal["grant_revoked"] = Field(default="grant_revoked")
    grant_id: str = Field(min_length=1)
    revoked_at: str = Field(min_length=1)
    reason: str = Field(default="user_revoked")
    target_site: str = Field(default="")


class IssuerWireFrame(_GrantContract):
    """Transport-agnostic envelope forwarded verbatim by clio-relay and remote 0600 sockets."""

    schema_version: Literal["clio.issuer.v1"] = Field(
        default=ISSUER_WIRE_SCHEMA_VERSION,
        description="Issuer wire envelope version.",
    )
    frame_type: IssuerFrameType = Field(
        description="Frame direction/kind: request, response, or push.",
    )
    correlation_id: str = Field(
        default="",
        description="Opaque request ID echoed verbatim in responses; empty for push frames.",
    )
    method: IssuerMethod | None = Field(
        default=None,
        description="Issuer RPC method name on request and response frames.",
    )
    push_kind: IssuerPushKind | None = Field(
        default=None,
        description="Asynchronous notification kind on push frames.",
    )
    ok: bool = Field(
        default=True,
        description="True on successful responses and non-error frames; False on error responses.",
    )
    payload: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Serialized method request/response or push payload (opaque to relay forwarders)."
        ),
    )
    error: IssuerError | None = Field(
        default=None,
        description=(
            "Populated with a typed IssuerError when frame_type is response and ok is False."
        ),
    )

    @model_validator(mode="after")
    def _validate_frame_invariants(self) -> Self:
        if self.frame_type == "request":
            if not self.correlation_id:
                raise ValueError("request frame requires a non-empty correlation_id")
            if self.method is None:
                raise ValueError("request frame requires method")
            if self.push_kind is not None or self.error is not None:
                raise ValueError("request frame cannot carry push_kind or error")
        elif self.frame_type == "response":
            if not self.correlation_id:
                raise ValueError("response frame requires a non-empty correlation_id")
            if self.method is None:
                raise ValueError("response frame requires method")
            if self.push_kind is not None:
                raise ValueError("response frame cannot carry push_kind")
            if not self.ok and self.error is None:
                raise ValueError("error response frame (ok=False) requires error")
            if self.ok and self.error is not None:
                raise ValueError("successful response frame (ok=True) cannot carry error")
        elif self.frame_type == "push":
            if self.push_kind is None:
                raise ValueError("push frame requires push_kind")
            if self.method is not None or self.error is not None:
                raise ValueError("push frame cannot carry method or error")
        return self


__all__ = [
    "GRANT_SCHEMA_VERSION",
    "ISSUER_WIRE_SCHEMA_VERSION",
    "AcquireCredentialRequest",
    "AcquireCredentialResponse",
    "CredentialMaterialType",
    "Grant",
    "GrantBlock",
    "GrantBudget",
    "GrantErrorCode",
    "GrantLifetime",
    "GrantPermission",
    "GrantProofOfPossession",
    "GrantRevokedPush",
    "GrantStatus",
    "GrantSummary",
    "IssueGrantRequest",
    "IssueGrantResponse",
    "IssuerError",
    "IssuerFrameType",
    "IssuerLocation",
    "IssuerMethod",
    "IssuerPushKind",
    "IssuerWireFrame",
    "MintCoalescingMode",
    "ProviderAuthMode",
    "ProviderAuthSpec",
    "RevokeGrantRequest",
    "RevokeGrantResponse",
    "SlotRange",
]
