"""Canonical token vault, site delegation, and swarm credential contracts.

Shared across clio-agent, clio-relay, and gact-tui. Secret-bearing records
(:class:`Credential`, :class:`Bundle`, :class:`Secret`, :class:`Renewal`) stay
Python-only and are never exported to UI JSON Schema / TypeScript, while all
non-secret wire contracts (``_VaultWireContract`` subclasses) are exported in
``EXPORTED_MODELS``.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, ClassVar, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    model_validator,
)

from clio_schemas.secret_storage import (
    CredentialLocationInfo,
    CredentialSwarmInfo,
    CredentialSwarmState,
    RevocationOutcome,
    SwarmOffReasonCode,
)

VAULT_BUNDLE_SCHEMA: Literal["clio.vault.bundle/v1"] = "clio.vault.bundle/v1"
VAULT_ENTRY_SCHEMA: Literal["clio.vault.entry/v1"] = "clio.vault.entry/v1"
VAULT_META_SCHEMA: Literal["clio.vault.meta/v1"] = "clio.vault.meta/v1"
VAULT_LEASE_SCHEMA: Literal["clio.vault.lease/v1"] = "clio.vault.lease/v1"
VAULT_DELEGATION_SCHEMA: Literal["clio.vault.delegation/v1"] = "clio.vault.delegation/v1"


class Upkeep(StrEnum):
    """How a vaulted credential stays alive over time."""

    NOTHING = "nothing"
    ITSELF = "itself"
    SOURCE = "source"


def _coerce_upkeep(value: Any) -> Any:
    """Allow strict wire models to accept valid string values for Upkeep."""

    if isinstance(value, Upkeep):
        return value
    if isinstance(value, str):
        try:
            return Upkeep(value)
        except ValueError:
            return value
    return value


_UpkeepField = Annotated[Upkeep, BeforeValidator(_coerce_upkeep)]


def _parse_utc_datetime(value: Any) -> datetime:
    """Parse a datetime or ISO-8601 string and normalize it to UTC."""

    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("UTC datetime string must not be empty")
        if text.endswith(("Z", "z")):
            text = f"{text[:-1]}+00:00"
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    raise ValueError(f"Expected datetime or ISO-8601 string, got {type(value).__name__}")


def _format_utc_datetime(value: datetime) -> str:
    """Serialize a UTC datetime to canonical ISO-8601 ``Z`` format."""

    utc = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    if utc.microsecond:
        return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


UtcDatetime = Annotated[
    datetime,
    BeforeValidator(_parse_utc_datetime),
    PlainSerializer(_format_utc_datetime, return_type=str, when_used="json"),
]


class _VaultSecretModel(BaseModel):
    """Frozen secret-bearing internal vault model (never exported to UI TS)."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class _VaultWireContract(BaseModel):
    """Immutable non-secret wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


# --------------------------------------------------------------------------- #
# Secret-bearing models (Python-only; never exported to JSON Schema / TS)
# --------------------------------------------------------------------------- #
class Bearer(_VaultSecretModel):
    """Bearer access token secret payload."""

    type: Literal["bearer"] = Field(
        default="bearer",
        description="Discriminator identifying a bearer token secret.",
    )
    token: str = Field(
        min_length=1,
        repr=False,
        description="Bearer token material (redacted from repr).",
    )
    extra: dict[str, str] = Field(
        default_factory=dict,
        repr=False,
        description="Additional provider-specific secret fields (redacted from repr).",
    )


class ApiKey(_VaultSecretModel):
    """Static API key secret payload."""

    type: Literal["api_key"] = Field(
        default="api_key",
        description="Discriminator identifying an API key secret.",
    )
    key: str = Field(
        min_length=1,
        repr=False,
        description="API key material (redacted from repr).",
    )


class KeyPair(_VaultSecretModel):
    """Access key ID and secret access key pair (for example S3 / cloud IAM)."""

    type: Literal["key_pair"] = Field(
        default="key_pair",
        description="Discriminator identifying a key-pair secret.",
    )
    access_key_id: str = Field(
        min_length=1,
        repr=False,
        description="Access key identifier (redacted from repr).",
    )
    secret_access_key: str = Field(
        min_length=1,
        repr=False,
        description="Secret access key material (redacted from repr).",
    )
    session_token: str | None = Field(
        default=None,
        repr=False,
        description="Optional temporary session token (redacted from repr).",
    )
    region: str | None = Field(
        default=None,
        description="Optional default region for this key pair.",
    )
    endpoint_url: str | None = Field(
        default=None,
        description="Optional custom endpoint URL for S3-compatible services.",
    )


class Password(_VaultSecretModel):
    """Username and password secret payload."""

    type: Literal["password"] = Field(
        default="password",
        description="Discriminator identifying a password secret.",
    )
    username: str = Field(
        min_length=1,
        description="Account username.",
    )
    password: str = Field(
        min_length=1,
        repr=False,
        description="Account password (redacted from repr).",
    )
    host: str | None = Field(
        default=None,
        description="Optional host name associated with this password credential.",
    )
    port: int | None = Field(
        default=None,
        description="Optional TCP port associated with this password credential.",
    )


Secret = Annotated[Bearer | ApiKey | KeyPair | Password, Field(discriminator="type")]


class Renewal(_VaultSecretModel):
    """Refresh configuration allowing a vault to renew a credential automatically."""

    refresh_token: str = Field(
        min_length=1,
        repr=False,
        description="Refresh token material (redacted from repr).",
    )
    token_endpoint: str = Field(
        min_length=1,
        description="OAuth or provider token renewal endpoint URL.",
    )
    client_id: str = Field(
        min_length=1,
        description="OAuth client identifier used for token refresh.",
    )
    client_secret: str | None = Field(
        default=None,
        repr=False,
        description="Optional OAuth client secret (redacted from repr).",
    )
    single_use: bool = Field(
        default=False,
        description="True when the refresh token rotates and is invalidated on first use.",
    )
    refresh_ends_old_secret: bool = Field(
        default=False,
        description="True when refreshing invalidates the previously issued access secret.",
    )
    renew_margin_s: int = Field(
        default=300,
        ge=1,
        description="Seconds before expiry at which proactive renewal begins.",
    )
    claim_timeout_s: int = Field(
        default=60,
        ge=5,
        description="Lock claim timeout in seconds preventing concurrent single-use refreshes.",
    )
    scopes: list[str] = Field(
        default_factory=list,
        description="Scopes requested during token refresh.",
    )
    extra_params: dict[str, str] = Field(
        default_factory=dict,
        description="Additional form parameters passed to the token endpoint.",
    )
    renewer: str = Field(
        default="oauth_refresh",
        description="Named renewal driver used by the vault.",
    )


# --------------------------------------------------------------------------- #
# Origin tagged union (used by both internal Credential and wire CredentialInfo)
# --------------------------------------------------------------------------- #
class SignedInOrigin(_VaultWireContract):
    """Credential created by signing in directly on this machine."""

    kind: Literal["signed_in"] = Field(
        default="signed_in",
        description="Origin kind for a local sign-in.",
    )


class ExternalOrigin(_VaultWireContract):
    """Credential discovered from an external CLI or environment source."""

    kind: Literal["external"] = Field(
        default="external",
        description="Origin kind for an external source.",
    )
    name: str = Field(
        min_length=1,
        description="Human-readable name of the external source (for example gh CLI or GH_TOKEN).",
    )


class DelegatedOrigin(_VaultWireContract):
    """Credential received on a site vault from a home vault."""

    kind: Literal["delegated"] = Field(
        default="delegated",
        description="Origin kind for a delegated credential received from a home vault.",
    )
    vault_id: str = Field(
        min_length=1,
        description="Stable identifier of the home vault that supplied this credential.",
    )
    vault_label: str = Field(
        min_length=1,
        description="Human-readable label of the home vault that supplied this credential.",
    )


class MintedOrigin(_VaultWireContract):
    """Credential minted on demand from a parent credential for a site delegation."""

    kind: Literal["minted"] = Field(
        default="minted",
        description="Origin kind for a minted child credential.",
    )
    parent_id: str = Field(
        min_length=1,
        description="Vault entry ID of the parent credential used to mint this secret.",
    )
    provider_ref: str = Field(
        default="",
        description="Provider-side identifier for the minted token, used to delete it on recall.",
    )


Origin = Annotated[
    SignedInOrigin | ExternalOrigin | DelegatedOrigin | MintedOrigin,
    Field(discriminator="kind"),
]


class VaultIdentity(_VaultWireContract):
    """Non-secret identity of a home or site vault."""

    id: str = Field(
        min_length=1,
        description="Stable vault identifier.",
    )
    label: str = Field(
        min_length=1,
        description="Human-readable vault label (for example hostname or site name).",
    )
    role: Literal["home", "site"] = Field(
        default="home",
        description="Whether this vault acts as a user home vault or a remote site vault.",
    )


class Credential(_VaultSecretModel):
    """Complete vault entry including secret material (Python-only, never exported to UI TS)."""

    schema_version: Literal["clio.vault.entry/v1"] = Field(
        default=VAULT_ENTRY_SCHEMA,
        description="Vault entry schema version.",
    )
    id: str = Field(
        min_length=1,
        description=(
            "Canonical entry ID: '<provider>/<account>' or '<provider>/<account>/<resource>'."
        ),
    )
    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    kind: str = Field(
        min_length=1,
        description="Credential kind (for example oauth_token, api_key, pat).",
    )
    account: str = Field(
        default="default",
        min_length=1,
        description="Account identifier within the provider.",
    )
    resource: str | None = Field(
        default=None,
        description="Optional resource scope (for example a Globus resource server).",
    )
    secret: Secret = Field(
        repr=False,
        description="Secret payload (redacted from repr).",
    )
    renewal: Renewal | None = Field(
        default=None,
        repr=False,
        description="Optional renewal configuration (redacted from repr).",
    )
    upkeep: _UpkeepField = Field(
        description="How this credential stays alive: nothing, itself, or source.",
    )
    expires_at: UtcDatetime | None = Field(
        default=None,
        description="Optional UTC timestamp when the current secret stops working.",
    )
    renew_until: UtcDatetime | None = Field(
        default=None,
        description="Optional UTC timestamp after which renewal is no longer possible.",
    )
    origin: Origin = Field(
        description="Where this credential came from.",
    )
    rejected_at: UtcDatetime | None = Field(
        default=None,
        description="Optional UTC timestamp when upstream rejected this credential.",
    )
    updated_at: UtcDatetime = Field(
        description="UTC timestamp when this entry was last written or renewed.",
    )
    scopes: list[str] = Field(
        default_factory=list,
        description="Granted scopes associated with this credential.",
    )
    metadata: dict[str, str] = Field(
        default_factory=dict,
        description="Non-secret auxiliary metadata stored with this credential.",
    )

    def secret_values(self) -> set[str]:
        """Return every non-empty secret string on this entry for trace/log redaction."""

        values: set[str] = set()
        if isinstance(self.secret, Bearer):
            values.add(self.secret.token)
            for extra_val in self.secret.extra.values():
                if extra_val:
                    values.add(extra_val)
        elif isinstance(self.secret, ApiKey):
            values.add(self.secret.key)
        elif isinstance(self.secret, KeyPair):
            values.add(self.secret.access_key_id)
            values.add(self.secret.secret_access_key)
            if self.secret.session_token:
                values.add(self.secret.session_token)
        elif isinstance(self.secret, Password):
            values.add(self.secret.password)
        if self.renewal is not None:
            values.add(self.renewal.refresh_token)
            if self.renewal.client_secret:
                values.add(self.renewal.client_secret)
        values.discard("")
        return values


class Bundle(BaseModel):
    """Secret-bearing credential bundle pushed from a home vault to a site vault (Python-only)."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal["clio.vault.bundle/v1"] = Field(
        default=VAULT_BUNDLE_SCHEMA,
        alias="schema",
        description="Vault bundle wire schema identifier.",
    )
    entry_schema: Literal["clio.vault.entry/v1"] = Field(
        default=VAULT_ENTRY_SCHEMA,
        description="Schema version of the credential entries carried in this bundle.",
    )
    delegation_id: str = Field(
        min_length=1,
        description="Stable delegation identifier tracking this site lease.",
    )
    from_vault: VaultIdentity = Field(
        description="Identity of the home vault supplying this bundle.",
    )
    lease_until: UtcDatetime | None = Field(
        default=None,
        description="Optional UTC timestamp when this site lease expires.",
    )
    until_recalled: bool = Field(
        default=False,
        description="True when this lease remains active until explicitly recalled.",
    )
    entries: list[Credential] = Field(
        default_factory=list,
        repr=False,
        description="Credential entries delivered to the site vault (redacted from repr).",
    )

    @model_validator(mode="after")
    def _validate_lease_bound(self) -> Self:
        if self.lease_until is None and not self.until_recalled:
            raise ValueError("Bundle must specify either lease_until or until_recalled=True")
        return self


