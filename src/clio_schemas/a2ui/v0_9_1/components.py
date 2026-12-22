"""CLIO's 32 trusted A2UI 0.9.1 catalog components — the pydantic generator.

These models are the *source of truth* for the ``clio-workspace`` catalog file
rendered by :mod:`clio_schemas.a2ui.catalog_export` (``catalog.json``, in the
official A2UI style — see ``catalogs/basic/catalog.json`` in the vendored
tree). ``COMPONENT_SPECS`` records, for every component built through
:func:`_component_model`, the exact ``required``/``optional`` field-type
declaration used to build both the pydantic model *and* the catalog's JSON
Schema component definition — one declaration, two renderings, so they can
never drift from each other.

Field types that must resolve to an official ``common_types.json`` shape
(dynamic bindings, component-id references, child lists, actions) are
declared with the small marker types below (:data:`ComponentId`,
:data:`DynamicString`, ...) so the canonicaliser in ``catalog_export.py`` can
recognise them by identity/equality rather than by pattern-matching rendered
JSON Schema.
"""

from __future__ import annotations

import functools
import importlib.resources
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, cast, get_args, get_origin

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    create_model,
    field_validator,
    model_serializer,
    model_validator,
)

# Bounds shared with bounded_components.py's clio.map.v1 / clio.workflow.v1
# (and their catalog-render mirrors in catalog_bounded.py). Each bounds an
# INLINE array only — these components' inline properties ride the surface's
# own wire message, so a resource-protecting cap belongs there; a larger
# dataset/graph goes through dataUri instead, unbounded by these constants
# and paged/downsampled by the viewer.
MAX_MAP_POINTS = 500
MAX_WORKFLOW_NODES = 128
MAX_WORKFLOW_EDGES = 256
MAX_SELECTION_VALUES = 10_000
#: Where a selection lives in a surface's data model: ``/selection/<key>``.
SELECTION_PATH_PATTERN = r"^/selection/[^/]+$"

#: A registered-artifact reference (the only form bulk data may take on the wire).
ARTIFACT_URI_PATTERN = r"^artifact://artifact_[A-Za-z0-9_-]+$"
#: A named artifact at its latest version (``artifact://<workspace>/<name>@latest``): a
#: live source a view follows as new versions are recorded.
LATEST_ARTIFACT_URI_PATTERN = r"artifact://[A-Za-z0-9_-]+/[^@\s?#]+@latest"
#: A table's data source: a registered artifact (one fixed version), a named artifact at
#: its latest version, or a live study source a view reads
#: (``study://<study>/measurements|entries|checks|records/<view>``).
TABLE_DATA_URI_PATTERN = (
    r"^(artifact://artifact_[A-Za-z0-9_-]+"
    rf"|{LATEST_ARTIFACT_URI_PATTERN}"
    r"|study://[A-Za-z0-9_-]+/(measurements|entries|checks|records/[A-Za-z0-9_.-]+))$"
)
#: Name shared by components that coordinate client-side (camera, color range).
SYNC_GROUP_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"

#: The 3 CLIO-authored functions (see ``catalog_export.py::_render_workspace_functions``).
#: Kept here, not just there, so the pydantic ``call`` validator below and the
#: rendered catalog's function names can never drift apart.
#: ``openView``'s target: a study view's entry id or a dashboard's artifact URI.
OPEN_VIEW_PATTERN = r"^(e_[0-9a-f]{12}|artifact://artifact_[A-Za-z0-9_-]+)$"
CLIO_FUNCTION_NAMES: frozenset[str] = frozenset(
    {"openArtifact", "selectData", "focusWorkflow", "openView", "includes"}
)


