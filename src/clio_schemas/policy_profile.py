"""Canonical policy profile, privacy tier, and provenance/telemetry governance contracts.

Separates Plane A (scientific and execution provenance: exclusive choices for
``provenance.agentic.store`` and ``provenance.artifacts.provider``) from
Plane B (top-level operational and capability ``telemetry.*`` capped at the
constructive ``metadata`` tier so content can never enter telemetry).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from clio_schemas.secret_storage import SecretStoragePolicy

POLICY_PROFILE_SCHEMA_ID: Literal["clio.policy_profile.v1"] = "clio.policy_profile.v1"

AgenticProvenanceStore = Literal["native", "flowcept"]
ArtifactProvenanceProvider = Literal["native", "cmf"]
PrivacyTier = Literal["off", "metadata", "redacted", "full"]
TelemetryPrivacyTier = Literal["off", "metadata"]
OtelSignal = Literal["metrics", "traces", "logs"]
IdentityMode = Literal["anonymous", "pseudonymous_cohort", "attributed"]
PolicyDeliverySource = Literal["os_mdm", "system_file", "bundle"]
ConfigSource = Literal[
    "managed",
    "workspace",
    "user",
    "environment",
    "managed_default",
    "default",
]

PRIVACY_TIER_RANK: dict[PrivacyTier, int] = {
    "off": 0,
    "metadata": 1,
    "redacted": 2,
    "full": 3,
}


#: Settings of a profile that nothing enforced, by their path. A deployed file may carry them.
_REMOVED_SETTINGS = (
    "org_id_patterns",
    "privacy.org_id_patterns",
    "rollout",
    "workspace",
    "academic",
    "models.by_classification",
    "telemetry.max_tier",
    "telemetry.product_metrics",
    "telemetry.domain_metrics",
    "provenance.agentic.allow_dev_factory",
    "provenance.agentic.native.path",
    "provenance.agentic.flowcept.privacy_tier",
    "provenance.agentic.flowcept.settings_path",
    "provenance.artifacts.cmf",
)


def _without(value: dict[str, Any], path: Sequence[str]) -> dict[str, Any]:
    """``value`` without the key at ``path``; the given document is not changed."""
    key, *rest = path
    if key not in value:
        return value
    if not rest:
        return {name: held for name, held in value.items() if name != key}
    inner = value[key]
    return {**value, key: _without(inner, rest)} if isinstance(inner, dict) else value


class _PolicyContract(BaseModel):
    """Immutable wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class NativeStoreSettings(_PolicyContract):
    """Rotation and retention limits for the local native execution provenance store."""

    max_segment_mb: int = Field(
        default=50,
        ge=1,
        description="Rotate the active trace file into a compressed segment at this size in MiB.",
    )
    max_total_mb: int = Field(
        default=1024,
        ge=1,
        description="Maximum total size in MiB retained across rotated trace segments.",
    )
    retention_days: int = Field(
        default=30,
        ge=1,
        description="Maximum age in days before rotated trace segments are pruned.",
    )


class FlowceptStoreSettings(_PolicyContract):
    """Write-ahead spool limit for the Flowcept execution provenance store."""

    spool_max_mb: int = Field(
        default=256,
        ge=1,
        description=(
            "Maximum size in MiB for the bounded non-queryable Flowcept write-ahead spool."
        ),
    )


class AgenticProvenancePolicy(_PolicyContract):
    """Exclusive execution provenance store selection and remote privacy cap."""

    store: AgenticProvenanceStore = Field(
        default="native",
        description="Exclusive execution provenance store: native or flowcept, never both.",
    )
    max_remote_tier: PrivacyTier = Field(
        default="metadata",
        description="Upper privacy-tier cap enforced on remote execution provenance sinks.",
    )
    native: NativeStoreSettings = Field(
        default_factory=NativeStoreSettings,
        description="Settings active when store is native.",
    )
    flowcept: FlowceptStoreSettings = Field(
        default_factory=FlowceptStoreSettings,
        description="Settings active when store is flowcept.",
    )