# --------------------------------------------------------------------------- #
# Non-secret wire contracts (exported to JSON Schema & TypeScript)
# --------------------------------------------------------------------------- #
AskMode = Literal["every_launch", "once_per_site", "never"]
ProbeStatus = Literal["ok", "rejected", "unreachable", "skipped"]
DelegationState = Literal[
    "working",
    "needs_home",
    "needs_site_signin",
    "needs_provider_signin",
    "taking_back",
    "ended",
]
VaultErrorCode = Literal[
    "credential_missing",
    "credential_expired",
    "sign_in_required",
    "consent_required",
    "renewal_failed",
    "ambiguous_account",
    "swarm_off",
    "policy_blocked",
    "vault_locked",
]
ExcludedReasonCode = Literal[
    "claude_terms",
    "host_cloud_signin",
    "github_app_rotation",
    "local_only",
    "policy_disabled",
    "user_disabled",
    "custom",
    "not_signed_in",
    "site_unsupported",
    "clio_missing",
    "clio_outdated",
    "policy_blocked",
]
SiteProblemCode = Literal[
    "site_unsupported",
    "clio_missing",
    "clio_outdated",
    "policy_blocked",
    "unreachable",
    "needs_sign_in",
]


class CredentialInfo(_VaultWireContract):
    """Non-secret metadata view of one credential stored in a vault."""

    id: str = Field(
        min_length=1,
        description="Canonical vault entry identifier.",
    )
    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    provider_title: str = Field(
        default="",
        description="Human-readable provider name.",
    )
    kind: str = Field(
        min_length=1,
        description="Credential kind (for example oauth_token, api_key, pat).",
    )
    account: str = Field(
        min_length=1,
        description="Account identifier within the provider.",
    )
    resource: str | None = Field(
        default=None,
        description="Optional resource scope for this credential.",
    )
    upkeep: _UpkeepField = Field(
        description="How this credential stays alive: nothing, itself, or source.",
    )
    expires_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when the current secret expires.",
    )
    renew_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp after which renewal stops.",
    )
    origin: Origin = Field(
        description="Provenance describing where this credential came from.",
    )
    rejected_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when upstream rejected this credential.",
    )
    updated_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when this entry was last updated.",
    )
    lease_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when the active site lease expires.",
    )
    leased_from: list[VaultIdentity] = Field(
        default_factory=list,
        description="Home vaults currently leasing this credential to a site vault.",
    )
    location: CredentialLocationInfo | None = Field(
        default=None,
        description="Optional storage posture and swarm sharing metadata for this credential.",
    )


