"""Shared operational telemetry rollup, fleet status, and wire-preview contracts.

All rollup models represent Plane B operational and capability telemetry
(cost, tokens, cache hits, throughput, latency, errors, capability counts, and
host posture). Prompts, tool arguments/outputs, file paths, and artifact
lineage edges are excluded by schema construction.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from clio_schemas.policy_profile import (
    AgenticProvenanceStore,
    ArtifactProvenanceProvider,
    PrivacyTier,
    RolloutRing,
    TelemetryPrivacyTier,
)

TelemetryScope = Literal["local", "organization"]
CapabilityKind = Literal["tool", "skill", "viewer", "compute_adapter"]
RuntimePosture = Literal["healthy", "degraded", "error"]
RuntimeSubsystem = Literal["sandbox", "clio_core", "provenance_queue", "secret_store"]
HostOsType = Literal["windows", "darwin", "linux"]
SpoolConfirmationStatus = Literal[
    "confirmed",
    "pending",
    "flowcept_confirmation_unavailable",
    "disabled",
]


class _TelemetryContract(BaseModel):
    """Immutable wire record rejecting unknown keys and implicit coercion."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class TelemetrySummary(_TelemetryContract):
    """Headline operational KPI rollup shared by This CLIO and Organization scopes."""

    scope: TelemetryScope = Field(
        description="Rollup scope: local (This CLIO) or organization (Hub aggregator).",
    )
    window_start: str = Field(
        description="ISO-8601 UTC start timestamp of the queried aggregation window.",
    )
    window_end: str = Field(
        description="ISO-8601 UTC end timestamp of the queried aggregation window.",
    )
    total_turns: int = Field(
        default=0,
        ge=0,
        description="Total agent turns observed in the window.",
    )
    successful_turns: int = Field(
        default=0,
        ge=0,
        description="Turns that completed without error or cancellation.",
    )
    failed_turns: int = Field(
        default=0,
        ge=0,
        description="Turns that ended in an error state.",
    )
    cancelled_turns: int = Field(
        default=0,
        ge=0,
        description="Turns cancelled before completion.",
    )
    active_seats: int = Field(
        default=0,
        ge=0,
        description="Distinct active seat identifiers in the window.",
    )
    active_sessions: int = Field(
        default=0,
        ge=0,
        description="Distinct sessions observed in the window.",
    )
    input_tokens: int = Field(
        default=0,
        ge=0,
        description="Total non-cached prompt input tokens.",
    )
    output_tokens: int = Field(
        default=0,
        ge=0,
        description="Total generated output tokens.",
    )
    cache_read_tokens: int = Field(
        default=0,
        ge=0,
        description="Total prompt-cache read tokens.",
    )
    cache_creation_tokens: int = Field(
        default=0,
        ge=0,
        description="Total prompt-cache write tokens.",
    )
    reasoning_tokens: int = Field(
        default=0,
        ge=0,
        description="Total model reasoning tokens.",
    )
    total_tokens: int = Field(
        default=0,
        ge=0,
        description="Total tokens across input, output, cache, and reasoning categories.",
    )
    estimated_cost_usd: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Estimated total USD spend across model calls in the window.",
    )
    cache_hit_ratio: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Prompt-cache read tokens divided by total prompt input tokens.",
    )
    turn_latency_p50_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Median end-to-end turn duration in milliseconds.",
    )
    turn_latency_p95_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="95th-percentile end-to-end turn duration in milliseconds.",
    )
    llm_latency_p50_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Median model chat request duration in milliseconds.",
    )
    llm_latency_p95_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="95th-percentile model chat request duration in milliseconds.",
    )
    success_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Share of turns completing successfully (0.0 to 1.0).",
    )
    host_posture: RuntimePosture = Field(
        default="healthy",
        description="Worst observed runtime health posture across hosts in scope.",
    )
    degraded_hosts: int = Field(
        default=0,
        ge=0,
        description="Count of hosts currently reporting a degraded or error posture.",
    )


