"""Assemble and render the CLIO builtin A2UI catalog tree (``a2ui/catalogs/**``).

Two catalogs ship: ``clio-workspace`` (the 32 CLIO scientific-agent
components — 25 canonicalised by :mod:`clio_schemas.a2ui.catalog_render`, 7
hand-authored by :mod:`clio_schemas.a2ui.catalog_bounded`) and ``basic`` (the
vendored upstream catalog; only its CLIO sidecar/instructions are authored
here — the catalog file itself is vendored verbatim, untouched).
"""

from __future__ import annotations

import importlib.resources
import json
from pathlib import Path
from typing import Any

from clio_schemas.a2ui.catalog_bounded import hand_authored_components
from clio_schemas.a2ui.catalog_render import COMMON_TYPES_ID, render_factory_components
from clio_schemas.a2ui.instructions import BASIC_INSTRUCTIONS_MD, WORKSPACE_INSTRUCTIONS_MD
from clio_schemas.a2ui.sidecar import CatalogSidecar
from clio_schemas.a2ui.v0_9_1.catalog_file import CatalogFile
from clio_schemas.a2ui.v0_9_1.components import (
    MAX_SELECTION_VALUES,
    OPEN_VIEW_PATTERN,
    SELECTION_PATH_PATTERN,
)

WORKSPACE_CATALOG_ID = "https://iowarp.ai/a2ui/catalogs/clio-workspace/v1"

A2UI_CATALOGS_ROOT = "a2ui/catalogs"
WORKSPACE_RELDIR = f"{A2UI_CATALOGS_ROOT}/clio-workspace/v1"
BASIC_RELDIR = f"{A2UI_CATALOGS_ROOT}/basic"


def _render_workspace_functions() -> dict[str, Any]:
    """CLIO's catalog functions: four client actions and the ``includes`` check."""

    def call_schema(
        name: str, args_properties: dict[str, Any], required: list[str], description: str
    ) -> dict[str, Any]:
        return {
            "type": "object",
            "description": description,
            "properties": {
                "call": {"const": name},
                "args": {
                    "type": "object",
                    "properties": args_properties,
                    "required": required,
                    "unevaluatedProperties": False,
                },
                "returnType": {"const": "void"},
            },
            "required": ["call", "args"],
            "unevaluatedProperties": False,
        }

    return {
        "openArtifact": call_schema(
            "openArtifact",
            {
                "uri": {
                    "type": "string",
                    "description": "The artifact:// or resource:// URI to open.",
                }
            },
            ["uri"],
            "Opens a registered artifact in the workspace artifact viewer.",
        ),
        "selectData": call_schema(
            "selectData",
            {
                "surfaceId": {
                    "type": "string",
                    "description": (
                        "The surface the selection applies to; defaults to the current surface."
                    ),
                },
                "path": {
                    "type": "string",
                    "pattern": SELECTION_PATH_PATTERN,
                    "maxLength": 256,
                    "description": (
                        "The data-model path the selection is written to, /selection/<key>: "
                        "the same path the linked components bind their selection to."
                    ),
                },
                "field": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 128,
                    "description": "The data field the row identifiers are values of.",
                },
                "rowIds": {
                    "type": "array",
                    "maxItems": MAX_SELECTION_VALUES,
                    "items": {"type": "string"},
                    "description": "The selected row identifiers; written as the values.",
                },
            },
            ["path", "field", "rowIds"],
            (
                "Writes a selection to the data model: a SelectionState {field, values: "
                "rowIds, source: 'selectData'} at path. Every component whose selection "
                "is bound to that path follows it."
            ),
        ),
        "focusWorkflow": call_schema(
            "focusWorkflow",
            {"stepId": {"type": "string", "description": "The workflow node id to focus."}},
            ["stepId"],
            "Focuses one node of a clio.workflow.v1 component.",
        ),
        "openView": call_schema(
            "openView",
            {
                "view": {
                    "type": "string",
                    "pattern": OPEN_VIEW_PATTERN,
                    "description": (
                        "A study view's entry id (e_...) or a dashboard's artifact:// URI, "
                        "from any conversation of this workspace."
                    ),
                },
                "selection": {
                    "type": "object",
                    "properties": {
                        "key": {
                            "type": "string",
                            "pattern": "^[A-Za-z0-9_.-]{1,64}$",
                            "description": (
                                "The selection's key: it is written at /selection/<key> "
                                "(not a `path`, which A2UI reads as a data binding)."
                            ),
                        },
                        "field": {"type": "string", "minLength": 1, "maxLength": 128},
                        "values": {
                            "type": "array",
                            "maxItems": MAX_SELECTION_VALUES,
                            "items": {"type": "string"},
                        },
                    },
                    "required": ["key", "field", "values"],
                    "additionalProperties": False,
                    "description": "A selection to apply in the opened view, at /selection/<key>.",
                },
            },
            ["view"],
            "Opens a study view or a dashboard, optionally with a selection applied.",
        ),
        "includes": {
            "type": "object",
            "description": (
                "True when value equals item, or when value is a list that contains item: "
                "for example whether a choice is picked."
            ),
            "properties": {
                "call": {"const": "includes"},
                "args": {
                    "type": "object",
                    "properties": {
                        "value": {
                            "anyOf": [
                                {"$ref": f"{COMMON_TYPES_ID}#/$defs/DynamicString"},
                                {"$ref": f"{COMMON_TYPES_ID}#/$defs/DynamicStringList"},
                            ],
                            "description": "A string or a list of strings, usually bound.",
                        },
                        "item": {
                            "$ref": f"{COMMON_TYPES_ID}#/$defs/DynamicString",
                            "description": "The string to look for.",
                        },
                    },
                    "required": ["value", "item"],
                    "unevaluatedProperties": False,
                },
                "returnType": {"const": "boolean"},
            },
            "required": ["call", "args"],
            "unevaluatedProperties": False,
        },
    }