class DelegationItemPlan(_VaultWireContract):
    """One provider credential planned for delivery to a target site."""

    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    provider_title: str = Field(
        min_length=1,
        description="Human-readable provider name.",
    )
    credential_id: str = Field(
        min_length=1,
        description="Source vault credential entry identifier.",
    )
    account: str = Field(
        min_length=1,
        description="Account identifier being shared.",
    )
    kind: str = Field(
        min_length=1,
        description="Credential kind being shared.",
    )
    upkeep: _UpkeepField = Field(
        description="How the delivered credential stays alive on the site.",
    )
    mode: Literal["copy", "mint"] = Field(
        default="copy",
        description="Whether the site receives a copy of the credential or a minted child token.",
    )
    reused_existing: bool = Field(
        default=False,
        description="True when the site already holds a valid credential that will be reused.",
    )
    expires_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when the delivered secret expires.",
    )
    renew_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp after which renewal stops.",
    )
    duration_seconds: int | None = Field(
        default=None,
        ge=1,
        description="Optional lifetime in seconds of one copy when kept alive from home.",
    )
    swarm: CredentialSwarmInfo = Field(
        description="Swarm behavior summary shown to the user before approval.",
    )


class ExcludedProviderPlan(_VaultWireContract):
    """One provider excluded from a planned site delegation, with plain-language reason."""

    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    provider_title: str = Field(
        min_length=1,
        description="Human-readable provider name.",
    )
    reason_code: ExcludedReasonCode = Field(
        description="Structured reason why this provider is excluded from the delegation.",
    )
    reason: str = Field(
        description="Plain-language explanation shown to the user.",
    )
    swarm: CredentialSwarmInfo | None = Field(
        default=None,
        description="Optional swarm state explaining the provider's sharing posture.",
    )


