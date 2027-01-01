# Changelog

## Unreleased

## [0.9.15] - Unreleased

Every 0.9.14 record still loads through the models. A reader on 0.9.14 or older refuses a
stall notice that carries these fields, so ship a writer only behind readers that pin 0.9.15.

### Added

- `ContextReferenceMessageBlock.ref_kind` has `plugin_item`: a thing a plugin named with `@`,
  such as a flow. Its `ref_id` is `<plugin>/<mention>/<item>`.
- `InjectionMetadata.behaviors`: the plugins' behaviors that gave the agent the text of an
  injection, each an `InjectionBehavior` with `id`, `title` and `plugin`.
- `NoticeMetadata.by` and `NoticeMetadata.reason`: which behaviors a `hook_*` notice is about,
  and what one said of it.
- `NoticeMetadata` declares the stall record of a `model_stream_stall` notice:
  `provider`, `stall` (silent / runtime_lost / phase / resend), `action` (fail /
  resend), `phase`, `tries`, `max_tries`, `retry_attempt`, `settled` (answered /
  closed), `answered_try`, `model`, `model_label`, `provider_label`,
  `reasoning_effort`, `silent_s`, `limit_s`, `next_wait_s`, `ping_failed` (bool)
  and `ping_error`. Run internals (actor, variant try) stay server-side.

### Removed

- `PolicyEnvelope.enrollment_url` and the `"hub_enrollment"` value of `PolicyDeliverySource`:
  CLIO no longer enrols with a Hub. An envelope already deployed keeps loading. 0.9.14 and
  older wrote `enrollment_url` in every envelope, empty or not, and the model ignores the key;
  a `source` of `hub_enrollment` reads as `system_file`. The JSON Schema describes what is
  written now and refuses both, so read a deployed envelope with the model.
- `RolloutPolicy` and `PolicyProfile.rollout` (`ring_required`, `canary_percent`,
  `pilot_percent`, `cohort_overrides`): nothing acted on them. A deployed profile that carries
  `rollout` keeps loading, and the model ignores the key. It stays part of what the envelope's
  `sha256` covers: check the digest over the document as deployed, and compile one with the
  key's former defaults filled in, or a reader on 0.9.14 and older refuses the envelope.
  `RolloutRing` stays for the release group a seat reports, and is now defined in
  `clio_schemas.telemetry`.
- `PolicyEnvelope.signature`: nothing wrote or checked one. 0.9.14 and older wrote the empty
  key in every envelope, and the model ignores it, so a deployed envelope keeps loading. The
  key was never part of what `sha256` covers.
- Every other setting of a policy profile that nothing enforced: `workspace`, `academic`,
  `models.by_classification`, `telemetry.max_tier`, `telemetry.product_metrics`,
  `telemetry.domain_metrics`, `provenance.agentic.allow_dev_factory`,
  `provenance.agentic.native.path`, `provenance.agentic.flowcept.privacy_tier`,
  `provenance.agentic.flowcept.settings_path` and `provenance.artifacts.cmf`, with the models
  `WorkspaceGovernancePolicy`, `AcademicDisclosurePolicy`, `CmfProviderSettings` and the type
  `WorkspaceDataClass`. As with `rollout`, a deployed profile that carries them keeps loading,
  and they stay part of what `sha256` covers.

## [0.9.14] - 2026-12-19

### Added

- `clio_schemas.vault`: canonical token vault and swarm delegation contracts
  (`Upkeep`, `Secret`, `Renewal`, `Origin`, `Credential`, `Bundle`, `VaultIdentity`,
  `CredentialInfo`, `DelegationItemPlan`, `ExcludedProviderPlan`, `SiteTargetStatus`,
  `DelegationPlan`, `PendingDelegationPrompt`, `DelegationEntryReport`, `ReceiveReport`,
  `DelegationProviderSummary`, `Delegation`, `RecallResult`, `SignOutResult`,
  `VaultErrorPayload`, and typed `VaultError` exception hierarchy).
- `clio_schemas.secret_storage`: `CredentialSwarmState`, `SwarmOffReasonCode`,
  `CredentialSwarmInfo`, and optional `CredentialLocationInfo.swarm`.