@functools.lru_cache(maxsize=1)
def _known_function_names() -> frozenset[str]:
    """Every function name a ``FunctionCall.call`` may reference.

    The vendored Basic catalog's 14 functions (``required``, ``regex``,
    ``formatString``, ...), read verbatim at call time — never hand-typed, so
    it can't drift from ``catalog_export.py``'s copy of the same file — plus
    :data:`CLIO_FUNCTION_NAMES`.
    """

    basic_path = Path(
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
    basic = json.loads(basic_path.read_text(encoding="utf-8"))
    return frozenset(basic["functions"]) | CLIO_FUNCTION_NAMES


def _is_identity(annotation: Any) -> bool:
    """A single-value ``Literal``: a discriminator, not a default."""

    return get_origin(annotation) is Literal and len(get_args(annotation)) == 1


class _ClosedModel(BaseModel):
    """Strict immutable model used at the trusted catalog boundary."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, populate_by_name=True)

    @model_serializer(mode="wrap")
    def _omit_unset(self, handler: SerializerFunctionWrapHandler, info: SerializationInfo) -> Any:
        """Write only the properties that were set, plus the shape's identity.

        A default is the reader's to apply. Writing it can break the catalog
        the component was read against: a default ``None`` where the catalog
        types the property non-null, or ``_FunctionCall``'s ``returnType:
        "boolean"`` inside an action, where the catalog requires ``"void"``.
        A single-value ``Literal`` (``component``, a typed call's
        ``returnType``) names the shape, so it is always written.
        """

        data = handler(self)
        if not isinstance(data, dict):
            return data
        for name, field in type(self).model_fields.items():
            if name in self.model_fields_set or _is_identity(field.annotation):
                continue
            key = (field.serialization_alias or field.alias or name) if info.by_alias else name
            data.pop(key, None)
        return data


class _DataBinding(_ClosedModel):
    """A JSON Pointer into the A2UI surface data model."""

    path: str


class _FunctionCallBase(_ClosedModel):
    """Shared identity check for every FunctionCall shape: ``call`` must be known.

    Mirrors what the catalog enforces via ``common_types.json``'s
    ``FunctionCall.oneOf: [{"$ref": "catalog.json#/$defs/anyFunction"}]`` — an
    unregistered function name is invalid on the wire, not just structurally
    malformed, so the pydantic side must reject it too.
    """

    call: str

    @field_validator("call")
    @classmethod
    def _call_is_known(cls, value: str) -> str:
        if value not in _known_function_names():
            raise ValueError(
                f"unknown function call {value!r}: not declared by any builtin catalog"
            )
        return value


class _FunctionCall(_FunctionCallBase):
    """A typed client-side function invocation."""

    args: dict[str, JsonValue] = Field(default_factory=dict)
    returnType: Literal["string", "number", "boolean", "array", "object", "any", "void"] = "boolean"


class _StringFunctionCall(_FunctionCallBase):
    args: dict[str, JsonValue] = Field(default_factory=dict)
    returnType: Literal["string"] = "string"


class _NumberFunctionCall(_FunctionCallBase):
    args: dict[str, JsonValue] = Field(default_factory=dict)
    returnType: Literal["number"] = "number"


class _BooleanFunctionCall(_FunctionCallBase):
    args: dict[str, JsonValue] = Field(default_factory=dict)
    returnType: Literal["boolean"] = "boolean"


class _ArrayFunctionCall(_FunctionCallBase):
    args: dict[str, JsonValue] = Field(default_factory=dict)
    returnType: Literal["array"] = "array"


# Component-id reference marker: a plain string on the wire, but a field
# declared with this type is a *reference to another component's id*, which
# the catalog canonicaliser renders as ``common_types.json#/$defs/ComponentId``
# instead of a bare ``{"type": "string"}``. Plain ``str`` stays plain (e.g. a
# severity string or a URI) — only fields declared with this marker get the
# ComponentId treatment.
ComponentId = Annotated[str, "a2ui:ComponentId"]

DynamicString = str | _DataBinding | _StringFunctionCall
DynamicNumber = float | _DataBinding | _NumberFunctionCall
DynamicBoolean = bool | _DataBinding | _BooleanFunctionCall
DynamicStringList = list[str] | _DataBinding | _ArrayFunctionCall
DynamicValue = str | float | bool | list[JsonValue] | _DataBinding | _FunctionCall


class _Accessibility(_ClosedModel):
    """Supplemental accessible name and description for one component."""

    label: DynamicString | None = None
    description: DynamicString | None = None


class _ChildTemplate(_ClosedModel):
    """Template for generating repeated child components from bound data."""

    componentId: ComponentId
    path: str


ChildList = list[str] | _ChildTemplate

# Pattern-constrained string markers: plain strings on the wire, rendered by
# the catalog canonicaliser as ``{"type": "string", "pattern": ...}``.
ArtifactUri = Annotated[str, Field(pattern=ARTIFACT_URI_PATTERN)]
#: An artifact a viewer shows, given literally or bound to the data model (for
#: example the selected row's file), so one viewer can follow a selection.
DynamicArtifactUri = ArtifactUri | _DataBinding | _StringFunctionCall
SyncGroup = Annotated[str, Field(pattern=SYNC_GROUP_PATTERN)]


class SelectionState(_ClosedModel):
    """The value a bound ``selection`` path holds: ``/selection/<key>``.

    ``selection`` props (``clio.chart.v1``, ``clio.data-table.v1``,
    ``clio.map.v1``) are declared as :data:`DynamicValue` so they can be a
    ``{"path": ...}`` binding; the value *at* that path follows this shape.
    Every component bound to the same path reads and writes it, so a click
    in one (a chart line, a table row, a map point) highlights the same
    entities in the others without an agent turn. ``source`` is the id of
    the component that made the selection, so it can skip its own echo.
    Rendered into the workspace catalog as ``$defs/SelectionState``.
    """

    field: Annotated[str, Field(min_length=1, max_length=128)]
    values: Annotated[list[str | float], Field(max_length=MAX_SELECTION_VALUES)]
    source: Annotated[str, Field(min_length=1, max_length=128)] | None = None


class _IconSvgPath(_ClosedModel):
    svgPath: str


IconValue = str | _IconSvgPath | _DataBinding


class _ServerEvent(_ClosedModel):
    """Official server-side A2UI event action."""

    name: str
    context: dict[str, DynamicValue] | None = None


class _EventAction(_ClosedModel):
    event: _ServerEvent


class _FunctionAction(_ClosedModel):
    functionCall: _FunctionCall


Action = _EventAction | _FunctionAction


class _CheckRule(_ClosedModel):
    """One official client-side component validation rule."""

    condition: DynamicBoolean
    message: str


Checks = list[_CheckRule]


class _TabDefinition(_ClosedModel):
    id: Annotated[str, Field(min_length=1)] | None = None
    title: DynamicString
    icon: str | None = None
    tooltip: str | None = None
    child: ComponentId


class _ChoiceOption(_ClosedModel):
    label: DynamicString
    value: str


class _DataTableColumn(_ClosedModel):
    key: str
    label: str


class _CardAction(_ClosedModel):
    label: str
    action: Action
    tone: Literal["default", "destructive"] | None = None


class _MessageDraftVersion(_ClosedModel):
    """One labelled alternative in a message draft."""

    label: Annotated[str, Field(min_length=1)]
    body: str
    subject: str | None = None
    to: list[str] | None = None
    cc: list[str] | None = None


_WEATHER_TIMESTAMP_PATTERN = (
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$"
)
WeatherTimestamp = Annotated[
    str,
    Field(
        pattern=_WEATHER_TIMESTAMP_PATTERN,
        description="ISO 8601 local date-time with an explicit UTC offset or Z.",
    ),
]


class _WeatherHour(_ClosedModel):
    """An hourly forecast at a local ISO-8601 time."""

    time: WeatherTimestamp
    condition: str
    temperature: float
    precipitationChance: float | None = Field(default=None, ge=0, le=100)


class _WeatherDay(_ClosedModel):
    """A daily forecast at a local ISO date."""

    date: str
    condition: str
    high: float
    low: float
    precipitationChance: float | None = Field(default=None, ge=0, le=100)


class _ConnectCardItem(_ClosedModel):
    """One storage source, model provider or remote MCP connector row in a Connect card."""

    id: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                'Storage provider ID (e.g. "google_drive", "github"), model provider ID '
                '(e.g. "copilot"), or remote MCP connector ID.'
            ),
        ),
    ]
    kind: Literal["source", "mcp", "provider"] | None = Field(
        default=None,
        description=(
            "Whether this item is a storage source, a model provider, or a remote MCP server."
        ),
    )
    name: str | None = Field(
        default=None,
        min_length=1,
        description="Human-readable app or connector name.",
    )
    description: str | None = Field(
        default=None,
        description="Short one-line description shown when not yet connected.",
    )
    connected: bool | None = Field(
        default=None,
        description="Fallback connected state when live status is unavailable.",
    )


class _ComponentBase(_ClosedModel):
    """Fields shared by every trusted catalog component."""

    id: str
    accessibility: _Accessibility | None = None
    weight: float | None = None


# component_name -> (required, optional) field-type declarations, populated
# as a side effect of every :func:`_component_model` call. This is the single
# declaration the catalog canonicaliser (``catalog_export.py``) renders from —
# the same data that builds the pydantic model below it.
COMPONENT_SPECS: dict[str, tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
#: component_name -> one-sentence catalog description, populated alongside
#: COMPONENT_SPECS. Rendered onto the component's schema by
#: ``catalog_render.py`` so every catalog component (factory-built or
#: hand-authored in ``catalog_bounded.py``) carries a short ``description`` —
#: what the generated one-line catalog index is built from (issue #1533).
COMPONENT_DESCRIPTIONS: dict[str, str] = {}


def _component_model(
    class_name: str,
    component_name: str,
    description: str,
    *,
    required: Mapping[str, Any] | None = None,
    optional: Mapping[str, Any] | None = None,
) -> type[BaseModel]:
    """Create one closed component model from the canonical property declaration."""

    COMPONENT_SPECS[component_name] = (dict(required or {}), dict(optional or {}))
    COMPONENT_DESCRIPTIONS[component_name] = description
    fields: dict[str, tuple[Any, Any]] = {
        "component": (Literal[component_name], component_name),
    }
    fields.update({name: (field_type, ...) for name, field_type in (required or {}).items()})
    fields.update(
        {name: (field_type | None, None) for name, field_type in (optional or {}).items()}
    )
    model_factory = cast(Any, create_model)
    return cast(type[BaseModel], model_factory(class_name, __base__=_ComponentBase, **fields))


TextComponent = _component_model(
    "TextComponent",
    "Text",
    "A run of text, plain or headed (h1-h5, caption, body).",
    required={"text": DynamicString},
    optional={"variant": Literal["h1", "h2", "h3", "h4", "h5", "caption", "body"]},
)
IconComponent = _component_model(
    "IconComponent",
    "Icon",
    "A named or SVG icon glyph.",
    required={"name": IconValue},
)
ImageComponent = _component_model(
    "ImageComponent",
    "Image",
    "A raster or vector image by URL, sized to a preset variant.",
    required={"url": DynamicString},
    optional={
        "description": DynamicString,
        "fit": Literal["contain", "cover", "fill", "none", "scaleDown"],
        "variant": Literal[
            "icon", "avatar", "smallFeature", "mediumFeature", "largeFeature", "header"
        ],
    },
)
VideoComponent = _component_model(
    "VideoComponent",
    "Video",
    "A video from a registered file, with playback and full-screen controls.",
    required={"url": DynamicString},
)
CarouselComponent = _component_model(
    "CarouselComponent",
    "Carousel",
    "Browse child views one at a time, such as images, captioned instructions, or video.",
    required={"children": Annotated[list[ComponentId], Field(min_length=1)]},
    optional={
        "activeChild": Annotated[
            DynamicString,
            Field(
                description=(
                    "Child id of the displayed slide; bind it to retain or coordinate navigation."
                )
            ),
        ]
    },
)
RowComponent = _component_model(
    "RowComponent",
    "Row",
    "A horizontal layout container for child components.",
    required={"children": ChildList},
    optional={
        "justify": Literal[
            "start", "center", "end", "spaceBetween", "spaceAround", "spaceEvenly", "stretch"
        ],
        "align": Literal["start", "center", "end", "stretch"],
    },
)
ColumnComponent = _component_model(
    "ColumnComponent",
    "Column",
    "A vertical layout container for child components.",
    required={"children": ChildList},
    optional={
        "justify": Literal[
            "start", "center", "end", "spaceBetween", "spaceAround", "spaceEvenly", "stretch"
        ],
        "align": Literal["start", "center", "end", "stretch"],
    },
)
GridComponent = _component_model(
    "GridComponent",
    "Grid",
    "A fixed-column grid layout container for child components.",
    required={"children": list[ComponentId]},
    # Bounds matched to gact-tui's kernel catalog (`kernel-catalog.tsx`'s
    # `columns: z.number().int().min(1).max(12)` / `gap: z.number().min(0)
    # .max(12)`) -- G2 (#23): this validation previously accepted any
    # `gap`/`columns`, so a Grid the client's own catalog would reject still
    # landed on the wire as `rendered: true`.
    optional={
        "columns": Annotated[int, Field(ge=1, le=12)],
        "gap": Annotated[float, Field(ge=0, le=12)],
    },
)
ListComponent = _component_model(
    "ListComponent",
    "List",
    "A vertical or horizontal list of child components, optionally templated from bound data.",
    required={"children": ChildList},
    optional={
        "direction": Literal["vertical", "horizontal"],
        "align": Literal["start", "center", "end", "stretch"],
    },
)
FrameComponent = _component_model(
    "FrameComponent",
    "Frame",
    "A titled container around one child component.",
    required={"child": ComponentId},
    optional={"title": DynamicString, "description": DynamicString},
)
TabsComponent = _component_model(
    "TabsComponent",
    "Tabs",
    "A tabbed switcher between named child components.",
    required={"tabs": Annotated[list[_TabDefinition], Field(min_length=1)]},
    optional={
        "activeTab": Annotated[
            DynamicString,
            Field(
                description=(
                    "A tabs[].id or tabs[].child id, optionally bound to a data-model path. "
                    "For tabs=[{title:'Lifecycle',child:'lifecycleFrame'}], use "
                    "'lifecycleFrame' (or its id), not a nested diagram id or the title. "
                    "Bind it for agent-driven tab review and shared dashboard navigation."
                )
            ),
        ],
        "onTabChange": Annotated[
            Action,
            Field(
                description=(
                    "Fired when the person switches tabs, with {tab, value} merged into context."
                )
            ),
        ],
    },
)
ModalComponent = _component_model(
    "ModalComponent",
    "Modal",
    "A dialog opened by a trigger component, showing one content component.",
    required={"trigger": ComponentId, "content": ComponentId},
)
DividerComponent = _component_model(
    "DividerComponent",
    "Divider",
    "A horizontal or vertical rule separating layout regions.",
    optional={"axis": Literal["horizontal", "vertical"]},
)
ButtonComponent = _component_model(
    "ButtonComponent",
    "Button",
    "A clickable control wrapping one child (use Icon with accessibility.label or tooltip for an "
    "icon-only square button), firing an action.",
    required={"child": ComponentId, "action": Action},
    optional={
        "variant": Literal["default", "primary", "borderless"],
        "tone": Literal["default", "destructive"],
        "tooltip": DynamicString,
        "checks": Checks,
    },
)
CheckBoxComponent = _component_model(
    "CheckBoxComponent",
    "CheckBox",
    "A single labeled boolean toggle.",
    required={"label": DynamicString, "value": DynamicBoolean},
    optional={"checks": Checks},
)
TextFieldComponent = _component_model(
    "TextFieldComponent",
    "TextField",
    "A single- or multi-line text input.",
    required={"label": DynamicString},
    optional={
        "help": Annotated[
            DynamicString,
            Field(description="One line of explanation under the label."),
        ],
        "placeholder": DynamicString,
        "value": DynamicString,
        "variant": Literal["longText", "number", "shortText", "obscured"],
        "validationRegexp": str,
        "checks": Checks,
        "enabled": Annotated[
            DynamicBoolean,
            Field(
                description=(
                    "Whether the field can be edited; shaded when false. Bind it, or "
                    "compute it, to switch a field on with another choice."
                )
            ),
        ],
    },
)
ChoicePickerComponent = _component_model(
    "ChoicePickerComponent",
    "ChoicePicker",
    "A single- or multiple-selection picker; bind value to the path an action reads.",
    required={"options": list[_ChoiceOption], "value": DynamicStringList},
    optional={
        "label": DynamicString,
        "help": Annotated[
            DynamicString,
            Field(description="One line of explanation under the label."),
        ],
        "variant": Literal["multipleSelection", "mutuallyExclusive"],
        "displayStyle": Literal["checkbox", "chips"],
        "filterable": bool,
        "checks": Checks,
    },
)
SliderComponent = _component_model(
    "SliderComponent",
    "Slider",
    "A whole-number range control (see clio.slider.v1 for fractional steps).",
    required={"max": float, "value": DynamicNumber},
    optional={"label": DynamicString, "min": float, "checks": Checks},
)
DateTimeInputComponent = _component_model(
    "DateTimeInputComponent",
    "DateTimeInput",
    "A date, time, or date-time input with an ISO 8601 value; enable the needed parts.",
    required={"value": DynamicString},
    optional={
        "label": DynamicString,
        "enableDate": bool,
        "enableTime": bool,
        "min": DynamicString,
        "max": DynamicString,
        "checks": Checks,
    },
)
StatusComponent = _component_model(
    "StatusComponent",
    "clio.status.v1",
    "A single labeled state, e.g. a running step.",
    required={"label": DynamicString, "state": DynamicString},
    optional={"detail": DynamicString, "elapsedMs": DynamicNumber},
)
MetricComponent = _component_model(
    "MetricComponent",
    "clio.metric.v1",
    "One labeled number, optionally with a unit and trend.",
    required={"label": DynamicString, "value": DynamicValue},
    optional={"unit": DynamicString, "trend": DynamicString, "detail": DynamicString},
)
ProgressComponent = _component_model(
    "ProgressComponent",
    "clio.progress.v1",
    "A bounded or indeterminate operation's progress.",
    required={"label": DynamicString},
    optional={
        "value": DynamicNumber,
        "max": DynamicNumber,
        "state": DynamicString,
        "detail": DynamicString,
    },
)
CalloutComponent = _component_model(
    "CalloutComponent",
    "clio.callout.v1",
    "A short flagged note distinct from plain text (info/warning/error severity).",
    required={"title": DynamicString, "body": DynamicString, "severity": str},
    optional={"action": Action},
)
ArtifactComponent = _component_model(
    "ArtifactComponent",
    "clio.artifact.v1",
    "A reference card for one registered artifact.",
    required={"name": DynamicString, "uri": str, "mediaType": str},
    optional={"size": DynamicNumber, "action": Action},
)
ActionCardComponent = _component_model(
    "ActionCardComponent",
    "clio.action-card.v1",
    "A short pitch with up to six labeled actions.",
    required={
        "title": DynamicString,
        "body": DynamicString,
        "severity": str,
        "actions": Annotated[list[_CardAction], Field(max_length=6)],
    },
)
ApprovalComponent = _component_model(
    "ApprovalComponent",
    "clio.approval.v1",
    "A gated decision with one to four actions.",
    required={
        "title": DynamicString,
        "reason": DynamicString,
        "risk": DynamicString,
        "actions": Annotated[list[_CardAction], Field(min_length=1, max_length=4)],
    },
)
NumberSliderComponent = _component_model(
    "NumberSliderComponent",
    "clio.slider.v1",
    "A fractional-step numeric control, or a two-value range, with typed value boxes.",
    required={
        "label": DynamicString,
        "value": DynamicNumber | Annotated[list[float], Field(min_length=2, max_length=2)],
        "min": float,
        "max": float,
    },
    optional={"step": float, "unit": str, "range": bool},
)
#: Bounds of a viewer's height. Unit: CSS pixels.
MIN_VIEWPORT_HEIGHT = 160
MAX_VIEWPORT_HEIGHT = 2000
ViewportHeight = Annotated[int, Field(ge=MIN_VIEWPORT_HEIGHT, le=MAX_VIEWPORT_HEIGHT)]

#: Opacity per named node of a mesh (0 transparent, 1 opaque), e.g. a see-through case.
NodeOpacity = Annotated[
    dict[Annotated[str, Field(min_length=1, max_length=128)], Annotated[float, Field(ge=0, le=1)]],
    Field(max_length=256),
]

Vector3 = Annotated[list[float], Field(min_length=3, max_length=3)]


class MeshCamera(_ClosedModel):
    """Where a 3D view looks from: the eye, the point it looks at, and its lens."""

    position: Vector3 = Field(description="The eye, in the model's units and axes.")
    target: Vector3 = Field(description="The point the view looks at and orbits around.")
    up: Vector3 | None = Field(default=None, description="Which way is up; default +Y.")
    fov: Annotated[float, Field(gt=1, lt=179)] | None = Field(
        default=None, description="Vertical field of view in degrees."
    )
    zoom: Annotated[float, Field(gt=0)] | None = None


#: A mesh view's camera: a literal, or a data-model binding a later update or the person's
#: orbiting moves (and ``capture_a2ui_surface`` then shows what it sees).
MeshCameraValue = MeshCamera | _DataBinding


MeshFormat = Literal["glb", "gltf", "obj", "stl", "ply", "fbx", "3mf", "vtk", "vtp", "drc"]

MeshViewportComponent = _component_model(
    "MeshViewportComponent",
    "clio.mesh-viewport.v1",
    (
        "An orbitable 3D view of a registered standard mesh or a CLIO FEA mesh "
        "with optional result fields."
    ),
    required={"meshUri": DynamicArtifactUri},
    optional={
        "format": MeshFormat,
        "materialUri": DynamicArtifactUri,
        "title": DynamicString,
        "field": DynamicString,
        "showField": DynamicBoolean,
        "frame": DynamicNumber,
        "thresholdField": str,
        "thresholdMin": DynamicNumber,
        "thresholdMax": DynamicNumber,
        "camera": MeshCameraValue,
        "syncGroup": SyncGroup,
        "upAxis": Literal["x", "y", "z"],
        "nodeOpacity": NodeOpacity,
        "height": ViewportHeight,
    },
)


class RasterOverlay(_ClosedModel):
    """A second, integer variable of the same store drawn over the grid by category."""

    variable: str = Field(
        min_length=1,
        max_length=256,
        description=(
            "An integer variable of the same NetCDF or zipped Zarr store, on the same grid; "
            "0 and missing cells stay clear, each other value gets a category colour."
        ),
    )
    opacity: float | None = Field(
        default=None, ge=0, le=1, description="Overlay opacity from 0 to 1; default 0.5."
    )


RasterViewportComponent = _component_model(
    "RasterViewportComponent",
    "clio.raster-viewport.v1",
    (
        "An interactive viewport for a registered grid (one 2-D field, or one frame of "
        "a time series), with sampled values, colour scale, and region reference."
    ),
    required={"rasterUri": DynamicArtifactUri},
    optional={
        "title": DynamicString,
        "variable": str,
        "band": Annotated[int, Field(ge=1)],
        "overlay": RasterOverlay,
        "selection": DynamicValue,
        "selectionField": str,
        "colormap": Literal["viridis", "magma", "plasma", "cividis", "turbo", "grayscale"],
        "unit": str,
        "height": ViewportHeight,
    },
)

#: An MCP server's name as CLIO namespaces its tools, or one of that server's tools.
MCP_APP_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"
#: The key a view reports a state channel under in ``ui/update-model-context``.
MCP_APP_CHANNEL_KEY_PATTERN = r"^[A-Za-z_][A-Za-z0-9_.-]{0,63}$"
#: An absolute data-model path (a JSON Pointer) a channel binds to.
MCP_APP_CHANNEL_PATH_PATTERN = r"^(/[^/\s]+)+$"
#: At most this many state channels on one app.
MAX_MCP_APP_CHANNELS = 16


class _McpAppChannel(_ClosedModel):
    """One state channel between an MCP App's view and the surface's data model."""

    key: Annotated[
        str,
        Field(
            pattern=MCP_APP_CHANNEL_KEY_PATTERN,
            description="The key the view reports this state under in its model context.",
        ),
    ]
    path: Annotated[
        str,
        Field(
            max_length=256,
            pattern=MCP_APP_CHANNEL_PATH_PATTERN,
            description=(
                "The data-model path the state is written to; components bound to it follow it."
            ),
        ),
    ]
    tool: (
        Annotated[
            str,
            Field(
                pattern=MCP_APP_NAME_PATTERN,
                description=(
                    "A tool of the server or of the view that sets this state from {key: value} "
                    "when the path changes elsewhere; omit for report-only state."
                ),
            ),
        ]
        | None
    ) = None


_McpAppComponentBase = _component_model(
    "McpAppComponentBase",
    "clio.mcp-app.v1",
    "An MCP App view opened by a tool call, with its state linked to the surface's data model.",
    required={
        "server": Annotated[
            str,
            Field(
                pattern=MCP_APP_NAME_PATTERN,
                description="The MCP server whose tool opens the view, as CLIO names it.",
            ),
        ],
        "tool": Annotated[
            str,
            Field(
                pattern=MCP_APP_NAME_PATTERN,
                description="The server's tool that opens the view (it declares a ui:// resource).",
            ),
        ],
    },
    optional={
        "arguments": Annotated[
            dict[str, JsonValue],
            Field(description="The arguments the opening tool is called with."),
        ],
        "state": Annotated[
            list[_McpAppChannel],
            Field(
                max_length=MAX_MCP_APP_CHANNELS,
                description="State channels linking the view to data-model paths.",
            ),
        ],
        "recordingUri": Annotated[
            str,
            Field(
                pattern=ARTIFACT_URI_PATTERN,
                description=(
                    "A video of the view (a workspace path or artifact:// reference), "
                    "played when the live view cannot run."
                ),
            ),
        ],
        "height": ViewportHeight,
    },
)


class McpAppComponent(_McpAppComponentBase):  # type: ignore[misc, valid-type]
    """``clio.mcp-app.v1``: each channel key and each channel path appears once."""

    @model_validator(mode="after")
    def _channels_are_distinct(self) -> McpAppComponent:
        channels = cast(list[_McpAppChannel], getattr(self, "state", None) or [])
        for attribute in ("key", "path"):
            values = [getattr(channel, attribute) for channel in channels]
            duplicates = sorted({value for value in values if values.count(value) > 1})
            if duplicates:
                raise ValueError(f"state channel {attribute}s must be distinct: {duplicates}")
        return self


MessageDraftComponent = _component_model(
    "MessageDraftComponent",
    "clio.message-draft.v1",
    "Editable alternatives for an email, chat message, or text, with copy and open actions.",
    required={
        "kind": Literal["email", "slack", "text"],
        "versions": Annotated[list[_MessageDraftVersion], Field(min_length=1, max_length=8)],
    },
    optional={"title": str},
)

WeatherComponent = _component_model(
    "WeatherComponent",
    "clio.weather.v1",
    "Current weather and hourly or daily forecasts for a field site or location.",
    required={
        "location": Annotated[str, Field(min_length=1)],
        "timeZone": Annotated[str, Field(min_length=1)],
        "observedAt": WeatherTimestamp,
        "condition": str,
        "temperature": float,
        "temperatureUnit": Literal["C", "F"],
        "source": Annotated[str, Field(min_length=1)],
    },
    optional={
        "windSpeed": float,
        "windUnit": str,
        "hourly": Annotated[list[_WeatherHour], Field(max_length=240)],
        "daily": Annotated[list[_WeatherDay], Field(max_length=45)],
    },
)


class _GuideStepModelVisual(_ClosedModel):
    """A 3D model of the thing being made as it stands after one step."""

    kind: Literal["model"]
    meshUri: DynamicArtifactUri = Field(
        description=(
            "Registered mesh artifact URI for the thing as it stands after this step. "
            "You can write it yourself: a plain-text OBJ with an `o <name>` line per "
            "piece or feature needs no library."
        )
    )
    format: MeshFormat | None = Field(
        default=None,
        description="Mesh format when not recognized from the file bytes.",
    )
    highlight: list[Annotated[str, Field(min_length=1, max_length=128)]] | None = Field(
        default=None,
        max_length=128,
        description=(
            "Mesh object names this step adds or changes: a piece that joins, or a "
            "feature such as a pad, hole or wire made on what is already there."
        ),
    )
    camera: MeshCamera | None = Field(
        default=None,
        description="Camera viewpoint ({position, target, up?, fov?, zoom?}) for this step.",
    )
    assemble: bool | None = Field(
        default=None,
        description=(
            "When true, highlighted parts slide into place from an exploded offset; "
            "for pieces that join, not for a feature made on one body."
        ),
    )


class _GuideStepImageMark(_ClosedModel):
    """One callout mark over a step image, in 0..1 image-fraction coordinates."""

    shape: Literal["point", "box", "arrow"] = Field(
        description="Mark shape: 'point' to click, 'box' to highlight a region, 'arrow' to drag."
    )
    x: float = Field(ge=0, le=1, description="Horizontal position as a 0..1 fraction of width.")
    y: float = Field(ge=0, le=1, description="Vertical position as a 0..1 fraction of height.")
    w: float | None = Field(
        default=None, ge=0, le=1, description="Box width as a 0..1 fraction of image width."
    )
    h: float | None = Field(
        default=None, ge=0, le=1, description="Box height as a 0..1 fraction of image height."
    )
    toX: float | None = Field(
        default=None, ge=0, le=1, description="Arrow end horizontal position (0..1 fraction)."
    )
    toY: float | None = Field(
        default=None, ge=0, le=1, description="Arrow end vertical position (0..1 fraction)."
    )
    label: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Optional short callout label for the mark.",
    )


class _GuideStepImageVisual(_ClosedModel):
    """A screenshot or image showing what to see or interact with in one step."""

    kind: Literal["image"]
    uri: Annotated[
        str,
        Field(
            min_length=1,
            description="Artifact or workspace file URI for the step image.",
        ),
    ]
    marks: list[_GuideStepImageMark] | None = Field(
        default=None,
        max_length=32,
        description=(
            "0..1 fractional marks on where to click, look, or drag. Without one the "
            "person searches the whole screen for the control the step names."
        ),
    )


class _GuideStep(_ClosedModel):
    """A step in a visual step-by-step guide or rescalable procedure."""

    id: Annotated[str, Field(min_length=1)]
    title: Annotated[str, Field(min_length=1)]
    detail: str | None = Field(
        default=None,
        description=(
            "Instruction that stays true at any scale. State fixed per-unit amounts here "
            "when needed; do not repeat the starting total or count."
        ),
    )
    visual: _GuideStepModelVisual | _GuideStepImageVisual | None = Field(
        default=None,
        description=(
            "What the person sees for this step: the thing being made as it stands "
            "after the step, with what the step adds highlighted (kind='model'), or "
            "the screen marked where to act (kind='image'). Without one the step reads "
            "as plain prose."
        ),
    )
    actor: Literal["person", "agent"] | None = Field(
        default=None,
        description=(
            "Who performs this step: 'agent' for steps CLIO does and marks done, "
            "'person' for steps the person performs and confirms."
        ),
    )
    durationSeconds: int | None = Field(default=None, ge=1)
    quantity: float | None = Field(
        default=None,
        ge=0,
        description="Amount for the guide's baseAmount; the viewer rescales it with the control.",
    )
    quantityUnit: str | None = Field(
        default=None,
        description="Unit beside the scaled amount at quantity 1; use a singular countable label.",
    )
    quantityUnitPlural: str | None = Field(
        default=None,
        description=(
            "Optional label at other quantities, such as eggs or tubes; omit for invariant units."
        ),
    )
    warning: str | None = None


class _GuideIngredient(_ClosedModel):
    """A scalable recipe ingredient, separate from completed actions."""

    name: Annotated[str, Field(min_length=1)]
    quantity: float = Field(ge=0, description="Amount for baseAmount servings.")
    unit: str | None = None
    unitPlural: str | None = None
    note: str | None = None


StepsComponent = _component_model(
    "StepsComponent",
    "clio.steps.v1",
    "An interactive visual step-by-step guide (a 3D model of what is being made, or "
    "marked screenshots) "
    "with checkable steps, person/agent ownership, timers, and optional scaled ingredients.",
    required={
        "title": Annotated[str, Field(min_length=1)],
        "steps": Annotated[list[_GuideStep], Field(min_length=1, max_length=100)],
    },
    optional={
        "ingredients": Annotated[list[_GuideIngredient], Field(max_length=100)],
        "scaleLabel": str,
        "baseAmount": Annotated[float, Field(gt=0)],
        "progress": DynamicValue,
    },
)

CompareComponent = _component_model(
    "CompareComponent",
    "clio.compare.v1",
    "Interactive before/after image comparison with a draggable split divider and keyboard slider.",
    required={
        "before": Annotated[
            DynamicString,
            Field(description="Artifact or workspace file URI for the before image."),
        ],
        "after": Annotated[
            DynamicString,
            Field(description="Artifact or workspace file URI for the after image."),
        ],
    },
    optional={
        "beforeLabel": Annotated[
            DynamicString,
            Field(description='Short label for the before image (defaults to "Before").'),
        ],
        "afterLabel": Annotated[
            DynamicString,
            Field(description='Short label for the after image (defaults to "After").'),
        ],
        "title": Annotated[
            DynamicString,
            Field(description="Optional heading describing what changed between the two images."),
        ],
        "caption": Annotated[
            DynamicString,
            Field(description="Optional note shown below the comparison."),
        ],
        "initialPosition": Annotated[
            float,
            Field(
                ge=0,
                le=100,
                description="Starting divider position as a percentage from 0 to 100 (default 50).",
            ),
        ],
        "orientation": Annotated[
            Literal["horizontal", "vertical"],
            Field(
                description=(
                    'Split direction: "horizontal" (left/right, default) or '
                    '"vertical" (top/bottom).'
                )
            ),
        ],
    },
)

ConnectCardComponent = _component_model(
    "ConnectCardComponent",
    "clio.connect-card.v1",
    "Card listing remote MCP servers, storage sources or model providers with app icons, "
    "Connected status, and Connect or Use buttons.",
    required={
        "items": Annotated[
            list[_ConnectCardItem],
            Field(
                min_length=1,
                max_length=20,
                description="Connectors or storage sources to offer with Connect / Use actions.",
            ),
        ],
    },
    optional={
        "title": Annotated[
            DynamicString,
            Field(
                description=(
                    "Optional heading above the connector rows "
                    '(defaults to "Connectors that could help").'
                )
            ),
        ],
    },
)

# The 7 bounded/cross-field-validated components (clio.map.v1,
# clio.data-table.v1, clio.code.v1, clio.mermaid.v1, clio.diff.v1,
# clio.workflow.v1, clio.chart.v1) are not built through `_component_model`
# — see bounded_components.py — but COMPONENT_MODELS there is the single
# list consumers should import.