class ArtifactProvenancePolicy(_PolicyContract):
    """Exclusive artifact custody and derivation-lineage provider selection."""

    provider: ArtifactProvenanceProvider = Field(
        default="native",
        description="Exclusive artifact lineage provider: native or cmf, never both.",
    )
    max_remote_tier: PrivacyTier = Field(
        default="redacted",
        description="Upper privacy-tier cap enforced on remote artifact lineage exports.",
    )


class ProvenancePolicy(_PolicyContract):
    """Plane A scientific and execution provenance policy."""

    agentic: AgenticProvenancePolicy = Field(
        default_factory=AgenticProvenancePolicy,
        description="Exclusive execution provenance store policy.",
    )
    artifacts: ArtifactProvenancePolicy = Field(
        default_factory=ArtifactProvenancePolicy,
        description="Exclusive artifact custody and lineage provider policy.",
    )


class TelemetrySpoolPolicy(_PolicyContract):
    """Bounded local write-ahead disk spool limits for unsent OTLP batches."""

    max_mb: int = Field(
        default=128,
        ge=1,
        description="Maximum local disk space in MiB for unsent OTLP batches.",
    )
    max_age_days: int = Field(
        default=7,
        ge=1,
        description="Maximum age in days for unsent OTLP batches in the local spool.",
    )


class TelemetryPolicy(_PolicyContract):
    """Plane B operational and capability telemetry policy (top-level telemetry.*).

    Content (prompts, results, paths, arguments, files) never enters telemetry, whatever a
    policy says, so there is no setting for it.
    """

    enabled: bool = Field(
        default=False,
        description="Whether network OTLP telemetry export is enabled; public default is false.",
    )
    signals: list[OtelSignal] = Field(
        default_factory=lambda: ["metrics", "traces", "logs"],
        description=(
            "OTLP signal types to export; sites running Flowcept may omit traces to avoid "
            "duplicate step spans."
        ),
    )
    collector_url: str = Field(
        default="",
        description="Institution-owned OTLP/HTTP collector base URL.",
    )
    allow_external_collectors: bool = Field(
        default=False,
        description=(
            "Whether telemetry may be sent outside the institution-configured collector endpoint."
        ),
    )
    identity_mode: IdentityMode = Field(
        default="anonymous",
        description="How seat identity is represented in continuous telemetry.",
    )
    org_unit: str = Field(
        default="",
        description="Optional organizational unit or pilot cohort label attached to telemetry.",
    )
    spool: TelemetrySpoolPolicy = Field(
        default_factory=TelemetrySpoolPolicy,
        description="Bounded local write-ahead disk spool limits for OTLP batches.",
    )

    @model_validator(mode="after")
    def check_unique_signals(self) -> Self:
        """Reject duplicate signal entries in telemetry.signals."""
        if len(set(self.signals)) != len(self.signals):
            raise ValueError("telemetry.signals must not contain duplicate signal names")
        return self


class ModelGovernancePolicy(_PolicyContract):
    """Approved model providers."""

    require_approved_providers: bool = Field(
        default=False,
        description=(
            "When true, only institution-vetted model providers in allowed_providers may be used."
        ),
    )
    allowed_providers: list[str] = Field(
        default_factory=list,
        description=(
            "Explicit list of approved CLIO model provider IDs; required at compile time "
            "when require_approved_providers is true."
        ),
    )


class SecurityGovernancePolicy(_PolicyContract):
    """OS sandbox, hook, and secret-storage enforcement rules."""

    sandbox_required: bool = Field(
        default=False,
        description="When true, OS sandbox enforcement cannot be disabled by users or workspaces.",
    )
    hooks_managed_only: bool = Field(
        default=False,
        description="When true, only admin-managed hooks may run.",
    )
    secret_storage: SecretStoragePolicy = Field(
        default_factory=SecretStoragePolicy,
        description="Managed constraints on how CLIO stores and revokes user credentials.",
    )


