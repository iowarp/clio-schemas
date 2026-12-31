"""Canonical GACT 0.3 message-block vocabulary."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel


class _ClosedBlock(BaseModel):
    """Shared strict fields carried by every GACT 0.3 message block."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    id: str
    agent_id: str | None = None
    sequence: int | None = Field(default=None, gt=0)
    stream_source: str | None = None
    channel: str | None = None


class TextMessageBlock(_ClosedBlock):
    """Assistant or user prose."""

    type: Literal["text"]
    text: str
    streaming: bool | None = None


class ReasoningMessageBlock(_ClosedBlock):
    """Provider reasoning or semantic next-thought narration."""

    type: Literal["reasoning"]
    text: str
    streaming: bool | None = None
    source: str | None = None
    provider_source: str | None = None
    default_collapsed: bool | None = None
    started_at: str | None = Field(
        default=None,
        description="CLIO-observed first reasoning delta, not provider scheduling time.",
    )
    completed_at: str | None = Field(
        default=None, description="CLIO-observed closure of this reasoning passage."
    )
    duration_ms: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
        description="Monotonic elapsed time for this reasoning passage; excludes tool execution.",
    )


class ToolMessageBlock(_ClosedBlock):
    """Reference to one tool invocation."""

    type: Literal["tool"]
    tool_id: str
    thought: str | None = None


class PlanMessageBlock(_ClosedBlock):
    """Plan content emitted in causal order."""

    type: Literal["plan"]
    title: str
    detail: str | None = None


class TaskMessageBlock(_ClosedBlock):
    """Reference to one task."""

    type: Literal["task"]
    task_id: str


class SubagentMessageBlock(_ClosedBlock):
    """Reference to one child-agent run."""

    type: Literal["subagent"]
    subagent_id: str


class ArtifactMessageBlock(_ClosedBlock):
    """Reference to one artifact."""

    type: Literal["artifact"]
    artifact_id: str


ResourceDeliveryRepresentation = Literal[
    "native",
    "bounded_tools",
    "structured_document",
    "sandbox",
    "retrieval",
    "metadata_only",
]


class ResourceDelivery(BaseModel):
    """How the agent was given an attached resource: its persisted delivery decision."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    representation: ResourceDeliveryRepresentation
    evidence_source: str | None = Field(
        default=None, description="What the delivery decision was based on."
    )
    reason: str | None = Field(
        default=None, description="Why this representation was chosen, for display."
    )


class ResourceMessageBlock(_ClosedBlock):
    """Reference to one workspace resource attached to the message (a composer upload)."""

    type: Literal["resource"]
    resource_id: str
    resource_revision: str = Field(
        description="Revision of the resource the message refers to; a string, not a count."
    )
    workspace_id: str
    name: str = Field(description="Display name of the resource.")
    media_type: str
    delivery: ResourceDelivery | None = None


class ActionCardBehavior(BaseModel):
    """Registered action-card behavior with forward-compatible parameters."""

    model_config = ConfigDict(extra="allow", strict=True, frozen=True)

    kind: str
    handle_id: str | None = None
    reason: str | None = None


class ActionCardAction(BaseModel):
    """One action exposed by an action card."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    id: str
    label: str
    enabled: bool = True
    behavior: ActionCardBehavior


class ActionCardMessageBlock(_ClosedBlock):
    """Interactive action-card block."""

    type: Literal["action_card"]
    title: str
    detail: str | None = None
    source: str | None = None
    severity: str | None = None
    status: str | None = None
    actions: list[ActionCardAction]


class A2UIMessageBlock(_ClosedBlock):
    """Reference to one durable A2UI surface."""

    type: Literal["a2ui"]
    surface_id: str


class CitationMessageBlock(_ClosedBlock):
    """Citation label and target URI."""

    type: Literal["citation"]
    label: str
    uri: str


class DiffMessageBlock(_ClosedBlock):
    """Unified file diff."""

    type: Literal["diff"]
    path: str
    unified_diff: str


class ErrorMessageBlock(_ClosedBlock):
    """Typed, recoverable or terminal error."""

    type: Literal["error"]
    code: str
    message: str
    recoverable: bool


