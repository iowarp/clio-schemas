"""The 7 CLIO components with bounded lists or cross-field business rules.

``clio.map.v1``, ``clio.workflow.v1``, ``clio.data-table.v1``,
``clio.code.v1``, ``clio.mermaid.v1``, ``clio.diff.v1``, and
``clio.chart.v1`` are not built through ``_component_model`` (see
``components.py``) because every one of them needs an "exactly one of inline
values or ``dataUri``" cross-field rule (plus, for map/table/chart,
``Field(min_length=/max_length=)`` bounds and a shared ``dataQuery`` shape,
and for the chart, the Vega-Lite spec guard in
:mod:`clio_schemas.a2ui.chart_spec`). Their catalog-file renderings are
hand-authored to match, in ``clio_schemas.a2ui.catalog_bounded``.

Every data-carrying component in this module follows the same contract:
inline values (bounded by a ``max_length``) OR ``dataUri`` (a registered
artifact reference), never both, never neither. The three tabular ones
(map, table, chart) additionally accept ``dataQuery``, a server-side table
query (:class:`DataQuery`) that only applies alongside ``dataUri``.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    Field,
    JsonValue,
    StringConstraints,
    field_validator,
    model_validator,
)

from clio_schemas.a2ui.chart_spec import (
    MAX_INLINE_ROWS,
    SELECTION_PARAM_PATTERN,
    ChartSpecError,
    check_chart_spec,
    render_preset,
)
from clio_schemas.a2ui.v0_9_1.components import (
    ARTIFACT_URI_PATTERN,
    MAX_MAP_POINTS,
    MAX_WORKFLOW_EDGES,
    MAX_WORKFLOW_NODES,
    TABLE_DATA_URI_PATTERN,
    Action,
    ActionCardComponent,
    ApprovalComponent,
    ArtifactComponent,
    ButtonComponent,
    CalloutComponent,
    CarouselComponent,
    CheckBoxComponent,
    ChoicePickerComponent,
    ColumnComponent,
    CompareComponent,
    ConnectCardComponent,
    DateTimeInputComponent,
    DividerComponent,
    DynamicString,
    DynamicValue,
    FrameComponent,
    GridComponent,
    IconComponent,
    ImageComponent,
    ListComponent,
    McpAppComponent,
    MeshViewportComponent,
    MessageDraftComponent,
    MetricComponent,
    ModalComponent,
    NumberSliderComponent,
    ProgressComponent,
    RasterViewportComponent,
    RowComponent,
    SliderComponent,
    StatusComponent,
    StepsComponent,
    TabsComponent,
    TextComponent,
    TextFieldComponent,
    VideoComponent,
    WeatherComponent,
    _ClosedModel,
    _ComponentBase,
    _DataBinding,
    _DataTableColumn,
    _FunctionCall,
)


class MapPoint(_ClosedModel):
    """One bounded point in the interactive map component."""

    id: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    label: Annotated[str, StringConstraints(min_length=1, max_length=240)]
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    detail: str | None = Field(default=None, max_length=2_000)
    category: str | None = Field(default=None, max_length=120)
    value: float | None = Field(default=None, allow_inf_nan=False)


#: Bounds shared by every ``*Field``/``dataQuery`` column name across map,
#: table, and chart (mirrored by catalog_bounded.py).
MAX_FIELD_NAME_LENGTH = 128
MIN_CHART_HEIGHT = 80
MAX_CHART_HEIGHT = 2000
#: dataQuery bounds, copied from the table-query server's request model
#: (clio-agent ``gact/artifacts/table_query.py``). MAX_QUERY_LIMIT is a
#: generous schema-level safety ceiling on ``limit`` (a client cannot ask
#: for an unbounded response), not the server's actual per-response cap —
#: that is server-configured (``artifacts.table_query_max_rows``) and may be
#: lower.
MAX_QUERY_COLUMNS = 64
MAX_QUERY_FILTERS = 64
MAX_QUERY_IN_VALUES = 10_000
MAX_QUERY_METRICS = 64
MAX_QUERY_PER_ENTITY = 2_000
DEFAULT_QUERY_PER_ENTITY = 500
MAX_QUERY_LIMIT = 50_000

FieldName = Annotated[str, StringConstraints(min_length=1, max_length=MAX_FIELD_NAME_LENGTH)]

# --------------------------------------------------------------------------- #
# GeoJSON geometry cells (clio.chart.v1 inline rows, issue #1549 G4 — owner
# ruling: geoshape must actually draw over inline data). A chart row cell may
# be a scalar (ChartRowValue's original shape) OR one strictly-shaped GeoJSON
# Geometry object (RFC 7946 §3.1) — never a Feature/FeatureCollection, never a
# bare coordinate array. Mirrored in the JSON Schema as
# ``$defs/GeoJsonGeometry`` (clio_schemas.a2ui.catalog_bounded). Reading
# geometry from a ``.geojson`` artifact by dataUri is a later slice (#1549 G7);
# today this only covers inline ``data``.
# --------------------------------------------------------------------------- #

#: [longitude, latitude] or [longitude, latitude, elevation] (RFC 7946
#: §3.1.1) — shape only, no coordinate-range validation.
GeoJsonPosition = Annotated[list[float], Field(min_length=2, max_length=3)]
#: A closed linear ring (RFC 7946 §3.1.6): at least 4 positions, first == last
#: (not re-checked here — shape only, matching the JSON Schema mirror).
GeoJsonLinearRing = Annotated[list[GeoJsonPosition], Field(min_length=4)]


class GeoJsonPoint(_ClosedModel):
    """A GeoJSON ``Point`` geometry (RFC 7946 §3.1.2)."""

    type: Literal["Point"]
    coordinates: GeoJsonPosition


class GeoJsonMultiPoint(_ClosedModel):
    """A GeoJSON ``MultiPoint`` geometry (RFC 7946 §3.1.3)."""

    type: Literal["MultiPoint"]
    coordinates: list[GeoJsonPosition]


class GeoJsonLineString(_ClosedModel):
    """A GeoJSON ``LineString`` geometry (RFC 7946 §3.1.4): at least 2 positions."""

    type: Literal["LineString"]
    coordinates: Annotated[list[GeoJsonPosition], Field(min_length=2)]


class GeoJsonMultiLineString(_ClosedModel):
    """A GeoJSON ``MultiLineString`` geometry (RFC 7946 §3.1.5)."""

    type: Literal["MultiLineString"]
    coordinates: list[Annotated[list[GeoJsonPosition], Field(min_length=2)]]


class GeoJsonPolygon(_ClosedModel):
    """A GeoJSON ``Polygon`` geometry (RFC 7946 §3.1.6): one or more linear rings."""

    type: Literal["Polygon"]
    coordinates: list[GeoJsonLinearRing]


class GeoJsonMultiPolygon(_ClosedModel):
    """A GeoJSON ``MultiPolygon`` geometry (RFC 7946 §3.1.7)."""

    type: Literal["MultiPolygon"]
    coordinates: list[list[GeoJsonLinearRing]]


#: A GeoJSON Geometry other than a collection: what a ``GeometryCollection`` holds.
GeoJsonSimpleGeometry = Annotated[
    GeoJsonPoint
    | GeoJsonMultiPoint
    | GeoJsonLineString
    | GeoJsonMultiLineString
    | GeoJsonPolygon
    | GeoJsonMultiPolygon,
    Field(discriminator="type"),
]


class GeoJsonGeometryCollection(_ClosedModel):
    """A GeoJSON ``GeometryCollection`` (RFC 7946 §3.1.8), one level deep.

    RFC 7946 says to avoid nested collections; allowing them let a short cell nest
    deep enough to exhaust the validator's stack.
    """

    type: Literal["GeometryCollection"]
    geometries: list[GeoJsonSimpleGeometry]


#: Every GeoJSON Geometry type (RFC 7946 §3.1) a chart row cell may hold.
GeoJsonGeometry = Annotated[
    GeoJsonPoint
    | GeoJsonMultiPoint
    | GeoJsonLineString
    | GeoJsonMultiLineString
    | GeoJsonPolygon
    | GeoJsonMultiPolygon
    | GeoJsonGeometryCollection,
    Field(discriminator="type"),
]

ChartRowValue = str | int | float | bool | None | GeoJsonGeometry
ChartPreset = Literal["trajectories", "heatmap", "spectra", "boxplot", "scatter"]

#: The preset fill props, in the order render_preset receives them.
CHART_PRESET_FIELDS: tuple[str, ...] = (
    "xField",
    "yField",
    "entityField",
    "colorField",
    "facetField",
    "xType",
)


QueryFilterOp = Literal["eq", "in", "range", "isnull", "contains"]
QueryMetricFn = Literal["mean", "min", "max", "count", "sum", "median"]
DownsampleMode = Literal["none", "stride", "per_entity_lttb"]


def _is_query_scalar(value: object) -> bool:
    return isinstance(value, str | int | float | bool)


def _int_from_whole_number(value: object) -> object:
    """Coerce a whole-number ``float`` (e.g. ``5.0``) to ``int`` before strict validation.

    JSON Schema's ``"type": "integer"`` accepts any JSON number without a
    fractional part, so a producer that serializes an integer as ``5.0`` (a
    legitimate JSON number) passes catalog validation but was then rejected
    by this model's ``strict=True`` config, which does not coerce ``float``
    to ``int`` even losslessly. Used as a ``field_validator(mode="before")``
    on ``limit``/``maxPerEntity``/``offset`` so the two validators agree: a
    bare ``int`` passes through untouched, a fractional ``float`` (``5.5``)
    is left for strict ``int`` validation to reject, and any other type
    (``str``, ``bool``, ...) is also left alone so strict validation still
    rejects it exactly as before.
    """

    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


class QueryFilter(_ClosedModel):
    """One ``dataQuery.filter`` predicate; all predicates are AND-ed together.

    * ``eq``: ``value`` is a non-null scalar.
    * ``in``: ``value`` is a non-empty list of non-null scalars.
    * ``range``: ``value`` is ``[min, max]``, inclusive; either side may be null.
    * ``isnull``: ``value`` is omitted/``true`` (match nulls) or ``false``
      (match non-nulls).
    * ``contains``: ``value`` is a non-empty string; matches a case-insensitive
      substring of a string column (the table viewer's per-column text filter).
    """

    column: FieldName
    op: QueryFilterOp
    value: JsonValue = None

    @model_validator(mode="after")
    def _check_value(self) -> QueryFilter:
        value = self.value
        if isinstance(value, dict):
            if (
                set(value) != {"path"}
                or not isinstance(value["path"], str)
                or not value["path"].startswith("/")
            ):
                raise ValueError(
                    "filter binding requires an absolute {path: '/...'} data-model path"
                )
            return self
        if self.op == "eq":
            if not _is_query_scalar(value):
                raise ValueError("eq filter requires a non-null scalar value")
        elif self.op == "in":
            if not isinstance(value, list) or not 1 <= len(value) <= MAX_QUERY_IN_VALUES:
                raise ValueError(f"in filter requires a list of 1..{MAX_QUERY_IN_VALUES} values")
            if not all(_is_query_scalar(item) for item in value):
                raise ValueError("in filter values must be non-null scalars")
        elif self.op == "range":
            if not isinstance(value, list) or len(value) != 2:
                raise ValueError("range filter requires [min, max]")
            if not all(item is None or _is_query_scalar(item) for item in value):
                raise ValueError("range bounds must be scalars or null")
        elif self.op == "contains":
            if not isinstance(value, str) or not value:
                raise ValueError("contains filter requires a non-empty string value")
        elif value is not None and not isinstance(value, bool):
            raise ValueError("isnull filter value must be a boolean when given")
        return self


class QueryMetric(_ClosedModel):
    """One aggregate output column; the server names it ``{column}_{fn}``."""

    column: FieldName
    fn: QueryMetricFn


class QueryAggregate(_ClosedModel):
    """Group rows by ``groupBy`` (empty: one global group) and reduce with ``metrics``."""

    groupBy: list[FieldName] = Field(default_factory=list, max_length=MAX_QUERY_COLUMNS)
    metrics: list[QueryMetric] = Field(min_length=1, max_length=MAX_QUERY_METRICS)

    @model_validator(mode="after")
    def _check_names(self) -> QueryAggregate:
        if len(set(self.groupBy)) != len(self.groupBy):
            raise ValueError("groupBy columns must be distinct")
        names = [f"{metric.column}_{metric.fn}" for metric in self.metrics]
        if len(set(names)) != len(names):
            raise ValueError("aggregate metrics must be distinct")
        clash = sorted(set(names) & set(self.groupBy))
        if clash:
            raise ValueError(f"metric output names collide with groupBy columns: {clash}")
        return self


class QuerySort(_ClosedModel):
    """One ``dataQuery.sort`` key; earlier entries in the list sort first."""

    column: FieldName
    desc: bool = False


class QueryDownsample(_ClosedModel):
    """How the server thins the filtered/aggregated rows before ``limit`` applies.

    ``none`` keeps every row; ``stride`` keeps evenly spaced rows (per
    ``entityColumn`` up to ``maxPerEntity`` when set, else overall up to
    ``limit``); ``per_entity_lttb`` runs Largest-Triangle-Three-Buckets on
    ``(x, y)`` per entity and needs both ``x`` and ``y``.
    """

    mode: DownsampleMode = "none"
    entityColumn: FieldName | None = None
    x: FieldName | None = None
    y: FieldName | None = None
    maxPerEntity: int = Field(default=DEFAULT_QUERY_PER_ENTITY, ge=1, le=MAX_QUERY_PER_ENTITY)

    @field_validator("maxPerEntity", mode="before")
    @classmethod
    def _coerce_max_per_entity(cls, value: object) -> object:
        return _int_from_whole_number(value)

    @model_validator(mode="after")
    def _check_mode(self) -> QueryDownsample:
        if self.mode == "per_entity_lttb" and (self.x is None or self.y is None):
            raise ValueError("per_entity_lttb requires both x and y")
        return self


class DataQuery(_ClosedModel):
    """A server-side table query applied to ``dataUri`` before rows reach the component.

    The request body of ``POST /v1/artifacts/{id}/table-query`` (clio-agent
    ``TableQueryRequest``) minus ``format``, which the renderer always sends
    as ``json``. ``columns`` may be omitted to request every column of
    ``dataUri`` — except alongside ``aggregate``, where ``columns`` is
    required: an aggregate's output columns (e.g. ``price_mean``) don't
    exist in the source and so cannot be inferred. The server runs filter,
    then aggregate, then downsample, then sort, then offset/limit. Shared
    verbatim by ``clio.chart.v1``, ``clio.map.v1``, and
    ``clio.data-table.v1`` — the only three tabular components; never
    duplicated per component.

    ``limit`` bounds the rows in ONE response (a transfer size), not the
    underlying data: ``offset`` pages through a larger result across several
    requests. When a chart or map query would otherwise exceed ``limit``
    without an explicit ``downsample``, the server instead samples evenly
    across the full range and reports that it did, rather than silently
    truncating to the first rows. The schema's own maximum on ``limit`` is a
    generous safety ceiling, not the deployment's real per-response cap,
    which is server-configured. A viewer (e.g. an interactive data-table)
    may layer its own user-driven paging/filtering/sorting on top of this
    ``dataQuery`` without replacing it — the agent's own filter/aggregate/
    downsample intent still applies underneath.
    """

    columns: list[FieldName] | None = Field(
        default=None, min_length=1, max_length=MAX_QUERY_COLUMNS
    )
    filter: list[QueryFilter] | None = Field(default=None, max_length=MAX_QUERY_FILTERS)
    aggregate: QueryAggregate | None = None
    downsample: QueryDownsample | None = None
    sort: list[QuerySort] | None = Field(default=None, max_length=MAX_QUERY_COLUMNS)
    offset: int | None = Field(default=None, ge=0)
    limit: int | None = Field(default=None, ge=1, le=MAX_QUERY_LIMIT)

    @field_validator("offset", "limit", mode="before")
    @classmethod
    def _coerce_offset_and_limit(cls, value: object) -> object:
        return _int_from_whole_number(value)

    @model_validator(mode="after")
    def _check_columns(self) -> DataQuery:
        if self.columns is not None and len(set(self.columns)) != len(self.columns):
            raise ValueError("columns must be distinct")
        if self.aggregate is not None and self.columns is None:
            raise ValueError("columns is required when aggregate is set")
        return self


class MapCamera(_ClosedModel):
    """Declared geospatial camera; a bound value uses this same literal shape."""

    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    latitude: float = Field(ge=-85, le=85, allow_inf_nan=False)
    zoom: float = Field(ge=1, le=16, allow_inf_nan=False)
    bearing: float = Field(default=0, ge=-180, le=180, allow_inf_nan=False)
    pitch: float = Field(default=0, ge=0, le=60, allow_inf_nan=False)


class MapComponent(_ComponentBase):
    """Interactive geospatial component on a flat (2D) map: inline points, tabular rows,
    or GeoJSON. Interactive 3D globes come from a plugin (such as Geo), not this component.
    """

    component: Literal["clio.map.v1"] = "clio.map.v1"
    title: DynamicString | None = None
    camera: MapCamera | _DataBinding | None = None
    points: list[MapPoint] | None = Field(default=None, min_length=1, max_length=MAX_MAP_POINTS)
    dataUri: str | None = Field(default=None, pattern=TABLE_DATA_URI_PATTERN)
    geojsonUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    dataQuery: DataQuery | None = None
    latitudeField: FieldName | None = None
    longitudeField: FieldName | None = None
    labelField: FieldName | None = None
    idField: FieldName | None = None
    trackField: FieldName | None = None
    orderField: FieldName | None = None
    filterFields: list[FieldName] | None = Field(default=None, min_length=1, max_length=12)
    detailField: FieldName | None = None
    categoryField: FieldName | None = None
    valueField: FieldName | None = None
    valueLabel: str | None = Field(default=None, max_length=80)
    valueUnit: str | None = Field(default=None, max_length=40)
    selected: str | None = Field(default=None, max_length=128)
    selection: DynamicValue | None = None
    selectionField: FieldName | None = None
    action: Action | None = None
    actionLabel: DynamicString | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> MapComponent:
        if sum(source is not None for source in (self.points, self.dataUri, self.geojsonUri)) != 1:
            raise ValueError("exactly one of points, dataUri, or geojsonUri is required")
        if self.dataUri is not None:
            missing = [
                name
                for name in ("latitudeField", "longitudeField", "labelField")
                if getattr(self, name) is None
            ]
            if missing:
                raise ValueError(f"dataUri requires field(s) {missing}")
        elif self.dataQuery is not None:
            raise ValueError("dataQuery applies only to dataUri")
        if self.trackField is not None and self.dataUri is None:
            raise ValueError("trackField requires dataUri")
        if self.trackField is not None and self.orderField is None:
            raise ValueError("trackField requires orderField")
        if self.orderField is not None and self.trackField is None:
            raise ValueError("orderField requires trackField")
        if self.filterFields is not None:
            if self.dataUri is None:
                raise ValueError("filterFields requires dataUri")
            if len(set(self.filterFields)) != len(self.filterFields):
                raise ValueError("filterFields must be distinct")
        if self.categoryField is not None and self.valueField is not None:
            raise ValueError("categoryField and valueField cannot be combined")
        if isinstance(self.selection, _DataBinding | _FunctionCall) and self.selectionField is None:
            raise ValueError("selectionField is required when selection is bound")
        return self


class WorkflowNode(_ClosedModel):
    """One node in a bounded workflow graph."""

    id: str
    label: str
    state: str | None = None
    detail: str | None = None
    #: What clicking the node does, such as opening the view of the branch it stands for.
    action: Action | None = None


class WorkflowEdge(_ClosedModel):
    """One directed relationship in a workflow graph."""

    source: str
    target: str
    label: str | None = None


class WorkflowComponent(_ComponentBase):
    """Bounded interactive workflow topology: inline nodes/edges or a referenced file."""

    component: Literal["clio.workflow.v1"] = "clio.workflow.v1"
    nodes: list[WorkflowNode] | None = Field(
        default=None, min_length=1, max_length=MAX_WORKFLOW_NODES
    )
    edges: list[WorkflowEdge] | None = Field(default=None, max_length=MAX_WORKFLOW_EDGES)
    dataUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    selected: DynamicString | None = None
    action: Action | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> WorkflowComponent:
        inline = self.nodes is not None or self.edges is not None
        if inline == (self.dataUri is not None):
            raise ValueError("exactly one of nodes+edges or dataUri is required")
        if inline and (self.nodes is None or self.edges is None):
            raise ValueError("nodes and edges are both required when given inline")
        return self


class DataTableComponent(_ComponentBase):
    """Tabular rows, inline or by dataUri; use the same dataUri as linked charts and maps."""

    component: Literal["clio.data-table.v1"] = "clio.data-table.v1"
    columns: list[str | _DataTableColumn] | None = None
    rows: list[dict[str, JsonValue]] | None = None
    dataUri: str | None = Field(default=None, pattern=TABLE_DATA_URI_PATTERN)
    dataQuery: DataQuery | None = None
    # DynamicValue (not a static string): bind it to /selection/<key>, whose
    # value is a SelectionState. A plain string stays valid (backward compatible).
    selection: DynamicValue | None = None
    selectionField: FieldName | None = None
    action: Action | None = None
    pageSize: Literal[10, 25, 50, 100, 500] | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> DataTableComponent:
        if (self.rows is None) == (self.dataUri is None):
            raise ValueError("exactly one of rows or dataUri is required")
        if self.rows is not None and self.columns is None:
            raise ValueError("columns is required with inline rows")
        if self.dataQuery is not None and self.dataUri is None:
            raise ValueError("dataQuery applies only to dataUri")
        if isinstance(self.selection, _DataBinding | _FunctionCall) and self.selectionField is None:
            raise ValueError("selectionField is required when selection is bound")
        return self


class CodeComponent(_ComponentBase):
    """Syntax-highlighted source, inline or from a referenced file."""

    component: Literal["clio.code.v1"] = "clio.code.v1"
    code: DynamicString | None = None
    dataUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    language: str
    title: DynamicString | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> CodeComponent:
        if (self.code is None) == (self.dataUri is None):
            raise ValueError("exactly one of code or dataUri is required")
        return self


class MermaidComponent(_ComponentBase):
    """A declarative diagram, inline source or from a referenced file."""

    component: Literal["clio.mermaid.v1"] = "clio.mermaid.v1"
    source: DynamicString | None = None
    dataUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    title: DynamicString | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> MermaidComponent:
        if (self.source is None) == (self.dataUri is None):
            raise ValueError("exactly one of source or dataUri is required")
        return self


class DiffComponent(_ComponentBase):
    """A unified diff for one path, inline or from a referenced file."""

    component: Literal["clio.diff.v1"] = "clio.diff.v1"
    path: str
    diff: DynamicString | None = None
    dataUri: str | None = Field(default=None, pattern=ARTIFACT_URI_PATTERN)
    status: DynamicString | None = None
    action: Action | None = None

    @model_validator(mode="after")
    def _validate_data_source(self) -> DiffComponent:
        if (self.diff is None) == (self.dataUri is None):
            raise ValueError("exactly one of diff or dataUri is required")
        return self


class ChartComponent(_ComponentBase):
    """A Vega-Lite chart over inline rows or an artifact, with a bindable selection.

    An inline row cell (``data[].*``) is a scalar OR a strictly-shaped GeoJSON
    Geometry object (:data:`GeoJsonGeometry`) — enough for a ``geoshape`` mark
    to draw real shapes from inline rows (issue #1549 G4). A point map instead
    uses ``projection`` with longitude/latitude encodings over plain scalar
    rows; neither needs a geometry cell.
    """

    component: Literal["clio.chart.v1"] = "clio.chart.v1"
    spec: dict[str, JsonValue] | None = None
    preset: ChartPreset | None = None
    xField: FieldName | None = None
    yField: FieldName | None = None
    entityField: FieldName | None = None
    colorField: FieldName | None = None
    facetField: FieldName | None = None
    xType: Literal["temporal", "quantitative", "ordinal"] | None = None
    data: list[dict[str, ChartRowValue]] | None = Field(default=None, max_length=MAX_INLINE_ROWS)
    dataUri: str | None = Field(default=None, pattern=TABLE_DATA_URI_PATTERN)
    dataQuery: DataQuery | None = None
    selection: DynamicValue | None = None
    selectionParam: str | None = Field(default=None, pattern=SELECTION_PARAM_PATTERN)
    selectionField: FieldName | None = None
    title: DynamicString | None = None
    height: float | None = Field(
        default=None, ge=MIN_CHART_HEIGHT, le=MAX_CHART_HEIGHT, allow_inf_nan=False
    )

    @model_validator(mode="after")
    def _validate_chart(self) -> ChartComponent:
        if (self.spec is None) == (self.preset is None):
            raise ValueError("exactly one of spec or preset is required")
        if (self.data is None) == (self.dataUri is None):
            raise ValueError("exactly one of data or dataUri is required")
        if self.dataQuery is not None and self.dataUri is None:
            raise ValueError("dataQuery applies only to dataUri")
        fields: dict[str, Any] = {name: getattr(self, name) for name in CHART_PRESET_FIELDS}
        if self.spec is not None:
            given = sorted(name for name, value in fields.items() if value is not None)
            if given:
                raise ValueError(f"{given} fill a preset and are not allowed with spec")
            violations = check_chart_spec(self.spec)
            if violations:
                raise ChartSpecError(violations)
        else:
            assert self.preset is not None
            render_preset(self.preset, {**fields, "selectionParam": self.selectionParam})
        return self


# All 32 CLIO catalog components (33 minus the removed clio.time-series.v1,
# replaced by clio.chart.v1 — owner ruling, issue #1533), in the same relative
# order as the original hand-maintained union (a2ui_v091.py, pre-slice) so
# consumers see minimal churn.
from clio_schemas.a2ui.v0_9_1.choice_components import (  # noqa: E402
    CHOICE_COMPONENT_MODELS as _CHOICE_MODELS,
)
from clio_schemas.a2ui.v0_9_1.content_components import (  # noqa: E402
    CONTENT_COMPONENT_MODELS as _CONTENT_MODELS,
)
from clio_schemas.a2ui.v0_9_1.dialog_components import (  # noqa: E402
    DIALOG_COMPONENT_MODELS as _DIALOG_MODELS,
)
from clio_schemas.a2ui.v0_9_1.field_components import (  # noqa: E402 - needs the models above
    FIELD_COMPONENT_MODELS as _FIELD_MODELS,
)

COMPONENT_MODELS: tuple[type[BaseModel], ...] = (
    TextComponent,
    IconComponent,
    ImageComponent,
    VideoComponent,
    CarouselComponent,
    RowComponent,
    ColumnComponent,
    GridComponent,
    ListComponent,
    FrameComponent,
    TabsComponent,
    ModalComponent,
    DividerComponent,
    ButtonComponent,
    CheckBoxComponent,
    TextFieldComponent,
    ChoicePickerComponent,
    SliderComponent,
    DateTimeInputComponent,
    StatusComponent,
    MetricComponent,
    ProgressComponent,
    CalloutComponent,
    DataTableComponent,
    MermaidComponent,
    MapComponent,
    WorkflowComponent,
    ArtifactComponent,
    CodeComponent,
    DiffComponent,
    ActionCardComponent,
    ApprovalComponent,
    MeshViewportComponent,
    RasterViewportComponent,
    McpAppComponent,
    NumberSliderComponent,
    ChartComponent,
    MessageDraftComponent,
    WeatherComponent,
    StepsComponent,
    CompareComponent,
    ConnectCardComponent,
    *_FIELD_MODELS,
    *_CHOICE_MODELS,
    *_DIALOG_MODELS,
    *_CONTENT_MODELS,
)