class TelemetryTimeseriesPoint(_TelemetryContract):
    """One time-bucketed operational metrics point for trend charts."""

    bucket_start: str = Field(
        description="ISO-8601 UTC start timestamp of this time bucket.",
    )
    bucket_end: str = Field(
        description="ISO-8601 UTC end timestamp of this time bucket.",
    )
    turns: int = Field(
        default=0,
        ge=0,
        description="Turns started or completed in this bucket.",
    )
    failed_turns: int = Field(
        default=0,
        ge=0,
        description="Failed turns in this bucket.",
    )
    active_seats: int = Field(
        default=0,
        ge=0,
        description="Distinct active seats in this bucket.",
    )
    input_tokens: int = Field(
        default=0,
        ge=0,
        description="Prompt input tokens in this bucket.",
    )
    output_tokens: int = Field(
        default=0,
        ge=0,
        description="Output tokens in this bucket.",
    )
    cache_read_tokens: int = Field(
        default=0,
        ge=0,
        description="Prompt-cache read tokens in this bucket.",
    )
    reasoning_tokens: int = Field(
        default=0,
        ge=0,
        description="Reasoning tokens in this bucket.",
    )
    estimated_cost_usd: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Estimated USD spend in this bucket.",
    )
    turn_latency_p50_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Median turn duration in milliseconds for this bucket.",
    )
    turn_latency_p95_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="95th-percentile turn duration in milliseconds for this bucket.",
    )
    error_count: int = Field(
        default=0,
        ge=0,
        description="Total typed operational errors in this bucket.",
    )
    rate_limit_errors: int = Field(
        default=0,
        ge=0,
        description="Count of 429 / rate-limit errors in this bucket.",
    )


class ModelUsageRow(_TelemetryContract):
    """Per-provider, per-model, and optional per-cohort token, spend, and latency row."""

    provider_id: str = Field(
        min_length=1,
        description="Allow-listed model provider identifier.",
    )
    model_id: str = Field(
        min_length=1,
        description="Allow-listed model identifier.",
    )
    org_unit: str = Field(
        default="",
        description="Optional organizational unit or cohort label.",
    )
    request_count: int = Field(
        default=0,
        ge=0,
        description="Number of model chat requests.",
    )
    error_count: int = Field(
        default=0,
        ge=0,
        description="Number of failed model chat requests.",
    )
    input_tokens: int = Field(
        default=0,
        ge=0,
        description="Total non-cached input tokens for this row.",
    )
    output_tokens: int = Field(
        default=0,
        ge=0,
        description="Total output tokens for this row.",
    )
    cache_read_tokens: int = Field(
        default=0,
        ge=0,
        description="Total prompt-cache read tokens for this row.",
    )
    cache_creation_tokens: int = Field(
        default=0,
        ge=0,
        description="Total prompt-cache creation tokens for this row.",
    )
    reasoning_tokens: int = Field(
        default=0,
        ge=0,
        description="Total reasoning tokens for this row.",
    )
    estimated_cost_usd: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Estimated USD spend for this provider/model/cohort.",
    )
    cache_hit_ratio: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Prompt-cache hit ratio (0.0 to 1.0).",
    )
    latency_p50_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Median request latency in milliseconds.",
    )
    latency_p95_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="95th-percentile request latency in milliseconds.",
    )


class CapabilityUsageRow(_TelemetryContract):
    """Domain capability adoption and reliability row (tools, skills, viewers, compute)."""

    capability_kind: CapabilityKind = Field(
        description="Capability category: tool, skill, viewer, or compute_adapter.",
    )
    capability_name: str = Field(
        min_length=1,
        description="Catalog-verified capability identifier or custom_mcp:<8-hex> bucket.",
    )
    tool_family: str = Field(
        default="",
        description="Optional coarse capability family (for example filesystem, compute, hdf5).",
    )
    org_unit: str = Field(
        default="",
        description="Optional organizational unit or cohort label.",
    )
    invocations: int = Field(
        default=0,
        ge=0,
        description="Total capability invocations in the window.",
    )
    success_count: int = Field(
        default=0,
        ge=0,
        description="Successful invocations in the window.",
    )
    failure_count: int = Field(
        default=0,
        ge=0,
        description="Failed invocations in the window.",
    )
    success_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Share of invocations that succeeded (0.0 to 1.0).",
    )
    duration_p50_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Median invocation duration in milliseconds.",
    )
    duration_p95_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="95th-percentile invocation duration in milliseconds.",
    )
    active_seats: int = Field(
        default=0,
        ge=0,
        description="Distinct seats that invoked this capability in the window.",
    )


