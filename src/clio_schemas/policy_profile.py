"""Canonical policy profile, privacy tier, and provenance/telemetry governance contracts.

Separates Plane A (scientific and execution provenance: exclusive choices for
``provenance.agentic.store`` and ``provenance.artifacts.provider``) from
Plane B (top-level operational and capability ``telemetry.*`` capped at the
constructive ``metadata`` tier so content can never enter telemetry).
"""

from __future__ import annotations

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
WorkspaceDataClass = Literal["public", "restricted_research", "confidential"]
RolloutRing = Literal["canary", "pilot", "general"]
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


class _PolicyContract(BaseModel):
    """Immutable wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class NativeStoreSettings(_PolicyContract):
    """Rotation and retention limits for the local native execution provenance store."""

    path: str = Field(
        default="",
        description=(
            "Directory for native semantic trace files; empty uses the default state traces folder."
        ),
    )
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
    """Privacy tier and write-ahead spool settings for the Flowcept execution provenance store."""

    privacy_tier: PrivacyTier = Field(
        default="metadata",
        description="Configured privacy tier for Flowcept execution provenance exports.",
    )
    settings_path: str = Field(
        default="",
        description="Path to Flowcept settings YAML; empty uses the default Flowcept config.",
    )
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
    allow_dev_factory: bool = Field(
        default=False,
        description=(
            "Whether the SDK/test-only Python trace callback hook is allowed; "
            "always false when a managed policy is active."
        ),
    )
    native: NativeStoreSettings = Field(
        default_factory=NativeStoreSettings,
        description="Settings active when store is native.",
    )
    flowcept: FlowceptStoreSettings = Field(
        default_factory=FlowceptStoreSettings,
        description="Settings active when store is flowcept.",
    )


class CmfProviderSettings(_PolicyContract):
    """Connection and privacy tier settings for the CMF artifact lineage provider."""

    privacy_tier: PrivacyTier = Field(
        default="redacted",
        description=(
            "Privacy tier applied to string metadata exported to CMF; sha256 hashes stay intact."
        ),
    )
    server_url: str = Field(
        default="",
        description="CMF server URL when using remote CMF artifact lineage.",
    )
    pipeline_name: str = Field(
        default="clio-agent",
        min_length=1,
        description="Pipeline name registered with CMF.",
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
    cmf: CmfProviderSettings = Field(
        default_factory=CmfProviderSettings,
        description="Settings active when provider is cmf.",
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

    Content (prompts, results, paths, arguments, files) can never enter telemetry:
    ``max_tier`` is restricted by schema construction to ``off`` or ``metadata``.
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
    max_tier: TelemetryPrivacyTier = Field(
        default="metadata",
        description="Hard privacy ceiling for operational telemetry; content is never allowed.",
    )
    product_metrics: bool = Field(
        default=True,
        description=(
            "Whether to emit product telemetry (cost, tokens, latency, reliability, host health)."
        ),
    )
    domain_metrics: bool = Field(
        default=True,
        description=(
            "Whether to emit domain capability telemetry "
            "(tools, viewers, skills, compute adapters)."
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
    """Approved model provider and per-classification model rules."""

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
    by_classification: dict[WorkspaceDataClass, list[str]] = Field(
        default_factory=dict,
        description="Optional per-data-classification subset of approved model provider IDs.",
    )


class WorkspaceGovernancePolicy(_PolicyContract):
    """Workspace data classification requirements."""

    require_data_classification: bool = Field(
        default=False,
        description="When true, workspaces must declare a data classification before model use.",
    )
    default_classification: WorkspaceDataClass = Field(
        default="public",
        description="Default workspace data classification when none is set.",
    )
    allowed_classifications: list[WorkspaceDataClass] = Field(
        default_factory=lambda: ["public", "restricted_research", "confidential"],
        description="Workspace data classifications permitted under this policy.",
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


class RolloutPolicy(_PolicyContract):
    """Gradual rollout ring configuration for institutional deployments."""

    ring_required: RolloutRing | None = Field(
        default=None,
        description="Optional rollout ring required for seats enrolled under this profile.",
    )
    canary_percent: int = Field(
        default=5,
        ge=0,
        le=100,
        description="Deterministic percentage of seats assigned to the canary ring.",
    )
    pilot_percent: int = Field(
        default=25,
        ge=0,
        le=100,
        description="Deterministic percentage of seats assigned to the pilot ring.",
    )
    cohort_overrides: dict[str, RolloutRing] = Field(
        default_factory=dict,
        description="Explicit cohort-to-ring assignments overriding hash bucketing.",
    )

    @model_validator(mode="after")
    def check_ring_percentages(self) -> Self:
        """Canary and pilot percentages together cannot exceed 100%."""
        if self.canary_percent + self.pilot_percent > 100:
            raise ValueError("canary_percent + pilot_percent must not exceed 100")
        return self


class AcademicDisclosurePolicy(_PolicyContract):
    """Academic attribution and provenance disclosure settings."""

    disclosure_footer: bool = Field(
        default=False,
        description=(
            "When true, session and artifact exports offer an AI and provenance disclosure block."
        ),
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
        description="Approved model provider and data-classification rules.",
    )
    workspace: WorkspaceGovernancePolicy = Field(
        default_factory=WorkspaceGovernancePolicy,
        description="Workspace data classification requirements.",
    )
    security: SecurityGovernancePolicy = Field(
        default_factory=SecurityGovernancePolicy,
        description="OS sandbox and hook enforcement rules.",
    )
    rollout: RolloutPolicy = Field(
        default_factory=RolloutPolicy,
        description="Gradual rollout ring configuration.",
    )
    academic: AcademicDisclosurePolicy = Field(
        default_factory=AcademicDisclosurePolicy,
        description="Academic attribution and provenance disclosure settings.",
    )

    @model_validator(mode="before")
    @classmethod
    def _ignore_legacy_org_id_patterns(cls, value: Any) -> Any:
        """Ignore removed org_id_patterns fields so existing policy files keep loading."""
        if not isinstance(value, dict):
            return value
        cleaned = dict(value)
        cleaned.pop("org_id_patterns", None)
        privacy = cleaned.get("privacy")
        if isinstance(privacy, dict):
            remaining = {k: v for k, v in privacy.items() if k != "org_id_patterns"}
            if not remaining:
                cleaned.pop("privacy", None)
            else:
                cleaned["privacy"] = remaining
        return cleaned


class PolicyEnvelope(_PolicyContract):
    """Verified policy envelope normalized from OS MDM, system file, or export."""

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
        description="SHA-256 hex digest of the canonical policy payload for integrity checks.",
    )
    signature: str = Field(
        default="",
        description="Optional Ed25519 signature over the canonical policy payload.",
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

        Every one of them carries ``enrollment_url``, which was written even when empty: the
        key is ignored. A ``source`` of ``hub_enrollment`` is no longer a delivery path, and
        such a file reads as the default ``system_file``.
        """
        if not isinstance(value, dict):
            return value
        cleaned = {k: v for k, v in value.items() if k != "enrollment_url"}
        if cleaned.get("source") == "hub_enrollment":
            del cleaned["source"]
        return cleaned