- The A2UI data source pattern accepts `study://<study>/checks`, the study source with one
  row per check of a science log.

### Removed

- Removed the superseded grant/issuer protocol module and its exported schemas, along
  with `IssuerLocation`, `SecretStoragePolicy.allowed_issuer_locations`, and
  `"remote_broker"` from `SecretBackendKind`.

## [0.9.13] - 2026-12-18

Additive: every 0.9.12 surface still validates. A reader on 0.9.12 or older refuses a
surface that uses this, so ship a writer only behind readers that pin 0.9.13. (Written as
0.9.5 on its branch; renumbered after `develop` moved on to 0.9.12.)

### Added

- `clio.raster-viewport.v1`: optional `overlay` (`RasterOverlay` with `variable` and
  optional `opacity` from 0 to 1, default 0.5): a second, integer variable of the same
  NetCDF or zipped Zarr store drawn over the grid with a categorical palette. 0 and
  missing cells are clear; the overlay follows the base's frame, extent and sampling.

## [0.9.12] - 2026-12-18

### Added

- `clio-workspace/v1` kernel components (`catalog.json`, `catalog.clio.json`, `instructions.md`,
  and pydantic models in `clio_schemas.a2ui.v0_9_1.content_components`):
  - `clio.step-list.v1` (live numbered check/connection steps with Stop control and inline prompts).
  - `clio.markdown.v1` (read-only Markdown document, inline `markdown` or artifact `dataUri`).
  - `clio.fact-groups.v1` (grouped plain-language facts with secondary technical terms and provenance).
- Promoted extended kernel props across `clio-workspace/v1` matching `gact-tui`'s renderer bounds:
  - `Tabs`: `tabs[].id`, `tabs[].icon`, `tabs[].tooltip`, `onTabChange`.
  - `TextField`: `help`, `placeholder`.
  - `ChoicePicker`: `help`.
  - `Button`: `tooltip`, `tone` (`default` | `destructive`).
  - `clio.picker.v1`: `help`, `hiddenNote`, `rowActionLabel`.
  - `clio.choice-table.v1`: `rowActionsStyle` (`menu` | `icons`), `ChoiceMenuItem.icon`, `ChoiceMenuItem.tooltip`.
  - `clio.dialog.v1`: `tabs` `maxItems` raised to `8`, `DialogTab.tooltip`, `onTabChange`, `back`,
    `footerNote`, `alert`, and `status.action.{icon, tooltip}`.

## [0.9.11] - 2026-12-14

### Added

- Former grants module (superseded by `clio_schemas.vault` in 0.9.14): canonical grant
  and issuer wire contracts exported to JSON Schema and generated TypeScript.
- `clio_schemas.secret_storage`: additive forwarding gate fields on
  `SecretStoragePolicy` (`allow_remote_grant_forwarding`, `max_remote_grant_ttl_s`).

## [0.9.10] - 2026-12-14

### Changed

- Simplified `PolicyProfile` (`clio_schemas.policy_profile`) by removing `org_id_patterns` /
  `PrivacyRedactionPolicy` and the institution-specific profile ID example. Existing policy
  files carrying `privacy.org_id_patterns` or top-level `org_id_patterns` continue to load
  cleanly by ignoring the removed field.

## [0.9.9] - 2026-12-14

### Added

- `clio_schemas.secret_storage`: canonical `SecretBackendKind`, `SecretStorageMode`,
  `SecretStorePosture`, `CredentialLocationInfo`, `RevocationStatus`,
  `RevocationOutcome`, and `SecretStoragePolicy` contracts exported to JSON Schema and
  generated TypeScript.
- `SecurityGovernancePolicy.secret_storage` in `clio_schemas.policy_profile` (defaults
  to `SecretStoragePolicy()` so existing managed-policy payloads without `secret_storage`
  validate unchanged).
- Optional `ConnectedSource.credential_location` in `clio_schemas.connected_resources`
  and `"secret_store"` in `RuntimeSubsystem` in `clio_schemas.telemetry`.