class PolicyProfile(_PolicyContract):
    """Declarative organizational policy profile (clio.policy_profile.v1)."""

    schema_id: Literal["clio.policy_profile.v1"] = Field(
        default=POLICY_PROFILE_SCHEMA_ID,
        description="Canonical schema identifier for CLIO policy profiles.",
    )
    profile_id: str = Field(
        min_length=1,
        description="Stable profile identifier (for example org-policy).",
    )
    name: str = Field(
        min_length=1,
        description="Human-readable policy profile name.",
    )
    version: str = Field(
        min_length=1,
        description="Policy profile revision string.",
    )
    description: str = Field(
        default="",
        description="Plain-language summary of what this policy governs.",
    )
    organization: str = Field(
        default="",
        description="Owning organization or institution name.",
    )
    contact_email: str = Field(
        default="",
        description="Institutional support or security contact displayed on locked settings.",
    )
    reason: str = Field(
        default="",
        description=(
            "Human-readable reason shown in the UI when a setting is locked by this policy."
        ),
    )
    provenance: ProvenancePolicy = Field(
        default_factory=ProvenancePolicy,
        description="Plane A scientific and execution provenance policy.",
    )
    telemetry: TelemetryPolicy = Field(
        default_factory=TelemetryPolicy,
        description="Plane B operational and capability telemetry policy.",
    )
    models: ModelGovernancePolicy = Field(
        default_factory=ModelGovernancePolicy,
        description="Approved model providers.",
    )
    security: SecurityGovernancePolicy = Field(
        default_factory=SecurityGovernancePolicy,
        description="OS sandbox and hook enforcement rules.",
    )

    @model_validator(mode="before")
    @classmethod
    def _ignore_removed_keys(cls, value: Any) -> Any:
        """Ignore settings a profile no longer has, so existing policy files keep loading.

        Releases up to 0.9.14 wrote all of them in every compiled profile, so the digest of a
        deployed envelope covers them: check that digest over the document, not this model.
        """
        if not isinstance(value, dict):
            return value
        for path in _REMOVED_SETTINGS:
            value = _without(value, path.split("."))
        privacy = value.get("privacy")
        return _without(value, ["privacy"]) if privacy == {} else value


class PolicyEnvelope(_PolicyContract):
    """Policy envelope normalized from OS MDM, system file, or export."""

    schema_id: Literal["clio.policy_profile.v1"] = Field(
        default=POLICY_PROFILE_SCHEMA_ID,
        description="Canonical schema identifier for the wrapped policy envelope.",
    )
    profile: PolicyProfile = Field(
        description="Declarative organizational policy profile.",
    )
    source: PolicyDeliverySource = Field(
        default="system_file",
        description="Delivery path that supplied this policy envelope.",
    )
    issued_at: str = Field(
        default="",
        description="ISO-8601 UTC timestamp when this policy envelope was compiled or issued.",
    )
    sha256: str = Field(
        default="",
        description=(
            "SHA-256 hex digest of the canonical policy payload. It finds an accidental change "
            "and does not say who wrote the policy."
        ),
    )
    locked: dict[str, Any] = Field(
        default_factory=dict,
        description="Compiled dot-path config keys unconditionally locked by this policy.",
    )
    defaults: dict[str, Any] = Field(
        default_factory=dict,
        description="Compiled dot-path config keys set as org-recommended defaults.",
    )
    lock_reasons: dict[str, str] = Field(
        default_factory=dict,
        description="Optional per-key human-readable reasons shown when a setting is locked.",
    )

    @model_validator(mode="before")
    @classmethod
    def _read_deployed_envelope(cls, value: Any) -> Any:
        """Read an envelope written by clio-schemas 0.9.14 or older.

        Every one of them carries ``enrollment_url`` and ``signature``, which were written even
        when empty: both keys are ignored, and ``sha256`` covers neither. A ``source`` of
        ``hub_enrollment`` is no longer a delivery path, and such a file reads as the default
        ``system_file``.
        """
        if not isinstance(value, dict):
            return value
        cleaned = {k: v for k, v in value.items() if k not in ("enrollment_url", "signature")}
        if cleaned.get("source") == "hub_enrollment":
            del cleaned["source"]
        return cleaned