class SiteTargetStatus(_VaultWireContract):
    """Readiness and vault capability status for one target site in a delegation plan."""

    site_id: str = Field(
        min_length=1,
        description="Stable target site identifier.",
    )
    site_label: str = Field(
        min_length=1,
        description="Human-readable target site name.",
    )
    supported: bool = Field(
        default=True,
        description="True when this target site can receive a token-vault bundle.",
    )
    vault_dir: str = Field(
        default="",
        description="Non-secret vault directory path on the target site when known.",
    )
    store_kind: Literal["owner_file", "os_keyring"] = Field(
        default="owner_file",
        description="Vault storage backend used on the target site.",
    )
    problem_code: SiteProblemCode | None = Field(
        default=None,
        description="Optional structured problem code when supported is False or action is needed.",
    )
    problem: str = Field(
        default="",
        description="Optional plain-language explanation of the site problem.",
    )


class DelegationPlan(_VaultWireContract):
    """Dry-run plan presented for user review before sharing credentials with target sites."""

    plan_id: str = Field(
        min_length=1,
        description="Unique identifier for this delegation plan.",
    )
    sites: list[SiteTargetStatus] = Field(
        description="Target sites evaluated for this delegation.",
    )
    items: list[DelegationItemPlan] = Field(
        description="Provider credentials that will be shared with the target sites.",
    )
    excluded: list[ExcludedProviderPlan] = Field(
        default_factory=list,
        description="Providers excluded from this delegation and why.",
    )
    lease_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when the planned lease ends.",
    )
    until_recalled: bool = Field(
        default=False,
        description="True when the planned lease continues until explicitly recalled.",
    )
    lease_shortened_by_policy: bool = Field(
        default=False,
        description="True when managed policy capped the requested lease duration.",
    )
    max_lease_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC ceiling enforced by managed policy.",
    )
    requires_approval: bool = Field(
        default=True,
        description="True when user confirmation is required before pushing the bundle.",
    )
    ask_mode: AskMode = Field(
        default="every_launch",
        description="Current prompt cadence configured for this site.",
    )
    suggested_ask_mode: AskMode = Field(
        default="once_per_site",
        description="Recommended prompt cadence offered in the approval dialog.",
    )