#: Basic functions this catalog leaves out. A surface is written by the model, and a
#: regular expression it chooses runs in the renderer when the component mounts: one
#: catastrophic pattern (``^(a+)+$``) blocks the page, and again on every replay.
#: ``required``, ``length``, ``numeric`` and ``email`` cover form checks without one.
OMITTED_BASIC_FUNCTIONS = frozenset({"regex"})


def _drop_model_regexes(components: dict[str, Any]) -> None:
    """Remove ``TextField.validationRegexp``, a model-chosen regex the renderer runs."""

    for part in components["TextField"]["allOf"]:
        part.get("properties", {}).pop("validationRegexp", None)


def render_workspace_catalog() -> dict[str, Any]:
    """Render the ``clio-workspace`` catalog file: all 32 CLIO components.

    ``$defs.theme`` and the 14 Basic ``functions`` (``required``, ``regex``,
    ``formatString``, ...) are copied VERBATIM from the vendored Basic
    catalog at render time, never hand-typed: ``server_to_client.json``'s
    ``createSurface.theme`` and ``common_types.json``'s ``FunctionCall``
    both ``$ref`` ``catalog.json#/$defs/theme`` /
    ``catalog.json#/$defs/anyFunction`` for WHICHEVER catalog is aliased —
    without these, a themed ``createSurface`` can't resolve ``$defs/theme``
    against this catalog, and every ``Checkable``/dynamic-value function call
    (``checks[].condition``, ``formatString`` inside a ``DynamicString``,
    ...) is unsatisfiable even though the pydantic generator still accepts
    it. The 4 CLIO functions (``openArtifact``/``selectData``/
    ``focusWorkflow``/``openView``) are added alongside them, in the same call-schema
    style.
    """

    components, defs = render_factory_components()
    hand_components, hand_defs = hand_authored_components()
    components.update(hand_components)
    defs.update(hand_defs)

    _drop_model_regexes(components)

    basic_catalog = _load_basic_catalog()
    # Closed, with only the color: a surface is written by the model, so a theme's
    # `agentDisplayName` would let it claim to come from someone else, and `iconUrl`
    # is a URL slot of any scheme.
    defs["theme"] = {
        **basic_catalog["$defs"]["theme"],
        "properties": {
            "primaryColor": basic_catalog["$defs"]["theme"]["properties"]["primaryColor"]
        },
        "additionalProperties": False,
    }

    defs["anyComponent"] = {
        "oneOf": [{"$ref": f"#/components/{name}"} for name in sorted(components)],
        "discriminator": {"propertyName": "component"},
    }
    functions = {
        **{k: v for k, v in basic_catalog["functions"].items() if k not in OMITTED_BASIC_FUNCTIONS},
        **_render_workspace_functions(),
    }
    defs["anyFunction"] = {"oneOf": [{"$ref": f"#/functions/{name}"} for name in sorted(functions)]}

    catalog: dict[str, Any] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": WORKSPACE_CATALOG_ID,
        "title": "CLIO Workspace Catalog",
        "description": (
            "CLIO scientific-agent A2UI components, including interactive data views and widgets."
        ),
        "catalogId": WORKSPACE_CATALOG_ID,
        "components": components,
        "functions": functions,
        "$defs": defs,
    }
    CatalogFile.model_validate(catalog)  # fail fast if the rendered shape drifts
    return catalog