class RoutingMessageBlock(_ClosedBlock):
    """Routing or compaction metadata visible to the user."""

    type: Literal["routing"]
    label: str
    detail: str | None = None


class InjectionBehavior(BaseModel):
    """A behavior of a plugin (a hook) that gave the agent text, as a person knows it."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    id: str = Field(
        description="``<plugin>.<name>``, or the id of an entry of the person's ``hooks.json``."
    )
    title: str = Field(default="", description="Its author's title; empty: it has none.")
    plugin: str = Field(
        default="", description="The plugin's id; empty for an entry of ``hooks.json``."
    )


class InjectionMetadata(BaseModel):
    """What a compaction's record (``source: "summarization"``) stands for: the messages
    it summarized, the messages kept verbatim beside it, and the system prompt in force.
    Of what a plugin's behaviors did (``source: "hook"``): who they are."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    derived_from: list[str] | None = Field(
        default=None, description="The context segments the summary replaced."
    )
    compacted_message_ids: list[str] | None = Field(
        default=None,
        description="The messages the summary stands for; their count is the number summarized.",
    )
    kept_message_ids: list[str] | None = Field(
        default=None, description="The messages the agent still sees verbatim after compaction."
    )
    system_prompt: str | None = Field(
        default=None,
        description=(
            "The system prompt in force when the compaction ran. Absent when the agent "
            "has not recorded one, e.g. a manual compaction just after a restart."
        ),
    )
    behaviors: list[InjectionBehavior] | None = Field(
        default=None,
        description="The behaviors that gave the text, in order: several can be joined in one.",
    )


class InjectionMessageBlock(_ClosedBlock):
    """Data the harness (CLIO) gave the agent: a plan reminder, the todo list, a path
    suggestion, a saved oversize result, a hook's effect. ``source`` names what it is;
    ``text`` is exactly what the agent got; ``call_id`` ties a note to its tool call.

    ``source: "summarization"`` is a compaction's record: ``text`` is the summary the
    agent continues from, ``trigger`` says who asked for it (``auto`` or ``manual``)
    and ``compaction_id`` names that compaction; ``metadata`` lists the messages it
    summarized and kept, and the system prompt in force. ``variants_id`` / ``try_index``
    mean the block belongs to that variant try's tab (e.g. Refine advice given inside a
    try).
    """

    type: Literal["injection"]
    source: str
    text: str
    call_id: str | None = None
    trigger: Literal["auto", "manual"] | None = None
    compaction_id: str | None = None
    variants_id: str | None = None
    try_index: int | None = Field(default=None, ge=0)
    metadata: InjectionMetadata | None = None


StallKind = Literal["silent", "runtime_lost", "phase", "resend"]
StallAction = Literal["fail", "resend"]
StallOutcome = Literal["answered", "closed"]