class PendingDelegationPrompt(_VaultWireContract):
    """Pending user approval prompt requesting confirmation for a DelegationPlan."""

    request_id: str = Field(
        min_length=1,
        description="Unique prompt request identifier used to approve or decline.",
    )
    created_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when the approval prompt was created.",
    )
    plan: DelegationPlan = Field(
        description="Delegation plan awaiting user approval.",
    )
    session_id: str | None = Field(
        default=None,
        description="Optional session identifier that triggered this delegation prompt.",
    )
    run_label: str = Field(
        default="",
        description="Optional human-readable label for the swarm or remote run requesting access.",
    )


class DelegationEntryReport(_VaultWireContract):
    """Per-entry outcome reported by a site vault after receiving a credential bundle."""

    id: str = Field(
        min_length=1,
        description="Vault credential entry identifier.",
    )
    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    stored: bool = Field(
        description="True when the site vault stored or updated this entry.",
    )
    kept_existing_longer_lived: bool = Field(
        default=False,
        description="True when the site kept an existing entry that outlives the incoming one.",
    )
    probe: ProbeStatus = Field(
        default="ok",
        description="Result of the site's non-secret credential probe after receive.",
    )
    http_status: int | None = Field(
        default=None,
        description="Optional HTTP status code observed during the post-receive probe.",
    )
    expires_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC expiration timestamp of the active entry on the site.",
    )
    detail: str = Field(
        default="",
        description="Optional non-secret diagnostic note.",
    )