## [0.9.8] - 2026-12-14

### Added

- `clio_schemas.policy_profile`: canonical `PolicyProfile` (`clio.policy_profile.v1`),
  `PolicyEnvelope`, privacy tiers (`off | metadata | redacted | full`), exclusive
  `provenance.agentic.store` (`native | flowcept`) and `provenance.artifacts.provider`
  (`native | cmf`) policies, and top-level `TelemetryPolicy` capped at `metadata`.
- `clio_schemas.telemetry`: shared operational telemetry rollup contracts
  (`TelemetrySummary`, `TelemetryTimeseriesPoint`, `ModelUsageRow`, `CapabilityUsageRow`,
  `FailureHotspotRow`, `FleetClientRow`, `TelemetryStorageStatus`,
  `WirePreviewComparison`) exported to JSON Schema and generated TypeScript.

## [0.9.7] - 2026-12-14

The schema shape is unchanged. Writers stop emitting `null` for absent optional A2UI
fields, and the wheel ships a contract corpus.

### Added

- `clio_schemas/schemas/contract/`, shipped in the wheel: the payloads clio-agent,
  gact-tui and clio-relay exchange (server and client messages, client capabilities,
  catalog sidecars, components and persisted records), with each row marked as
  captured from a live run or a consumer fixture, or as reconstructed. Consumers can
  run the same rows.

### Fixed

- `A2UIClientMessage` no longer dumps `"action": null` or `"error": null`; the dump
  failed the vendored `client_to_server.json` it is meant to satisfy. The same fix
  covers `createSurface`'s `theme` and `sendDataModel`, `updateDataModel`'s `path`,
  and unset optional component properties.
- Components no longer write defaults that were never set. An action's function call
  used to dump `returnType: "boolean"`, which the catalog refuses for an action
  (`void`). Client capabilities no longer write `inlineCatalogs: null`.
- The generated TypeScript types `updateDataModel`'s `value` as `unknown`. It was an
  object-only `Value` interface, which refused the strings, numbers, arrays and `null`
  the wire allows.

### Changed

- CI is narrow and deep. The roughly 1,100 per-feature and per-bug tests are replaced
  by the contract corpus, read and written back both ways in Python and typechecked
  against the generated TypeScript. CI also runs the upstream A2UI corpus,
  generated-TS freshness, the chart guard and preset fixtures gact-tui shares,
  legacy-record parity, `vendor_a2ui_spec.py --verify` (which now also covers
  untracked files, LICENSE and NOTICE), and a built-wheel install smoke.

## [0.9.6] - 2026-12-10

Additive. A reader on 0.9.5 or older refuses a Connect card item with `kind: "provider"`.

### Added

- `clio.connect-card.v1` items accept `kind: "provider"` for a model provider sign-in row
  (for example `copilot`), matching the gact-tui renderer, which already draws provider
  rows on the shared Connect card.

## [0.9.5] - 2026-12-10

Description and instruction text only; the schema shape is unchanged from 0.9.3.

### Changed

- `clio.steps.v1` model visual: the field and instruction text now cover a single part
  built feature by feature as well as jointed assemblies, say the mesh can be written as
  OBJ, give each step its own model state, and give the reason for marks.

## [0.9.4] - 2026-12-09

Description and instruction text only; the schema shape is unchanged from 0.9.3.

### Changed

- `clio.steps.v1` guidance: a step's visual is the guide (the model state with the part
  it adds highlighted, or a screenshot marked where to act), and sign-in steps use
  `clio.connect-card.v1`.

## [0.9.3] - 2026-12-09

Additive: every 0.9.2 surface still validates. A reader on 0.9.2 refuses a surface that
uses these, so ship a writer only behind readers that pin 0.9.3.

### Added

- `clio.steps.v1` `GuideStep`: optional `visual` (either `GuideStepModelVisual` with
  `kind: "model"`, `meshUri`, optional `format`, `highlight`, `camera`, `assemble`, or
  `GuideStepImageVisual` with `kind: "image"`, `uri`, optional `marks` of `point`/`box`/
  `arrow` in 0..1 coordinates) and optional `actor` (`"person" | "agent"`), turning
  `clio.steps.v1` into a visual step-by-step guide alongside existing optional scaling
  and ingredients.