def _load_basic_catalog() -> dict[str, Any]:
    path = Path(
        str(
            importlib.resources.files("clio_schemas")
            / "schemas"
            / "a2ui"
            / "v0_9_1"
            / "catalogs"
            / "basic"
            / "catalog.json"
        )
    )
    return json.loads(path.read_text(encoding="utf-8"))


def render_workspace_sidecar() -> dict[str, Any]:
    """Render ``clio-workspace``'s CLIO packaging sidecar."""

    catalog = render_workspace_catalog()
    sidecar: dict[str, Any] = {
        "catalogId": WORKSPACE_CATALOG_ID,
        "protocolVersion": "0.9.1",
        "trust": {"source": "builtin"},
        "implements": {name: {"kernel": name} for name in catalog["components"]},
        "events": {
            # A surface is written by the model, so its answers go to the agent. A
            # permission is answered on CLIO's own card, never through a surface.
            "approval.respond": {"destination": "agent"},
            "run.cancel": {"destination": "run", "operation": "cancel"},
            "run.retry": {"destination": "run", "operation": "retry"},
            **{
                f"data_source/login/{provider}": {
                    "destination": "client",
                    "narration": f"Open private {provider} sign-in on this CLIO.",
                    "context_schema": {
                        "type": "object",
                        "properties": {
                            "clio_id": {"type": "string", "minLength": 1},
                            "workspace_id": {"type": "string", "minLength": 1},
                        },
                        "required": ["clio_id", "workspace_id"],
                        "additionalProperties": False,
                    },
                }
                for provider in ("github", "google_drive", "globus", "ndp")
            },
        },
        "instructions": "instructions.md",
    }
    CatalogSidecar.model_validate(sidecar)
    return sidecar


def render_basic_sidecar() -> dict[str, Any]:
    """Render the vendored Basic catalog's CLIO packaging sidecar."""

    catalog = _load_basic_catalog()
    sidecar: dict[str, Any] = {
        "catalogId": catalog["catalogId"],
        "protocolVersion": "0.9.1",
        "trust": {"source": "builtin"},
        "implements": {name: {"kernel": name} for name in catalog["components"]},
        "events": {},
        "instructions": "instructions.md",
    }
    CatalogSidecar.model_validate(sidecar)
    return sidecar


def _dumps(payload: object) -> str:
    """Deterministic JSON serialisation matching ``export.py``'s ``_dumps``."""

    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def render_a2ui_catalog_bundle() -> dict[str, str]:
    """Render every ``a2ui/catalogs/**`` file this repo owns, keyed by relative path."""

    return {
        f"{WORKSPACE_RELDIR}/catalog.json": _dumps(render_workspace_catalog()),
        f"{WORKSPACE_RELDIR}/catalog.clio.json": _dumps(render_workspace_sidecar()),
        f"{WORKSPACE_RELDIR}/instructions.md": WORKSPACE_INSTRUCTIONS_MD,
        f"{BASIC_RELDIR}/catalog.clio.json": _dumps(render_basic_sidecar()),
        f"{BASIC_RELDIR}/instructions.md": BASIC_INSTRUCTIONS_MD,
    }