class ReceiveReport(_VaultWireContract):
    """Summary returned by a site vault after applying a received bundle."""

    delegation_id: str = Field(
        min_length=1,
        description="Delegation identifier from the received bundle.",
    )
    site_vault: VaultIdentity = Field(
        description="Identity of the site vault that received the bundle.",
    )
    swept_count: int = Field(
        default=0,
        ge=0,
        description="Number of expired lease entries swept during receive.",
    )
    entries: list[DelegationEntryReport] = Field(
        default_factory=list,
        description="Per-entry storage and probe outcomes.",
    )


class DelegationProviderSummary(_VaultWireContract):
    """Summary of one provider credential active under a site delegation."""

    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    provider_title: str = Field(
        min_length=1,
        description="Human-readable provider name.",
    )
    credential_id: str = Field(
        min_length=1,
        description="Vault credential entry identifier.",
    )
    account: str = Field(
        min_length=1,
        description="Account identifier shared under this delegation.",
    )
    upkeep: _UpkeepField = Field(
        description="How this delegated credential stays alive.",
    )
    minted_provider_ref: str = Field(
        default="",
        description=(
            "Provider-side token reference when minted on demand, empty for copied secrets."
        ),
    )
    expires_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC expiration timestamp of the site copy.",
    )
    probe: ProbeStatus = Field(
        default="ok",
        description="Latest observed probe status for this provider on the site.",
    )


