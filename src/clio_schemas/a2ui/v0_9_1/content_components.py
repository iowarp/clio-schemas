"""Content components: live step list, Markdown document, and grouped facts.

``clio.step-list.v1`` renders an ordered list of live check/connection steps
with an optional Stop control and inline prompts (verbatim output, input, and
actions). ``clio.markdown.v1`` renders a read-only Markdown document from
either inline ``markdown`` or a referenced ``dataUri`` (never both, never
neither). ``clio.fact-groups.v1`` renders grouped plain-language facts with
optional secondary technical labels and provenance badges.
"""

from __future__ import annotations

from typing import Annotated, Literal, get_args

from pydantic import Field, StringConstraints, model_validator

from clio_schemas.a2ui.v0_9_1.components import (
    ARTIFACT_URI_PATTERN,
    Action,
    DynamicString,
    _ClosedModel,
    _ComponentBase,
)

MAX_STEP_LIST_STEPS = 32
MAX_STEP_PROMPT_ACTIONS = 6
MAX_FACT_GROUPS = 24
MAX_FACTS_PER_GROUP = 64

StepListStatus = Literal["running", "waiting", "done", "error", "stopped"]
StepItemState = Literal["pending", "running", "waiting", "done", "error", "skipped"]
StepPromptActionTone = Literal["primary", "default", "destructive"]
FactSourceTone = Literal["neutral", "positive", "warning", "muted"]

STEP_LIST_STATUSES: tuple[str, ...] = get_args(StepListStatus)
STEP_ITEM_STATES: tuple[str, ...] = get_args(StepItemState)
STEP_PROMPT_ACTION_TONES: tuple[str, ...] = get_args(StepPromptActionTone)
FACT_SOURCE_TONES: tuple[str, ...] = get_args(FactSourceTone)

_Name = Annotated[str, StringConstraints(min_length=1)]


class StepPromptAction(_ClosedModel):
    """One action button inside a step's inline prompt."""

    label: _Name
    action: Action
    tone: StepPromptActionTone | None = None
    icon: str | None = None
    external: bool | None = None
    enabled: bool | None = None


class StepPromptInput(_ClosedModel):
    """An inline answer box inside a step's prompt (e.g. OTP or passphrase)."""

    value: DynamicString | None = None
    placeholder: str | None = None
    obscured: bool | None = None
    submitLabel: _Name | None = None
    action: Action
    enabled: bool | None = None


class StepPrompt(_ClosedModel):
    """An inline sign-in or verification prompt nested under a step."""

    title: _Name
    body: str | None = None
    verbatim: str | None = None
    input: StepPromptInput | None = None
    actions: list[StepPromptAction] | None = Field(default=None, max_length=MAX_STEP_PROMPT_ACTIONS)
    note: str | None = None


class StepListItem(_ClosedModel):
    """One step in a live step list."""

    id: _Name
    title: _Name
    state: StepItemState
    detail: str | None = None
    prompt: StepPrompt | None = None


class StepListStop(_ClosedModel):
    """The Stop control in a step list header."""

    label: _Name | None = None
    action: Action
    enabled: bool | None = None


class StepListComponent(_ComponentBase):
    """Ordered live check/connection steps with an optional Stop control and inline prompts."""

    component: Literal["clio.step-list.v1"] = "clio.step-list.v1"
    title: DynamicString | None = None
    status: StepListStatus | None = None
    stop: StepListStop | None = None
    numbered: bool | None = None
    steps: list[StepListItem] = Field(min_length=1, max_length=MAX_STEP_LIST_STEPS)


class MarkdownComponent(_ComponentBase):
    """A read-only Markdown document, inline or from a referenced artifact."""

    component: Literal["clio.markdown.v1"] = "clio.markdown.v1"
    markdown: DynamicString | None = None
    dataUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    title: _Name | None = None
    source: str | None = None
    meta: str | None = None
    empty: str | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> MarkdownComponent:
        if (self.markdown is None) == (self.dataUri is None):
            raise ValueError("exactly one of markdown or dataUri is required")
        return self


class FactItem(_ClosedModel):
    """One plain-language fact with optional technical term, value, and provenance."""

    label: _Name
    technical: str | None = None
    value: str | None = None
    unknown: bool | None = None
    source: str | None = None
    sourceTone: FactSourceTone | None = None


class FactGroup(_ClosedModel):
    """One titled group of related facts."""

    id: _Name | None = None
    title: _Name
    technical: str | None = None
    facts: list[FactItem] = Field(max_length=MAX_FACTS_PER_GROUP)


class FactGroupsComponent(_ComponentBase):
    """Grouped plain-language facts with secondary technical terms and provenance."""

    component: Literal["clio.fact-groups.v1"] = "clio.fact-groups.v1"
    meta: str | None = None
    empty: str | None = None
    unknownLabel: _Name | None = None
    groups: list[FactGroup] = Field(max_length=MAX_FACT_GROUPS)


CONTENT_COMPONENT_MODELS = (StepListComponent, MarkdownComponent, FactGroupsComponent)