## [0.9.2] - 2026-12-09

Additive: every 0.9.1 surface still validates. A reader on 0.9.1 refuses a surface that
uses these, so ship a writer only behind readers that pin 0.9.2.

### Added

- `clio.compare.v1`: interactive before/after image comparison (`before`, `after`,
  optional `beforeLabel`, `afterLabel`, `title`, `caption`, `initialPosition`,
  `orientation`) with a draggable split divider and keyboard slider.
- `clio.connect-card.v1`: Connect card (`items` of `ConnectCardItem` with `id`, optional
  `kind`, `name`, `description`, `connected`; optional `title`) listing remote MCP
  servers or storage sources with app icons, Connected status, and Connect or Use buttons.

## [0.9.1] - 2026-12-08

Additive: every 0.9.0 surface still validates. A reader on 0.9.0 refuses a surface that
uses these, so ship a writer only behind readers that pin 0.9.1.

### Added

- `clio.picker.v1` `variant: "table"`: the items as rows under `columns` (`{id, title,
  filter}`, up to 8), each item's `cells` keyed by column id, sortable by heading, with
  a filter per column that asks for one. `columns` go with the table variant only.
- `clio.picker.v1` `groups` (`{title, note, collapsed}`, up to 8): group heading order,
  a note under a heading, and a group that starts closed until a search or filter
  matches in it.
- `TextField` `enabled` (a `DynamicBoolean`): shaded and not editable while false.
- `includes` function: true when `value` equals `item`, or is a list holding it, so a
  field can switch on with another choice.

## [0.9.0] - 2026-12-08

New workspace components (choice table, dialog, picker), a literal mesh camera, and a
tighter `clio-workspace` catalog: a model-written surface can no longer answer a
permission, run a regex, link out of a chart, or claim another author. A consumer that
validates surfaces against the catalog schema alone must also run the chart guard
(`check_chart_spec`) on every message; clio-agent does from iowarp/clio-agent#2398.

### Added

- `clio.choice-table.v1`: rows that each pick one option per column, with an icon,
  description and tone on each option, a defaults row, a row menu and Add. Rows are
  inline or bound to the data model; a pick fires `onChoose` with `{row, column, value}`.
  A row's `options` maps a column id to the option values that row offers (every
  option of the column when absent).
- `clio.dialog.v1`: a modal opened from a trigger in the page or by its `open` binding,
  with one body or tabs, a step rail, a status line, and a footer of Test, Cancel and
  confirm. Closing it fires `onClose`. `width` is `narrow`, `default` or `wide` (for a
  dialog that walks through steps and lists).
- `clio.picker.v1`: a searchable list, or a compact select, of items with a title,
  subtitle, chips and a group. A pick writes the `value` binding and fires `onPick`.

### Changed

- `clio.mesh-viewport.v1`'s `camera` is a literal `MeshCamera` (`position`, `target`,
  `up`, `fov`, `zoom`) or a data-model binding, like the map's camera. It was a bare
  dynamic value, so a literal camera was refused and the agent could not aim the view.
- The `clio-workspace` sidecar routes `approval.respond` to the agent, not the
  permission lane. A surface is written by the model, so a control on it no longer
  answers a pending permission; CLIO's own permission card does that. The producer
  instructions no longer describe a `permission_id`-bound approval card, and tell the
  model never to put a `permission_id` or an `allow_*` decision in a surface.
- `CatalogSidecar` refuses a non-`builtin` catalog that routes an event to the
  `permission`, `run` or `client` lane.
