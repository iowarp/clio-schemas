"""Catalog definitions for the step list, Markdown document, and fact groups.

Hand-authored JSON Schema mirroring ``StepListComponent``, ``MarkdownComponent``
and ``FactGroupsComponent`` (``a2ui/v0_9_1/content_components.py``): bounded
step/action/group/fact arrays and ``clio.markdown.v1``'s "exactly one of
inline ``markdown`` or ``dataUri``" cross-field rule. Kept out of
``catalog_bounded.py`` so that module does not grow.
"""

from __future__ import annotations

from typing import Any

from clio_schemas.a2ui.catalog_render import COMMON_TYPES_ID
from clio_schemas.a2ui.v0_9_1.components import ARTIFACT_URI_PATTERN
from clio_schemas.a2ui.v0_9_1.content_components import (
    FACT_SOURCE_TONES,
    MAX_FACT_GROUPS,
    MAX_FACTS_PER_GROUP,
    MAX_STEP_LIST_STEPS,
    MAX_STEP_PROMPT_ACTIONS,
    STEP_ITEM_STATES,
    STEP_LIST_STATUSES,
    STEP_PROMPT_ACTION_TONES,
)

_ACTION = {"$ref": f"{COMMON_TYPES_ID}#/$defs/Action"}
_DYNAMIC_STRING = {"$ref": f"{COMMON_TYPES_ID}#/$defs/DynamicString"}
_NAME = {"type": "string", "minLength": 1}
_TEXT = {"type": "string"}
_COMMON = [
    {"$ref": f"{COMMON_TYPES_ID}#/$defs/ComponentCommon"},
    {"$ref": "#/$defs/CatalogComponentCommon"},
]
_DATA_URI_DESCRIPTION = (
    "A workspace file path or artifact:// reference; CLIO registers a path as an "
    "artifact before validation. Its file content is the Markdown document."
)

_STEP_PROMPT_ACTION_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "label": _NAME,
        "action": _ACTION,
        "tone": {"type": "string", "enum": list(STEP_PROMPT_ACTION_TONES)},
        "icon": _TEXT,
        "external": {"type": "boolean"},
        "enabled": {"type": "boolean"},
    },
    "required": ["label", "action"],
    "additionalProperties": False,
}

_STEP_PROMPT_INPUT_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "value": _DYNAMIC_STRING,
        "placeholder": _TEXT,
        "obscured": {"type": "boolean"},
        "submitLabel": _NAME,
        "action": _ACTION,
        "enabled": {"type": "boolean"},
    },
    "required": ["action"],
    "additionalProperties": False,
}

_STEP_PROMPT_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": _NAME,
        "body": _TEXT,
        "verbatim": _TEXT,
        "input": {"$ref": "#/$defs/StepPromptInput"},
        "actions": {
            "type": "array",
            "maxItems": MAX_STEP_PROMPT_ACTIONS,
            "items": {"$ref": "#/$defs/StepPromptAction"},
        },
        "note": _TEXT,
    },
    "required": ["title"],
    "additionalProperties": False,
}

_STEP_LIST_ITEM_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": _NAME,
        "title": _NAME,
        "state": {"type": "string", "enum": list(STEP_ITEM_STATES)},
        "detail": _TEXT,
        "prompt": {"$ref": "#/$defs/StepPrompt"},
    },
    "required": ["id", "title", "state"],
    "additionalProperties": False,
}

_STEP_LIST_STOP_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "label": _NAME,
        "action": _ACTION,
        "enabled": {"type": "boolean"},
    },
    "required": ["action"],
    "additionalProperties": False,
}

_STEP_LIST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "description": (
        "Ordered numbered steps for a live check or connection run, with optional inline "
        "verification prompts and a header Stop control."
    ),
    "allOf": [
        *_COMMON,
        {
            "type": "object",
            "properties": {
                "component": {"const": "clio.step-list.v1"},
                "title": _DYNAMIC_STRING,
                "status": {"type": "string", "enum": list(STEP_LIST_STATUSES)},
                "stop": {"$ref": "#/$defs/StepListStop"},
                "numbered": {"type": "boolean"},
                "steps": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_STEP_LIST_STEPS,
                    "items": {"$ref": "#/$defs/StepListItem"},
                },
            },
            "required": ["component", "steps"],
        },
    ],
    "unevaluatedProperties": False,
}

_MARKDOWN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "description": "A read-only Markdown document, inline or from a referenced artifact.",
    "allOf": [
        *_COMMON,
        {
            "type": "object",
            "properties": {
                "component": {"const": "clio.markdown.v1"},
                "markdown": {
                    **_DYNAMIC_STRING,
                    "description": (
                        "Inline Markdown text; use dataUri instead for a referenced file."
                    ),
                },
                "dataUri": {
                    "type": "string",
                    "pattern": ARTIFACT_URI_PATTERN,
                    "not": {"pattern": r"\s"},
                    "description": _DATA_URI_DESCRIPTION,
                },
                "title": _NAME,
                "source": _TEXT,
                "meta": _TEXT,
                "empty": _TEXT,
            },
            "required": ["component"],
        },
        {
            "description": "Exactly one of markdown or dataUri is required.",
            "oneOf": [
                {"required": ["markdown"], "not": {"required": ["dataUri"]}},
                {"required": ["dataUri"], "not": {"required": ["markdown"]}},
            ],
        },
    ],
    "unevaluatedProperties": False,
}

_FACT_ITEM_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "label": _NAME,
        "technical": _TEXT,
        "value": {"type": ["string", "null"]},
        "unknown": {"type": "boolean"},
        "source": _TEXT,
        "sourceTone": {"type": "string", "enum": list(FACT_SOURCE_TONES)},
    },
    "required": ["label"],
    "additionalProperties": False,
}

_FACT_GROUP_DEF: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": _NAME,
        "title": _NAME,
        "technical": _TEXT,
        "facts": {
            "type": "array",
            "maxItems": MAX_FACTS_PER_GROUP,
            "items": {"$ref": "#/$defs/FactItem"},
        },
    },
    "required": ["title", "facts"],
    "additionalProperties": False,
}

_FACT_GROUPS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "description": (
        "Grouped plain-language facts with secondary technical terms, provenance badges, "
        "and explicit unmeasured gaps."
    ),
    "allOf": [
        *_COMMON,
        {
            "type": "object",
            "properties": {
                "component": {"const": "clio.fact-groups.v1"},
                "meta": _TEXT,
                "empty": _TEXT,
                "unknownLabel": _NAME,
                "groups": {
                    "type": "array",
                    "maxItems": MAX_FACT_GROUPS,
                    "items": {"$ref": "#/$defs/FactGroup"},
                },
            },
            "required": ["component", "groups"],
        },
    ],
    "unevaluatedProperties": False,
}


def content_components() -> tuple[dict[str, Any], dict[str, Any]]:
    """The step list, Markdown document, fact groups, and their local ``$defs``."""
    return (
        {
            "clio.step-list.v1": _STEP_LIST_SCHEMA,
            "clio.markdown.v1": _MARKDOWN_SCHEMA,
            "clio.fact-groups.v1": _FACT_GROUPS_SCHEMA,
        },
        {
            "StepPromptAction": _STEP_PROMPT_ACTION_DEF,
            "StepPromptInput": _STEP_PROMPT_INPUT_DEF,
            "StepPrompt": _STEP_PROMPT_DEF,
            "StepListItem": _STEP_LIST_ITEM_DEF,
            "StepListStop": _STEP_LIST_STOP_DEF,
            "FactItem": _FACT_ITEM_DEF,
            "FactGroup": _FACT_GROUP_DEF,
        },
    )