class FailureHotspotRow(_TelemetryContract):
    """Grouped operational failure signature and tail-latency outlier row."""

    error_code: str = Field(
        min_length=1,
        description="Typed operational error code (never a raw exception string).",
    )
    operation_name: str = Field(
        default="",
        description="Operation or lifecycle event name where the failure occurred.",
    )
    provider_id: str = Field(
        default="",
        description="Optional model provider identifier associated with the failure.",
    )
    model_id: str = Field(
        default="",
        description="Optional model identifier associated with the failure.",
    )
    capability_name: str = Field(
        default="",
        description="Optional capability identifier associated with the failure.",
    )
    org_unit: str = Field(
        default="",
        description="Optional organizational unit or cohort label.",
    )
    occurrences: int = Field(
        default=0,
        ge=0,
        description="Total occurrences of this failure signature in the window.",
    )
    affected_seats: int = Field(
        default=0,
        ge=0,
        description="Distinct seats affected by this failure signature.",
    )
    latency_p99_ms: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="99th-percentile duration in milliseconds for affected operations.",
    )
    first_seen_at: str = Field(
        default="",
        description="ISO-8601 UTC timestamp of the first occurrence in the window.",
    )
    last_seen_at: str = Field(
        default="",
        description="ISO-8601 UTC timestamp of the latest occurrence in the window.",
    )
    sample_session_id: str | None = Field(
        default=None,
        description=(
            "Local session ID for one-click jump in This CLIO scope; always null in "
            "Organization scope."
        ),
    )


class FleetClientRow(_TelemetryContract):
    """Per-seat fleet version, rollout ring, policy alignment, and host health row."""

    seat_id: str = Field(
        min_length=1,
        description=(
            "Seat identifier per identity_mode (daily HMAC, salted cohort HMAC, or OIDC sub); "
            "never a hostname or OS username."
        ),
    )
    org_unit: str = Field(
        default="",
        description="Optional organizational unit or cohort label.",
    )
    client_version: str = Field(
        min_length=1,
        description="Reported CLIO client version string.",
    )
    os_type: HostOsType = Field(
        description="Client operating system family.",
    )
    host_arch: str = Field(
        default="",
        description="Client CPU architecture (for example x86_64 or arm64).",
    )
    rollout_ring: RolloutRing = Field(
        default="general",
        description="Active gradual rollout ring for this seat.",
    )
    policy_profile_id: str = Field(
        default="",
        description="Policy profile ID currently applied on the client.",
    )
    policy_version: str = Field(
        default="",
        description="Policy profile version currently applied on the client.",
    )
    policy_drift: bool = Field(
        default=False,
        description="True when the client's applied policy differs from the Hub target.",
    )
    sandbox_posture: RuntimePosture = Field(
        default="healthy",
        description="Current OS sandbox enforcement posture on the client.",
    )
    clio_core_posture: RuntimePosture = Field(
        default="healthy",
        description="Current embedded clio-core storage posture on the client.",
    )
    provenance_queue_posture: RuntimePosture = Field(
        default="healthy",
        description="Current provenance dispatcher queue posture on the client.",
    )
    spool_queued_bytes: int = Field(
        default=0,
        ge=0,
        description="Unsent OTLP spool bytes currently queued on the client.",
    )
    turns_in_window: int = Field(
        default=0,
        ge=0,
        description="Turns reported by this seat in the active time window.",
    )
    last_seen_at: str = Field(
        default="",
        description="ISO-8601 UTC timestamp when the Hub last received telemetry from this seat.",
    )