- The `clio-workspace` catalog no longer carries the chart spec's recursive rules
  (`$defs/SpecNoForbiddenKeys`, `SpecDataNamedSource`, `SpecNoBindElement`). They
  cost about 80 ?s per byte of spec in `jsonschema`: four 62 KB specs in one message
  took 39 s of CPU here. `check_chart_spec` enforces the same rules iteratively in
  milliseconds, and consumers must run it on every message (clio-agent does from
  iowarp/clio-agent#2398). The schema keeps the top-level key allowlist. The
  `reject-spec-data-url` component case is now refused by the guard alone
  (`jsonSchemaValid: true`).
- The chart guard forbids `href` with `url` and `usermeta`, at any depth of a
  `clio.chart.v1` spec (`FORBIDDEN_KEYS`, `guard_rules.json`). A spec names no link,
  as it names no URL. Two shared guard cases cover a mark's and an encoding's `href`.
- A GeoJSON `GeometryCollection` in a chart cell holds only non-collection geometries
  (RFC 7946 ?3.1.8), in both the pydantic models and the catalog
  (`$defs/GeoJsonSimpleGeometry`). Deep nesting had exhausted the JSON Schema
  validator's stack (`RecursionError`) instead of failing validation.
- The `clio-workspace` catalog's `theme` takes only `primaryColor`. A surface is
  written by the model; `agentDisplayName` let it name another author, and `iconUrl`
  took a URL of any scheme.
- The committed schemas are canonical under pydantic 2.14.4
  (`LOCKED_PYDANTIC_VERSION`, was 2.13.4). Regenerating under it gives the same
  bytes, so no shipped schema changed because of it.
- The TypeScript generator (`tools/ts-gen`) uses json-schema-to-typescript 16.0.0.
  Three spots in `_models.ts` print differently but mean the same types:
  `JsonValue` is `unknown` instead of `unknown | undefined`, and the value types of
  `Components` and `Theme` lose a redundant pair of parentheses. A consumer that
  regenerates TypeScript with this generator will see that diff once.

### Removed

- The `clio-workspace` catalog no longer offers the Basic `regex` function or
  `TextField.validationRegexp`. A surface is written by the model, and the renderer
  ran its pattern when the component mounted, so one catastrophic pattern
  (`^(a+)+$`) froze the page, and again on every replay. `required`, `length`,
  `numeric` and `email` still cover form checks. The protocol models are unchanged.

### Fixed

- The workspace catalog types a `Tabs` tab's `child` (`$defs/TabDefinition.child`) as
  `common_types.json#/$defs/ComponentId` instead of a plain string, so the schema says it
  refers to a component. On the wire it is still a string id.

## [0.8.0] - 2026-11-19

The stable release of the 0.8.0 betas.

### Added

- `clio.mcp-app.v1`: an MCP App view in a surface, opened by the call it names
  (`server`, `tool`, `arguments`), with `state` channels that tie keys the view
  reports to data-model paths and, optionally, to the tool that sets each one.

### Fixed

- A description on a non-string component property (for example `Tabs.activeTab`)
  now reaches the rendered catalog instead of being dropped.

## [0.7.0] - 2026-11-13

The stable release of 0.7.0b1, with no schema changes since the beta.

## [0.7.0b1] - 2026-11-11

### Added

- The `stream` artifact kind and the `clio-core` custody: an artifact whose content lives
  in clio-core as typed entries (its latest entry or a window), not as file bytes.
- A named artifact at its latest version, `artifact://<workspace>/<name>@latest`, as a
  live data source for charts, maps and tables.
- The `resource` message block: a workspace resource attached to a message, with
  how it was delivered to the agent (#6).
- The `context_reference` message block: a workspace file, artifact, session,
  agent run, evidence source, context frame, diff or plan the message points at.
- `metadata` on `notice` blocks: the answer hook that added the notice and the
  answer part its revision replaces.
- `metadata` on `injection` blocks: for a compaction's record, the messages it
  summarized and kept and the system prompt in force.

The message blocks describe what clio-agent already sends; `MessageBlock` now has 17
types.

## [0.6.0] - 2026-10-28

### Added

- Study-backed A2UI data sources and selection-bound viewer files.
- View-opening actions, workflow node actions and bindable selected nodes.
- Viewer height and initial table-page-size hints.

### Fixed

- Escape dotted column names in Vega-Lite preset fields.
- Resolve the selection named by an open-view action by its key.

This stable release includes the shared record and A2UI contracts from the
0.6.0 previews. The package and exported Python version both identify 0.6.0.