class Delegation(_VaultWireContract):
    """Durable record of one home-to-site credential delegation."""

    id: str = Field(
        min_length=1,
        description="Unique delegation identifier.",
    )
    site_id: str = Field(
        min_length=1,
        description="Target site identifier.",
    )
    site_label: str = Field(
        min_length=1,
        description="Human-readable target site name.",
    )
    from_vault: VaultIdentity = Field(
        description="Identity of the home vault that created this delegation.",
    )
    providers: list[DelegationProviderSummary] = Field(
        description="Providers included in this delegation.",
    )
    lease_until: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when this delegation lease expires.",
    )
    until_recalled: bool = Field(
        default=False,
        description="True when this delegation remains active until explicitly recalled.",
    )
    state: DelegationState = Field(
        default="working",
        description="Current operational state of this delegation.",
    )
    needs_home_by: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC deadline by which home must push a fresh copy.",
    )
    attention_provider: str | None = Field(
        default=None,
        description="Optional provider ID requiring user action when state is not working.",
    )
    last_error_code: str = Field(
        default="",
        description="Optional machine-readable code from the last failed upkeep or recall attempt.",
    )
    last_error: str = Field(
        default="",
        description="Optional plain-language description of the last failure.",
    )
    created_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when this delegation was created.",
    )
    updated_at: str = Field(
        min_length=1,
        description="ISO-8601 UTC timestamp when this delegation was last updated.",
    )
    ended_at: str | None = Field(
        default=None,
        description="Optional ISO-8601 UTC timestamp when this delegation ended or was recalled.",
    )


class RecallResult(_VaultWireContract):
    """Truthful outcome of taking back (recalling) a site delegation."""

    delegation_id: str = Field(
        min_length=1,
        description="Identifier of the delegation being recalled.",
    )
    site_id: str = Field(
        min_length=1,
        description="Identifier of the target site.",
    )
    site_reached: bool = Field(
        description="True when the site vault was reached and instructed to drop the lease.",
    )
    entries_released: int = Field(
        default=0,
        ge=0,
        description="Number of credential entries deleted or released on the site vault.",
    )
    minted_deleted: list[str] = Field(
        default_factory=list,
        description="Provider IDs whose minted child tokens were deleted upstream.",
    )
    sessions_revoked: list[str] = Field(
        default_factory=list,
        description="Provider IDs whose upstream sessions were revoked.",
    )
    copied_still_valid: list[str] = Field(
        default_factory=list,
        description=(
            "Provider IDs whose copied credentials could not be revoked remotely and may "
            "remain valid until rotated or expired."
        ),
    )
    manage_urls: dict[str, str] = Field(
        default_factory=dict,
        description="Provider ID to account management URL for manual token rotation.",
    )
    detail: str = Field(
        default="",
        description="Optional plain-language summary of partial or offline recall outcomes.",
    )


class SignOutResult(_VaultWireContract):
    """Outcome of signing out a provider credential across home and delegated sites."""

    credential_id: str = Field(
        min_length=1,
        description="Vault credential entry identifier that was signed out.",
    )
    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier.",
    )
    recalled_sites: list[str] = Field(
        default_factory=list,
        description="Site IDs reached and cleaned up during sign-out.",
    )
    pending_recall_sites: list[str] = Field(
        default_factory=list,
        description="Site IDs that could not be reached and remain queued for recall.",
    )
    revocation: RevocationOutcome = Field(
        description="Upstream revocation and local purge outcome for this provider.",
    )


class VaultErrorPayload(_VaultWireContract):
    """Non-secret structured error payload returned when a vault operation cannot proceed."""

    code: VaultErrorCode = Field(
        description="Machine-readable vault error code.",
    )
    provider: str = Field(
        min_length=1,
        description="Catalog provider identifier associated with the error.",
    )
    account: str = Field(
        default="",
        description="Optional account identifier associated with the error.",
    )
    resource: str | None = Field(
        default=None,
        description="Optional resource scope associated with the error.",
    )
    message: str = Field(
        min_length=1,
        description="Plain-language explanation and remediation guidance.",
    )
    home_vaults: list[VaultIdentity] = Field(
        default_factory=list,
        description="Home vaults that can supply or refresh this credential.",
    )
    accounts: list[str] = Field(
        default_factory=list,
        description="Available account identifiers when code is 'ambiguous_account'.",
    )
    manage_url: str | None = Field(
        default=None,
        description="Optional provider URL where the user can resolve sign-in or consent.",
    )