class TelemetryStorageStatus(_TelemetryContract):
    """Local provenance store rotation, Flowcept WAL spool, and OTLP spool status."""

    agentic_store: AgenticProvenanceStore = Field(
        default="native",
        description="Active exclusive execution provenance store.",
    )
    artifacts_provider: ArtifactProvenanceProvider = Field(
        default="native",
        description="Active exclusive artifact lineage provider.",
    )
    native_active_bytes: int = Field(
        default=0,
        ge=0,
        description="Bytes currently occupied by active native .semantic.jsonl files.",
    )
    native_rotated_bytes: int = Field(
        default=0,
        ge=0,
        description="Bytes currently occupied by compressed .semantic.jsonl.zst segments.",
    )
    native_rotated_segments: int = Field(
        default=0,
        ge=0,
        description="Number of rotated compressed native trace segments on disk.",
    )
    native_max_total_mb: int = Field(
        default=1024,
        ge=1,
        description="Configured native trace retention cap in MiB.",
    )
    native_retention_days: int = Field(
        default=30,
        ge=1,
        description="Configured native trace retention window in days.",
    )
    flowcept_spool_bytes: int = Field(
        default=0,
        ge=0,
        description="Bytes queued in the non-queryable Flowcept write-ahead spool.",
    )
    flowcept_spool_segments: int = Field(
        default=0,
        ge=0,
        description="Number of pending Flowcept write-ahead spool segment files.",
    )
    flowcept_spool_max_mb: int = Field(
        default=256,
        ge=1,
        description="Configured Flowcept write-ahead spool cap in MiB.",
    )
    flowcept_confirmation_status: SpoolConfirmationStatus = Field(
        default="disabled",
        description="Storage confirmation state for Flowcept database read-back.",
    )
    otel_enabled: bool = Field(
        default=False,
        description="Whether remote OTLP telemetry export is currently enabled.",
    )
    otel_spool_queued_bytes: int = Field(
        default=0,
        ge=0,
        description="Bytes of unsent OTLP batches queued on local disk.",
    )
    otel_spool_failed_batches: int = Field(
        default=0,
        ge=0,
        description="Count of OTLP spool batches currently awaiting retry after failure.",
    )
    otel_spool_max_mb: int = Field(
        default=128,
        ge=1,
        description="Configured OTLP local spool cap in MiB.",
    )
    otel_spool_max_age_days: int = Field(
        default=7,
        ge=1,
        description="Configured OTLP local spool maximum age in days.",
    )
    free_disk_mb: int = Field(
        default=0,
        ge=0,
        description="Observed free disk space in MiB on the state filesystem.",
    )


class WirePreviewComparison(_TelemetryContract):
    """Side-by-side comparison of Plane A provenance vs Plane B telemetry wire payloads."""

    event_type: str = Field(
        min_length=1,
        description="SemanticEvent type inspected (for example llm.response.completed).",
    )
    effective_telemetry_tier: TelemetryPrivacyTier = Field(
        default="metadata",
        description="Effective privacy tier enforced for Plane B OTLP export.",
    )
    effective_provenance_tier: PrivacyTier = Field(
        default="full",
        description="Effective privacy tier enforced for the active Plane A provenance store.",
    )
    provenance_record: dict[str, Any] = Field(
        default_factory=dict,
        description="Plane A provenance representation of the event.",
    )
    metadata_payload: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Constructive metadata-tier OTLP payload containing only allow-listed operational "
            "scalars and zero free-text content."
        ),
    )
    redacted_payload: dict[str, Any] = Field(
        default_factory=dict,
        description="Redactor v2 sanitized payload for redacted provenance or opt-in case bundles.",
    )
    redaction_rule_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Per-rule replacement counts emitted by Redactor v2.",
    )
    dropped_fields: list[str] = Field(
        default_factory=list,
        description="Field names omitted by construction from metadata_payload.",
    )