class NoticeMetadata(BaseModel):
    """Who produced a notice and what it records.

    An answer hook's notice names the hook and the answer part its revision replaces.
    A model call that stalled (``source: "model_stream_stall"``) carries its typed stall
    record: what went quiet, how the call was ended or resent, how many tries it took,
    and how the episode settled. Clients write that row in the person's language from
    these fields and show them under technical details. What a plugin's behavior did to a
    turn (``hook_prompt_changed``, ``hook_prompt_answered``, ``hook_turn_finished``,
    ``hook_follow_up``, ``hook_model_again``) says who did it and their reason.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    hook: str | None = Field(default=None, description="The answer hook that added the notice.")
    revises: str | None = Field(
        default=None, description="The answer part a hook's revision replaces."
    )
    by: list[str] | None = Field(
        default=None,
        description=(
            "The plugins' behaviors a ``hook_*`` notice is about, by the names a person knows."
        ),
    )
    reason: str | None = Field(
        default=None, description="What that behavior said of it, in its author's words."
    )
    provider: str | None = Field(
        default=None, description="The provider id of the stalled model call."
    )
    stall: StallKind | None = Field(
        default=None,
        description=(
            "What stalled: the model sent no output (silent), its runtime stopped "
            "answering (runtime_lost), a setup or send phase made no progress (phase), "
            "or the provider's idle limit made the call be sent again (resend)."
        ),
    )
    action: StallAction | None = Field(
        default=None, description="What was done: the call was ended (fail) or sent again."
    )
    phase: str | None = Field(
        default=None, description="The provider phase that made no progress (stall phase)."
    )
    tries: int | None = Field(
        default=None, ge=1, description="Tries in a row that stalled the same way."
    )
    max_tries: int | None = Field(
        default=None, ge=1, description="Tries the call gets before the reply stops."
    )
    retry_attempt: int | None = Field(default=None, ge=1, description="The try a resend started.")
    settled: StallOutcome | None = Field(
        default=None,
        description="How the episode ended: a later try answered, or the turn closed.",
    )
    answered_try: int | None = Field(
        default=None, ge=1, description="The try that answered, when settled is answered."
    )
    model: str | None = Field(default=None, description="The model id of the call.")
    model_label: str | None = Field(default=None, description="The model's display name.")
    provider_label: str | None = Field(default=None, description="The provider's display name.")
    reasoning_effort: str | None = Field(
        default=None, description="The reasoning effort the call asked for, if any."
    )
    silent_s: float | None = Field(
        default=None, ge=0, description="Seconds the call went without output."
    )
    limit_s: float | None = Field(
        default=None, ge=0, description="The silence limit, in seconds, that ended the call."
    )
    next_wait_s: float | None = Field(
        default=None, ge=0, description="Seconds the resent call waits before its next check."
    )
    ping_failed: bool | None = Field(
        default=None, description="Whether the provider runtime failed a liveness ping."
    )
    ping_error: str | None = Field(
        default=None, description="Why the liveness ping failed, when it did."
    )


class NoticeMessageBlock(_ClosedBlock):
    """A service notice recorded in the transcript, e.g. a failed compaction
    (``source: "compaction_failed"``) or a model call that stalled
    (``source: "model_stream_stall"``). It is never shown to the model. ``code`` is the
    typed reason; ``trigger`` / ``compaction_id`` tie a compaction notice to its run."""

    type: Literal["notice"]
    source: str
    text: str
    code: str | None = None
    trigger: Literal["auto", "manual"] | None = None
    compaction_id: str | None = None
    metadata: NoticeMetadata | None = None


ContextReferenceKind = Literal[
    "workspace_file",
    "artifact",
    "session",
    "agent_run",
    "evidence_source",
    "context_frame",
    "diff",
    "plan",
    "plugin_item",
]


class ContextReferenceMessageBlock(_ClosedBlock):
    """Something the user pointed the message at: a workspace file, artifact, session,
    agent run, evidence source, context frame, diff or plan, pinned at one revision; or a
    thing a plugin named (``plugin_item``), whose ``ref_id`` is ``<plugin>/<mention>/<item>``."""

    type: Literal["context_reference"]
    ref_kind: ContextReferenceKind
    ref_id: str
    label: str = Field(description="Display name of the referenced item.")
    revision: str = Field(description="Revision the message refers to; a string, not a count.")
    media_type: str
    navigation: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Where a client opens the item, e.g. {workspace_id, path} for a file or "
            "{workspace_id, session_id} for a session."
        ),
    )


MessageBlockValue = Annotated[
    TextMessageBlock
    | ReasoningMessageBlock
    | ToolMessageBlock
    | PlanMessageBlock
    | TaskMessageBlock
    | SubagentMessageBlock
    | ArtifactMessageBlock
    | ActionCardMessageBlock
    | A2UIMessageBlock
    | CitationMessageBlock
    | DiffMessageBlock
    | ErrorMessageBlock
    | RoutingMessageBlock
    | InjectionMessageBlock
    | NoticeMessageBlock
    | ResourceMessageBlock
    | ContextReferenceMessageBlock,
    Field(discriminator="type"),
]


class MessageBlock(RootModel[MessageBlockValue]):
    """Closed discriminated union of the 17 GACT 0.3 message-block types."""