# --------------------------------------------------------------------------- #
# Typed Python exception hierarchy
# --------------------------------------------------------------------------- #
class VaultError(Exception):
    """Base typed exception raised by token-vault operations."""

    default_code: ClassVar[VaultErrorCode] = "credential_missing"

    def __init__(
        self,
        provider: str,
        message: str,
        *,
        code: VaultErrorCode | None = None,
        account: str = "",
        resource: str | None = None,
        home_vaults: Iterable[VaultIdentity] = (),
        accounts: Iterable[str] = (),
        manage_url: str | None = None,
    ) -> None:
        self.code: VaultErrorCode = code or self.default_code
        self.provider = provider
        self.account = account
        self.resource = resource
        self.message = message
        self.home_vaults: tuple[VaultIdentity, ...] = tuple(home_vaults)
        self.accounts: tuple[str, ...] = tuple(accounts)
        self.manage_url = manage_url
        super().__init__(message)

    def to_payload(self) -> VaultErrorPayload:
        """Return the non-secret wire error payload for API and UI surfaces."""

        return VaultErrorPayload(
            code=self.code,
            provider=self.provider,
            account=self.account,
            resource=self.resource,
            message=self.message,
            home_vaults=list(self.home_vaults),
            accounts=list(self.accounts),
            manage_url=self.manage_url,
        )


class CredentialMissing(VaultError):
    """No credential exists in the vault for the requested provider and account."""

    default_code: ClassVar[VaultErrorCode] = "credential_missing"


class CredentialExpired(VaultError):
    """The credential has expired and cannot be renewed automatically."""

    default_code: ClassVar[VaultErrorCode] = "credential_expired"


class SignInRequired(VaultError):
    """Interactive sign-in is required on this machine or for this provider."""

    default_code: ClassVar[VaultErrorCode] = "sign_in_required"


class ConsentRequired(VaultError):
    """Additional provider consent or scope approval is required."""

    default_code: ClassVar[VaultErrorCode] = "consent_required"


class RenewalFailed(VaultError):
    """Automatic renewal failed for a vaulted credential."""

    default_code: ClassVar[VaultErrorCode] = "renewal_failed"


class AmbiguousAccount(VaultError):
    """Multiple accounts exist for a provider and the caller did not choose one."""

    default_code: ClassVar[VaultErrorCode] = "ambiguous_account"


class SwarmOff(VaultError):
    """Swarm sharing is turned off or disallowed for this provider."""

    default_code: ClassVar[VaultErrorCode] = "swarm_off"


__all__ = [
    "VAULT_BUNDLE_SCHEMA",
    "VAULT_DELEGATION_SCHEMA",
    "VAULT_ENTRY_SCHEMA",
    "VAULT_LEASE_SCHEMA",
    "VAULT_META_SCHEMA",
    "AmbiguousAccount",
    "ApiKey",
    "AskMode",
    "Bearer",
    "Bundle",
    "ConsentRequired",
    "Credential",
    "CredentialExpired",
    "CredentialInfo",
    "CredentialMissing",
    "CredentialSwarmInfo",
    "CredentialSwarmState",
    "DelegatedOrigin",
    "Delegation",
    "DelegationEntryReport",
    "DelegationItemPlan",
    "DelegationPlan",
    "DelegationProviderSummary",
    "DelegationState",
    "ExcludedProviderPlan",
    "ExcludedReasonCode",
    "ExternalOrigin",
    "KeyPair",
    "MintedOrigin",
    "Origin",
    "Password",
    "PendingDelegationPrompt",
    "ProbeStatus",
    "RecallResult",
    "ReceiveReport",
    "Renewal",
    "RenewalFailed",
    "Secret",
    "SignInRequired",
    "SignOutResult",
    "SignedInOrigin",
    "SiteProblemCode",
    "SiteTargetStatus",
    "SwarmOff",
    "SwarmOffReasonCode",
    "Upkeep",
    "UtcDatetime",
    "VaultError",
    "VaultErrorCode",
    "VaultErrorPayload",
    "VaultIdentity",
]
