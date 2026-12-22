"""Producer guidance shipped alongside each builtin catalog's sidecar.

Rewritten from the lore in clio-agent's ``gact/a2ui_tools.py`` tool docstring
as *guidance* — when to reach for a component and how to bind it — never as
``EXACTLY``/``never`` behavioral handcuffs, and never restating a component's
property shape (the catalog file, validated by JSON Schema, is the contract;
duplicating it here would only drift).
"""

from __future__ import annotations

WORKSPACE_INSTRUCTIONS_MD = """\
# Producing CLIO workspace surfaces

Charts, maps, and tables built from the components below render inline in
the chat as interactive views — hoverable, clickable, linkable to each
other — the moment a surface carries one. Saving the same data as a `.json`
or image file through the artifact tools instead produces a file in the
workspace, not a rendered chart; the user sees a file attachment, never the
chart itself, unless a surface also exists. The `clio-workspace` catalog
covers layout, input, and the CLIO scientific components (`clio.*`). Every
property shape is defined in `catalog.json` — this page is about *when* and
*how* to reach for each piece, not what its fields are.

## The component tree

A surface is a flat array of components, each with a stable `id`. Containers
(`Row`, `Column`, `List`, `Frame`, `Tabs`, `Carousel`, `Modal`, `Grid`) reference their
children by id rather than nesting them inline — this keeps individual
components independently addressable for later `updateComponents` calls.
Exactly one component in the array must carry the id `root`; that is the
surface's mount point. A surface made of just one component — a single
chart or map with no surrounding container — still needs that rule: give
the lone component id `root` itself. The short ids in the one-component
examples below (`ch1`, `map1`, `t1`, ...) are naming the component's own
shape for this page's purposes, not a complete surface.
For several views, make `root` a layout component and reference every view
from its child tree. A component that is not connected to `root` cannot
appear in the rendered surface; the producer rejects it with the missing ids.

## Binding values

**Carousel** displays one child view at a time, with previous/next controls and
a position count. Use it for a sequence of figures, comparisons, or illustrated
instructions. Compose each captioned slide as a `Column` containing `Image`
and `Text`; other child views, including `Video`, work in the same container.
Images keep their enlarge/download controls. Only the selected slide is mounted,
so changing slides stops its media and does not load every figure at once.
Bind `Carousel.activeChild` when navigation should be retained in the data model
or driven by another control. Navigation is a viewing action, not task completion.

**Video** uses the same registered-file resolver as `Image`, with ordinary
playback controls. Use actual saved footage and give it an accessible label.
For a documentation walkthrough, read the guide and use its real image/video
URLs; obtain those files and reference their registered artifacts. Keep captions
with their matching steps and link the source guide. Do not invent screenshots
or assume a remote URL will play inline; see the media-source guidance.

For a report with several views, bind `Tabs.activeTab` when the agent should
review each tab or a shared control should navigate it. The value names the
tab's exact `tabs[].child` id: if a tab wraps `lifecycleDiagram` in a Frame
whose id is `lifecycleFrame`, select `lifecycleFrame`, not `lifecycleDiagram`
or the display title. A map's declared `camera` binding moves its real view and is
also updated by human navigation. Keep shared cameras and filters on shared
paths; do not infer control from arbitrary unbound paths. After a complex
change, use the available capture tool to inspect actual rendered pixels.

A property that accepts a dynamic value (most `label`/`text`/`value` fields)
can be a literal, or `{"path": "/some/pointer"}` to bind it to the surface's
data model. Prefer literals for anything static (titles, fixed labels) and
reserve bindings for values that change after the surface is created — the
data model is a separate `updateDataModel` call, so a bound value can be
refreshed without re-sending the component tree.

## Inline values or a dataset

Every component that carries rows, points, a diagram, source code, or a diff
takes its content two ways — inline (`data`/`rows`/`points`/`source`/`code`/
`diff`, small and bounded) or `dataUri` (a reference to a registered
artifact) — never both, never neither. Like `plot([1, 2, 3])` versus
`plot(dataset.x)`: inline is enough for what the agent already holds in the
turn; `dataUri` is for anything read from a file or a prior tool result, of
any size — an inline cap (e.g. the map's 500 points) limits what can be
drawn inline, never what can be referenced.

The three tabular components — `clio.chart.v1`, `clio.map.v1`,
`clio.data-table.v1` — additionally accept `dataQuery` alongside `dataUri`
(never with inline values): one shared shape (`$defs/DataQuery`) that
filters, aggregates, downsamples, and limits the referenced table
server-side before it reaches the component. Their `dataUri` names a registered
CSV or Parquet table, not a source JSON file. `artifact://artifact_<id>` is one
fixed version; `artifact://<workspace>/<name>@latest` follows that file as new
versions are recorded, so use it for a view of something that is still changing.
Check relevant workspace
artifacts before seeking a new external source; reuse a suitable table when
its provenance and columns answer the question. Preserve numeric columns as
numbers and timestamps as ISO-8601 strings with an offset when converting
source data; inspect the registered table's schema and a sample row before
building a view so a locale-formatted timestamp does not become a text
filter. When a component reads a dataset, it names columns with `*Field` properties (`xField`,
`latitudeField`, `entityField`, ...) instead of assuming a shape; the
validator checks these names against the dataset's real columns, so a wrong
one is a typed error, not a blank view.
For a control that updates a view locally, bind a filter's complete `value`
to the control's data-model path, for example `{"column": "depth", "op":
"range", "value": {"path": "/controls/depth"}}`. Initialize the path to a
two-value range before rendering. The renderer resolves changes into a fresh
data query; the bound value must satisfy the chosen filter operator.

When multiple views on one surface show the same observations, keep one
dataset identity across them. Components pointing at the same artifact
automatically share selection through the renderer's stable `__row` key. Small
inline views also link when each contains the same set of unique entity values,
even when their row order differs. The person need not request linking, and
ordinary same-dataset views need no producer-authored selection control or
path. For larger or evolving data, prefer one shared artifact so filtering,
sorting and pagination preserve row identity. For example, a script writes `stations.csv`
(columns `station`, `lat`, `lon`, `displacement_mm`), registered as
`artifact://artifact_stations01`; a `clio.chart.v1` `scatter` preset
(`"entityField": "station"`) and a `clio.map.v1`
(`"latitudeField": "lat"`, `"longitudeField": "lon"`, `"labelField":
"station"`) both set `"dataUri": "artifact://artifact_stations01"` —
clicking a point on the map highlights the matching row in the chart, and
vice versa, with no agent turn in between. Use an explicit `selection` path
and `selectionField` when views of different artifacts share a concept such
as the same station name.

## Choosing filters for exploratory views

Start with the scientific question and inspect the dataset's fields, units,
distinct values, and range. Offer a small number of dimensions that let a
reader isolate a phenomenon, compare groups, or inspect outliers. Row IDs and
nearly unique labels seldom help; spatial position, a measurement, or time
may help when the question calls for that kind of range. Match temporal
precision to the data and question rather than assuming every time field
should become a year filter.

Keep each chosen field in the registered artifact and the view's projected
`dataQuery.columns`. Maps can name useful columns with `filterFields`;
charts expose native filters for encoded fields, and tables for displayed
columns. The renderer owns the filter controls, so do not create buttons or
actions for them. Use `dataQuery.filter` for the initial scientific slice;
the reader's later filters narrow that slice. Check that the visible data,
counts, and `Reference this` agree after filtering.

## Routing actions

`Button`, checks, and several scientific components accept an `action`. Most
actions should be plain agent events (`{"event": {"name": "...", "context":
{...}}}`) — the agent receives them as an ordinary turn. Two action names
route elsewhere before the agent sees them: `run.cancel` / `run.retry` go to
the run controller (see this catalog's sidecar `events` map). Everything
else, including `approval.respond`, `agent.submit` and `form.submit`, is a
plain agent event — there is no separate closed action vocabulary to
satisfy.

When CLIO reports that a needed provider account is signed out, or a task needs
a source or remote MCP server that is not connected, explain the need in your
answer and show a `clio.connect-card.v1` with one item per provider `id` (for
example `google_drive`). The card reads live status, opens CLIO's private
sign-in on the person's side, and turns the row to Connected when it is done,
so the person acts in one click and sees the outcome without another turn. A
bare Button with the returned `login_action` opens the same sign-in but shows
neither which app it is nor whether it worked. Sign-in is performed by the
person; credentials never enter the surface or the agent's context. Show the
card in the answer, not only inside Activity. A click requests sign-in; it does
not establish that sign-in or connection succeeded, so read source status after
the person returns. Existing workspace files need no remote source connection.
Unsupported clients and offline archives cannot sign in.

A `clio.approval.v1` card asks the user your own yes/no question: its
`approval.respond` context (e.g. `{"approved": true}`) comes back to you as
the next turn's input, same as `agent.submit`. It never answers a paused
tool call. CLIO asks the user about a tool call on its own permission card,
and only the user answers it there, so never put a `permission_id` or an
`allow` / `deny` / `allow_session` / `allow_workspace` decision in a
surface.

## The scientific components, one example each

**Status** — a single labeled state, e.g. a running step:
`{"id": "s1", "component": "clio.status.v1", "label": "Ingest", "state": "running"}`.

**Metric** — exactly one number; compose several inside a `Row` or `Grid`
rather than reaching for an aggregate shape:
`{"id": "m1", "component": "clio.metric.v1", "label": "Peak displacement", "value": 4.2, "unit": \
"mm"}`.

**Progress** — a bounded or indeterminate operation:
`{"id": "p1", "component": "clio.progress.v1", "label": "Rendering", "value": 60, "max": 100}`.

**Callout** — a short flagged note, distinct from a plain `Text`:
`{"id": "c1", "component": "clio.callout.v1", "title": "Heads up", "body": "Station GNSS01 has a \
data gap.", "severity": "warning"}`.

**DataTable** — tabular rows, inline or from a dataset (see Inline values or
a dataset above); give a title via a sibling `Text`, not a property on the
table itself. Inline rows require `columns`; a `dataUri` table takes
`columns` from the dataset when omitted:
`{"id": "t1", "component": "clio.data-table.v1", "columns": ["station", "displacement_mm"], \
"rows": [{"station": "GNSS01", "displacement_mm": 3.1}]}`, or `{"id": "t1", "component": \
"clio.data-table.v1", "dataUri": "artifact://artifact_stations01", "dataQuery": {"limit": \
500}}`. Views over the same artifact link selected rows automatically. Use
`selection` with a matching `selectionField` for an explicit cross-artifact
link (see Shared selection below). `pageSize` (10, 25, 50, 100 or 500) sets
the rows shown at first; the reader can change it.

**ChoiceTable** — `clio.choice-table.v1` lets the person pick one option per
column for each row, for settings that several items share (say, a protocol
and an access level per endpoint). Give each option a `label` and, where it
helps, a `description`, an `icon` (camelCase, from the catalog's list) and a
`tone`. `defaults` adds a row whose values rows follow for the columns they
list in `inherited`. A row's `options` (`{"protocol": ["ssh"]}`) narrows a
column to some of its values for that row. A pick fires `onChoose` with
`{row, column, value}` in its context; apply it and re-send the surface.
`rowMenu` and `add` are further actions; set `rowActionsStyle: "icons"` (with
`icon` and `tooltip` on menu items) to render row actions as inline icon
buttons instead of an overflow menu. `rows` is inline or a binding such as
`{"path": "/items"}`:
`{"id": "c1", "component": "clio.choice-table.v1", "label": "Endpoints", \
"columns": [{"id": "access", "title": "Access", "options": [{"value": "open", \
"label": "Open", "icon": "lockOpen"}, {"value": "locked", "label": "Locked", \
"icon": "lock", "tone": "positive"}]}], "rows": [{"id": "a", "title": "Alpha", \
"values": {"access": "locked"}}], "onChoose": {"event": {"name": "choose"}}}`.

**Dialog** — `clio.dialog.v1` is a modal the person opens from a `trigger`
(the id of a component drawn in place, such as a `Button`) or that you open by
setting its `open` binding to true. Its body is one `content` component, or up
to 8 `tabs` whose `child` ids each name a component, with `activeTab` bound to
the shown tab's id and optional `onTabChange` action. `rail` shows numbered steps,
`status` one line above the footer (whose `action` may carry `icon` and
`tooltip`), and the footer holds `test`, `back`, `cancel`, `confirm`, and
optional `footerNote`; set `alert: true` for destructive confirmation semantics.
A `cancel` without an action, Escape and the close button fire `onClose`:
`{"id": "d1", "component": "clio.dialog.v1", "title": "Add endpoint", \
"open": {"path": "/dialogs/add"}, "trigger": "add-open", "content": "add-body", \
"cancel": {"label": "Cancel"}, "confirm": {"label": "Save", "action": \
{"event": {"name": "save", "context": {"values": {"path": "/add"}}}}}}`.

**Picker** — `clio.picker.v1` lets the person pick one item from a list with a
`title`, `subtitle`, `chips` and `meta` per item. `help` sits under `label`,
`search` adds a search box, `limit` shows that many until the person searches,
`hiddenNote` explains hidden items, `rowActionLabel` labels a trailing row
action, items sharing a `group` sit under one heading, and `variant: "select"`
draws a compact dropdown instead. A pick writes the item's `value` to the
`value` binding and fires `onPick` with `{value}` in its context:
`{"id": "p1", "component": "clio.picker.v1", "label": "Site", "search": \
"Search sites", "value": {"path": "/add/site"}, "items": [{"value": "alpha", \
"title": "Alpha", "chips": ["SSH"]}], "onPick": {"event": {"name": "pick"}}}`.
`variant: "table"` draws the items as rows under `columns` (`{id, title, filter}`),
each item's `cells` keyed by column id; the person sorts by a heading, searches,
and filters a column marked `filter`. `groups` (`{title, note, collapsed}`) orders
the group headings; a collapsed group opens when a search or filter matches in it.

**StepList** — `clio.step-list.v1` shows ordered live check or connection steps
(`steps[]` with `id`, `title`, `state`, optional `detail` and inline `prompt`
carrying `verbatim`, `input`, or `actions`) plus an optional header `stop`
action:
`{"id": "sl1", "component": "clio.step-list.v1", "title": "Connection check", \
"status": "running", "steps": [{"id": "s1", "title": "Open tunnel", "state": "running"}]}`.

**Markdown** — `clio.markdown.v1` renders a read-only Markdown document. Pass
exactly one of inline `markdown` or `dataUri` (a registered artifact):
`{"id": "md1", "component": "clio.markdown.v1", "title": "Site guide", \
"markdown": "## Login\\nUse SSH keys."}`.

**FactGroups** — `clio.fact-groups.v1` displays grouped plain-language facts
with optional `technical` labels, `source`/`sourceTone` provenance badges, and
explicit `unknown`/`unknownLabel` gaps:
`{"id": "fg1", "component": "clio.fact-groups.v1", "groups": [{"title": "Compute", \
"facts": [{"label": "Scheduler", "technical": "slurm", "value": "Slurm 24.05"}]}]}`.

**Form and navigation controls** — `TextField` supports `help`, `placeholder`,
and `enabled` (shaded while false; compute it from another choice with
`includes`: `"enabled": {"call": "includes", "args": {"value": {"path": "/add/spend"}, \
"item": "above"}, "returnType": "boolean"}`). `ChoicePicker` supports `help`.
`Button` supports `tooltip` and `tone` (`"default"` or `"destructive"`); wrap an
`Icon` child with `accessibility.label` or `tooltip` for a square icon button.
`Tabs` supports `tabs[].id`, `tabs[].icon`, `tabs[].tooltip`, `activeTab`, and
`onTabChange`.

**Mermaid** — declarative diagram source rendered with Pele, with compatibility
for existing Mermaid documents. Pele is the renderer; keep the component name
`clio.mermaid.v1` and provide Mermaid-family text, not renderer API options.
The `clio.mermaid.v1` schema's `x-clio-authoring` annotation contains the complete
supported-family inventory, source syntax, runnable examples, notation variants,
viewer controls, folder targets and recovery. Load that component in the same
schema batch as the layout. No separate syntax skill is required.
`create-diagram` is optional guidance for choosing and reviewing diagrams.
Inline `source`, or `dataUri` to a registered `.mmd`/text file:
`{"id": "d1", "component": "clio.mermaid.v1", "source": "graph TD; A-->B;"}`.
Choose a diagram and panel width that keep its relationships readable; equal,
uneven and full-width layouts are options, not a fixed recipe. For explicit
folder navigation use a standalone `click stage "workspace-folder:reports" "Open reports"`
line naming an existing node and a relative directory in the current workspace.
The client strips this guarded link before rendering and opens Files on click;
it neither runs a callback nor grants access. Arbitrary click handlers, external
link targets, init directives and HTML remain unsupported. Inspect the rendered
image at the person's viewing width and revise cropping or unreadable labels.

**Map** — labeled points or GeoJSON geometry on a flat (2D) map; `bearing`
and `pitch` turn and tilt it, and it has no globe view. Interactive 3D globes
come from a plugin (such as Geo), which offer_plugin's search finds. The
renderer owns the basemap, so never pass tile/style URLs. Inline points are capped at 500; a
`dataUri` map names its columns with `latitudeField`/`longitudeField`/
`labelField` (required) and optionally `idField`/`detailField`/
`categoryField` for categorical colours or `valueField` for a numeric colour
scale (with optional `valueLabel` and `valueUnit`), and is bounded by
`dataQuery`/`limit` instead.
The renderer supplies the corresponding legend; inline points may carry a
numeric `value` for the same continuous scale. Keep measured magnitudes numeric
in `value`/`valueField` rather than making each distinct number a category.
For exploratory maps, `filterFields` names columns worth narrowing; omit it
for the default map fields. A map needing filters on measured columns should
use a registered table even when only a few rows are shown: inline points do
not retain arbitrary measurement columns.
For time-ordered paths such as storm tracks, give `trackField` (the track ID)
and `orderField` (an ISO-8601 timestamp or numeric sequence) with a `dataUri` map.
The renderer joins positions within each track, keeps the observations
selectable, and colours paths by track when no other colour field is set.
For a large track archive, choose a meaningful period or named subset with
`dataQuery` so people can distinguish paths. Keep the full file as an artifact;
an arbitrary row limit can cut a track in half.
Check a few parsed coordinates against the source before registering a path
dataset. A swapped or repeated latitude/longitude column produces a plausible
looking file but a misleading map.
For a registered GeoJSON FeatureCollection of points, lines, or polygons,
use `geojsonUri` and optionally name feature-property fields with `labelField`,
`detailField`, `categoryField`, or `valueField`. The renderer fits the geometry,
colours it, and provides feature selection. Do not also pass `points` or `dataUri`.
`{"id": "map1", "component": "clio.map.v1", "points": [{"id": "s1", "label": "GNSS01", \
"latitude": 34.1, "longitude": -118.3}]}`, or `{"id": "map1", "component": "clio.map.v1", \
"dataUri": "artifact://artifact_stations01", "latitudeField": "lat", "longitudeField": "lon", \
"labelField": "station"}`. `selected` still marks one point by id. Views over
the same artifact link selected rows automatically; bind `selection` with a
matching `selectionField` for an explicit cross-artifact link.

**Workflow** — a bounded node/edge graph, useful for showing a multi-step
plan's progress. Inline `nodes` and `edges` together, or `dataUri` to a
registered JSON file shaped `{"nodes": [...], "edges": [...]}` (never both,
never neither):
`{"id": "wf1", "component": "clio.workflow.v1", "nodes": [{"id": "fetch", "label": "Fetch"}, \
{"id": "process", "label": "Process"}], "edges": [{"source": "fetch", "target": "process"}]}`.
A node may carry an `action`, run when it is clicked; bind `selected` to follow a selection.

**Opening views** — `openView` opens a study view (its `view` entry id) or a
dashboard (its `artifact://` URI) from any conversation of this workspace,
optionally applying a selection at `/selection/<key>`. A tree of a study's branches can open
each branch's view from its node, and a button can open another dashboard on one case:
`{"functionCall": {"call": "openView", "args": {"view": "artifact://artifact_abc123", \
"selection": {"key": "case", "field": "case", "values": ["c07"]}}, \
"returnType": "void"}}`.

**Slider** — `clio.slider.v1` is a numeric control for a physical
parameter: it keeps a `step` (for example `0.01`), shows `unit`, and has a
number box so an exact value can be typed. Set `range: true` with a pair of
values for a lower and upper bound. The Basic `Slider` moves in whole
numbers only; use this one for thresholds, scale factors, intervals, or any fraction:
`{"id": "iso", "component": "clio.slider.v1", "label": "Density threshold", "min": 0, \
"max": 1, "step": 0.01, "value": {"path": "/iso"}}`.

**Date and time** — `DateTimeInput` accepts an ISO 8601 string (or a bound
string path). Set `enableDate` and/or `enableTime` for the parts the person
needs to edit; optional `min` and `max` constrain the allowed value.

**Message drafts** — `clio.message-draft.v1` presents labelled alternatives
for an email, Slack message, or text when the person asks for wording they can
review or adapt. Supply one to eight versions with distinct labels and bodies;
email versions can include recipients and subjects. The viewer can edit the
displayed draft directly, switch between alternatives without losing those
edits, copy it, choose a mail destination for an email draft, or put the edited
version into the composer. The mail links carry recipients, subject, and body,
but not file attachments. None of those actions sends the message from CLIO.

**Weather** — `clio.weather.v1` presents observed conditions and hourly or
daily forecasts for a location, including field sites. Supply the source,
observation time, IANA time zone, units, and structured forecast values from
the evidence already gathered. Longer hourly and daily series remain browsable
in the viewer; the renderer makes no weather request. An
ordinary weather question may benefit from this compact view alongside a
short answer to the person's actual decision.
Use an explicit UTC offset or Z in `observedAt` and every hourly `time`
(for example `2026-10-03T08:00:00-07:00`); daily `date` is `YYYY-MM-DD`.

**Steps** — `clio.steps.v1` is a visual step-by-step guide ("A, then B, then C")
when the person must build, assemble, or operate something. The step's
`visual` is what makes it a guide rather than the numbered list the person
could already read in prose: they see the state each step reaches and where to
act. A step whose action has a place (a part that joins, a control to click, a
port to wire) needs a visual for that reason; a guide where no step has one is
the list again, and repeating the steps as prose beside the view is the list
twice.
For physical or CAD work, use `kind: "model"`: the thing as it stands after
each step, with `highlight` naming what that step adds. What is added may be a
piece that joins (then `assemble` slides it into place) or a feature made on
what is already there: a sketch, a pad, a hole, a wire. A model shows that
whole state in the 3D view the person's tool shows; a flat drawing shows only
one face of it. You can write the mesh yourself; a plain-text OBJ with an
`o <name>` line per piece or feature needs no library, and its object names
are what `highlight` matches. The viewer draws the whole mesh, so a step's mesh
holds only what exists by then.
For software, use `kind: "image"` with a real screenshot (one you captured, or
the guide's own) and 0–1 fractional `marks` (`point`, `box`, `arrow`) on the
control. Do not invent a screenshot of an app you cannot see; a model or a
drawn diagram of the state the step reaches is honest instead. A recipe or
protocol whose steps are measured actions rather than places can rely on
ingredients, quantities and timers.
Set `actor` (`"agent"` or `"person"`) when work is split between CLIO and the
person so it is clear which steps CLIO completes and marks done and which ones
the person confirms. Number nothing in `title`; the view numbers the steps.
Bind `progress` to a data-model path when progress should remain part of the
surface's state; the renderer handles checkboxes, timers, and rescaling without
another agent turn.
For a recipe, put measured materials in `ingredients` and cooking actions in
`steps`. Ingredients scale with servings but do not count toward completed
steps. Keep the title independent of the starting servings, since that value
can change in the viewer. A protocol without a separate materials list can keep quantities on
the steps that consume them.
Put variable amounts in `quantity` and `quantityUnit`; keep `detail` valid
after the person changes the scale. For four samples at 2 mL each, use
`baseAmount: 4`, `quantity: 8`, and detail “Add 2 mL to each tube.” A detail
saying “8 mL total for 4 samples” becomes false when scaled; omitting the
2 mL per-tube instruction leaves the procedure ambiguous.
For countable items, set `quantityUnit` to the singular label and
`quantityUnitPlural` to the plural label so 1 egg and 2 eggs both read well.
For recipes, do not repeat starting cup, tablespoon, or egg amounts in `detail`
beside a scaled gram or count quantity; those fixed equivalents become false
when servings change. Keep checkboxes for actions the person performs, and
combine closely related preparation where that makes the guide easier to scan.

**Compare** — `clio.compare.v1` puts two images behind a draggable divider when
you have changed something visual (a web page, a plot, a figure, or a processed
image). Showing before and after on top of each other lets the person scrub
across the boundary and judge the change directly instead of flipping between
two separate images.

**Connect card** — `clio.connect-card.v1` lists storage sources, model providers
(`kind: "provider"`) or remote MCP servers with their icons and a Connect button
when a task needs a connection that is not set up yet. Offering the card lets the
person sign in in one click instead of reading prose instructions, and once
connected the row switches to Connected with a Use button.

**MeshViewport** — an orbitable 3D view of one registered triangle mesh.
It reads GLB/glTF, OBJ (optionally with `materialUri` for an MTL artifact),
STL, PLY, FBX, 3MF, VTK, VTP, and Draco. Put the file in an artifact and
set `meshUri`; set `format` when the file cannot be recognized from its
bytes, especially 3MF or binary STL. Parsing failures name the format and
the missing or invalid shape. Generic files show geometry and material
colours; texture images are reported as unavailable. A CLIO FEA GLB can
also carry node or cell results: `field` colors by one result, `frame`
chooses a result frame, and `thresholdField` with `thresholdMin`/
`thresholdMax` shows cells in range. Bind those values to controls when
the person should explore them. `camera` aims the view: a literal
`{"position": [x, y, z], "target": [x, y, z]}` in the model's units (with
optional `up`, `fov`, `zoom`) turns it to what you need to see, such as a
connector opening or a standoff, and `capture_a2ui_surface` then shows it
there; bind `camera` to a path when a later action should keep or move the
chosen angle. `nodeOpacity` maps node names in the model to an
opacity from 0 to 1, e.g. `{"lid": 0.3, "base": 0.3}` to see a board through its
case; a name the model lacks is reported in the view. To show the case a person selects, bind
`meshUri` to the selection, e.g. `{"path": "/selection/case/values/0"}`
over a table whose selection field holds each case's artifact URI; one
viewer then follows the table instead of one viewer per case. A 3D view
needs room to be read: `height` sets it in pixels (the default is 320),
and in a `Row` the children's `weight` shares the width, so a viewer can sit
between spacers instead of filling or squeezing the line; a list of cases
usually reads best beside or below it. Viewports with a `syncGroup` share
camera and color range:
`{"id": "vp1", "component": "clio.mesh-viewport.v1", "title": "Design", "meshUri": \
"artifact://artifact_abc123", "field": "DENSITY", "frame": {"path": "/cycle"}, \
"thresholdField": "DENSITY", "thresholdMin": {"path": "/iso"}, "thresholdMax": 1}`.

**RasterViewport** — `clio.raster-viewport.v1` presents a registered
two-dimensional NPY, numeric CSV grid, GeoTIFF, NetCDF, or zipped Zarr
artifact. Set `rasterUri` (or bind it to a selection, as for a mesh); for
a NetCDF or Zarr file with several arrays, set `variable`, or `band` for a
multiband GeoTIFF. `height` sizes it as for a mesh. Optionally set `unit`
and a `colormap`. The viewer queries a bounded sample for its visible
extent and supplies hover values, a colour legend, pan, zoom, region
selection, export, and Reference this without renderer actions in the spec.
Use this when the spatial pattern or grid cells matter more than a table
of sampled values. A NetCDF variable with a time (or other leading)
dimension draws one frame and says which; bind `selection` to the shared
`/selection/<key>` path with `selectionField` naming that dimension
(`"time"`) and the field follows the chart, map or app view on that path.
Grids with latitude and longitude coordinates are placed by them. To draw
categories over the field, set `overlay` to an integer variable of the same
NetCDF or Zarr store on the same grid, as `{"variable": "classes",
"opacity": 0.5}`: 0 and missing cells stay clear, each other value gets its
own colour and a legend entry, and the overlay follows the same frame.

**LayeredMap** — `clio.layered-map.v1` draws gridded fields, points, tracks
and shapes on one flat map with one time axis. Each of up to 12 `layers` has
an `id`, a `kind` and a `label`: a `grid` layer reads a registered NetCDF or
zipped Zarr with longitude and latitude, or a GeoTIFF, COG, VRT or IMG in any
CRS (`gridUri`, `variable`; for a raster `variable` selects the band; hold other
leading dimensions with `fixed`, such as `{"level": 500}`) and is drawn as
tiles rendered next to the data; `points` and `tracks` layers read a
registered table (`dataUri`, `latitudeField`, `longitudeField`, `idField`,
and for tracks `trackField` and `timeField`); `shapes` reads GeoJSON
(`geojsonUri`). Bind `time` to `/selection/<key>` with `timeField`: the
scrubber writes it, grids draw the nearest frame and rows after it are
hidden, and a chart or table on the same path follows. `draw` lets the
person draw a `box`, `path` or `point`; the GeoJSON geometry is written at
`draw.value` (for example `{"path": "/view/path"}`), and with `action` the
person can send it, so a recomputed section or subset uses the drawn path.
An `editable` points layer lets the person move points; moves go to `edits`:
`{"id": "m1", "component": "clio.layered-map.v1", "layers": [{"id": "sst", \
"kind": "grid", "label": "SST anomaly", "gridUri": "artifact://artifact_abc", \
"variable": "anomaly", "colormap": "balance"}, {"id": "ev", "kind": "tracks", \
"label": "Events", "dataUri": "artifact://artifact_def", "latitudeField": "lat", \
"longitudeField": "lon", "idField": "event", "trackField": "event", \
"timeField": "time"}], "time": {"path": "/selection/time"}, "timeField": "time", \
"selection": {"path": "/selection/event"}, "selectionField": "event"}`.

**Section** — `clio.section.v1` shows a registered section file (dimensions
`distance` and a vertical such as pressure or depth, as the section tools
write) with filled colour, contours every `contourInterval`, and the stations
along it; `variables` lets the person switch. Bind `selection` with
`selectionField` naming the profile id so a selected station highlights the
same profile in a profile stack or on a map; `pointer` receives the clicked
`{distance, vertical, value}`.

**ProfileStack** — `clio.profile-stack.v1` draws many vertical profiles from a
table (one row per sample: `profileField`, `verticalField`, `valueField`),
inline `data` or `dataUri`. `variables` lets the person switch value columns;
`overlayField` draws a second column dashed on the same profiles (model
against observation). The person can toggle and exclude profiles; bind
`excluded` (for example `{"path": "/view/excluded"}`) so the excluded ids
reach you with every action, and add `action` to let them send the choice.
Bind `selection` with `selectionField` to link profiles with the map's
points and the section's stations.

**McpApp** — `clio.mcp-app.v1` puts a server's interactive view (an MCP App)
in the surface. `server`, `tool` and `arguments` are the call that opens the
view, exactly as you would make it; CLIO makes it when the surface is shown.
`state` links the view to the data model. Each channel names the `key` the
view reports in its context (the keys appear in the view's context in your
turn), the `path` that value is written to, and optionally a `tool`, of the
server or of the view, that CLIO calls with `{key: value}` when another
component changes the path. At a `/selection/<key>` path the value is the
shared selection's one value, so a chart, table or map bound to that path
follows the view and drives it:
`{"id": "app", "component": "clio.mcp-app.v1", "server": "viewer", "tool": \
"open_view", "arguments": {"file": "run.vtu"}, "state": [{"key": "time", \
"path": "/selection/time", "tool": "set_time"}], "height": 480}` beside a
chart with `"selection": {"path": "/selection/time"}, "selectionField": "time"`.
A live view runs only while its server does; give `recordingUri` a video of it
(an exported animation) and the surface plays that when the view cannot open,
so a shared or archived dashboard still shows it.

**Chart** — `clio.chart.v1` draws any Vega-Lite chart over tabular rows.
Prefer a `preset` over writing a `spec`: `trajectories` (one line per entity
over time or a step), `spectra` (one curve per entity over wavelength or
frequency), `scatter`, `boxplot` (distribution per category, with each entity
as a point), and `heatmap` (grid colored by a value). Fill a preset by naming
columns: `xField`, `yField`, `entityField` (what one line, point, or cell
belongs to — a run, a sample, a station), and optionally `colorField` (a
group), `facetField` (small multiples), and `xType` (`temporal`,
`quantitative`, `ordinal`). The renderer highlights selected data and dims
the rest. For trajectories and spectra, a dot selects one observation;
Ctrl-click selects the whole curve; Shift adds or removes at either level.
When comparing series from different
calendar periods, an elapsed-time or sample-index `xField` from each series'
own start makes their shapes comparable. Keep absolute timestamps in the
dataset for map, table, and hover context. If a few series are requested
without names, choose a representative subset, state the criterion, and let
the reader refine it. The rows come only from `data`
(small inline rows) or `dataUri` (a registered table artifact, optionally narrowed with
`dataQuery`) — never from the spec. `dataQuery` is the server's table query:
`columns`, `filter` (`{column, op, value}` with `op` one of `eq`, `in`,
`range`, `isnull`), `aggregate` (`groupBy` plus `metrics` of `{column, fn}`),
`downsample` (`mode` `none`, `stride`, or `per_entity_lttb` with `x`, `y`,
`entityColumn`, `maxPerEntity`), and `limit`. For many long series, keep
each entity's shape with `per_entity_lttb`:
`"dataQuery": {"columns": ["t", "disp_mm", "station"], "filter": [{"column": \
"network", "op": "eq", "value": "CI"}], "downsample": {"mode": "per_entity_lttb", \
"entityColumn": "station", "x": "t", "y": "disp_mm", "maxPerEntity": 500}}`.
When no preset fits, a hand-written `spec` must leave `data` out (or
use exactly `{"name": "source"}`), must not contain `url`, and stays small
(64 KB, at most 8 views). Its top level takes the usual Vega-Lite grammar
(`mark`, `encoding`, `layer`, `facet`, `hconcat`, `vconcat`, `concat`,
`repeat`, `spec`, `transform`, `params`, `width`, `height`, `title`,
`resolve`, `config`, `autosize`, `description`, `$schema`, `data`), plus
the data-free layout keys `columns` (wraps a facet/repeat/concat grid),
`spacing`, `padding`, `align`, `bounds`, `center`, and `projection` (a
geoshape or point-map projection) — never `url`, anywhere. A wrapped
facet, three columns per row:
`{"facet": {"field": "category", "type": "nominal"}, "columns": 3, \
"spec": {"mark": "point", "encoding": {"x": {"field": "t", "type": \
"quantitative"}, "y": {"field": "v", "type": "quantitative"}}}}`.

A row cell can also hold a GeoJSON Geometry object (`Point`, `MultiPoint`,
`LineString`, `MultiLineString`, `Polygon`, `MultiPolygon`, or
`GeometryCollection`) instead of a scalar — enough for a real choropleth
over rows the agent already holds, no artifact needed: a `geoshape` mark
reads a `shape` encoding typed `geojson`, with `projection` for the map
projection:
`"data": [{"geometry": {"type": "Polygon", "coordinates": [[[-100.0, \
40.0], [-99.0, 40.0], [-99.0, 41.0], [-100.0, 41.0], [-100.0, 40.0]]]}, \
"value": 12}]` with spec `{"mark": "geoshape", "encoding": {"shape": \
{"field": "geometry", "type": "geojson"}, "color": {"field": "value", \
"type": "quantitative"}}, "projection": {"type": "mercator"}}` — no
`projection.fit` needed; the renderer fits the map to the geometry
present in the rows. A lon/lat point map needs no geometry cells, just
`latitude`/`longitude` encodings plus `projection`:
`{"mark": "circle", "encoding": {"latitude": {"field": "lat", "type": \
"quantitative"}, "longitude": {"field": "lon", "type": "quantitative"}, \
"size": {"field": "value", "type": "quantitative"}}, "projection": \
{"type": "equirectangular"}}`.

A complete preset-based component, for comparison:
`{"id": "ch1", "component": "clio.chart.v1", "title": "Displacement", "preset": \
"trajectories", "xField": "t", "xType": "temporal", "yField": "disp_mm", "entityField": \
"station", "dataUri": "artifact://artifact_abc123"}`.

**Shared selection** — `clio.chart.v1`, `clio.data-table.v1`, and
`clio.map.v1` automatically link rows when they read the same `dataUri` on
one surface. The renderer uses the server's stable `__row` key. For links
across different artifacts, bind `selection` to `/selection/<key>`; the value
there is `{"field": "<column>", "values": [...], "source": "<component id>"}`.
Every component bound to the same path follows it: clicking a point in a
chart highlights the same observation in the table and on the map, with no
agent turn in between. Seed an explicit selection with `updateDataModel` at that path,
and read the current one from the data model (or a `Button` whose event
context binds the path) when the scientist asks about "the selected" items.
A chart's selection covers `selectionField`; trajectory and spectra presets
default to `__row` for exact point selection while retaining `entityField`
for line geometry. `clio.map.v1` and `clio.data-table.v1` have no such default,
so `selectionField` is required on either whenever `selection` is bound to
a path — name the same dataset column every linked component uses, or the
values on each side won't actually match up. To set a selection from an
action instead, call
`selectData` with the path, the field, and the ids; it writes
`{"field": ..., "values": rowIds, "source": "selectData"}` there:
`{"functionCall": {"call": "selectData", "args": {"path": "/selection/stations", \
"field": "station", "rowIds": ["GNSS01", "GNSS07"]}, "returnType": "void"}}`.

**Artifact** — reference a registered artifact by its returned URI (an
`artifact://` id if that is all registration returned), never a bare
filesystem path:
`{"id": "a1", "component": "clio.artifact.v1", "name": "results.csv", "uri": \
"artifact://artifact_abc123", "mediaType": "text/csv"}`.

**Code** — syntax-highlighted source, not wrapped in a `Text` block. Inline
`code`, or `dataUri` to a registered source file (`language` is always
required, since it can't be inferred from either):
`{"id": "code1", "component": "clio.code.v1", "code": "print('hello')", "language": "python"}`.

**Diff** — a unified diff for one path. Inline `diff`, or `dataUri` to a
registered diff/patch file:
`{"id": "diff1", "component": "clio.diff.v1", "path": "src/model.py", "diff": "@@ -1,2 +1,2 \
@@..."}`.

**ActionCard** — up to six labeled actions attached to a short pitch:
`{"id": "ac1", "component": "clio.action-card.v1", "title": "Rerun with corrected offsets?", \
"body": "The last run used a stale baseline.", "severity": "info", "actions": [{"label": "Rerun", \
"action": {"event": {"name": "run.retry"}}}]}`.

**Approval** — your own yes/no question, one to four actions; the answer
comes back as a plain agent turn (see Routing actions above):
`{"id": "ap1", "component": "clio.approval.v1", "title": "Delete 3 stale \
checkpoints?", "reason": "Disk pressure on the run volume.", "risk": \
"Checkpoints cannot be recovered once removed.", "actions": [{"label": \
"Approve", "action": {"event": {"name": "approval.respond", "context": \
{"approved": true}}}}, {"label": "Cancel", "action": {"event": {"name": \
"approval.respond", "context": {"approved": false}}}}]}`.

## Accessibility

`accessibility.label`/`.description` are always objects (or a data binding),
never a bare string on their own — wrap the text: `{"label": "Submit"}`.
"""

BASIC_INSTRUCTIONS_MD = """\
# Producing surfaces on the official Basic catalog

This is the upstream A2UI 0.9.1 `catalogs/basic/catalog.json` catalog,
vendored verbatim — general-purpose layout, text, media, and input
components with no CLIO-specific additions. See `rules.txt` in this
directory for the upstream authoring rules (required properties per
component); the catalog file itself is the full contract.
"""
