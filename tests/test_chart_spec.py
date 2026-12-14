"""The ``clio.chart.v1`` spec guard, preset renderer, and shared fixtures.

The fixtures under ``a2ui/chart/fixtures/`` (shipped package data, covered by
``HASHES.json`` — issue #1549 G4) are shared with gact-tui's TypeScript
mirror of :mod:`clio_schemas.a2ui.chart_spec`, so both sides run the same
cases:

- ``guard_cases.json``: specs with the expected guard verdict and error codes;
- ``preset_cases.json``: preset fields with the expected rendered spec, plus
  field sets that must be refused;
- ``component_cases.json``: whole ``clio.chart.v1`` payloads;
- ``selection_state_cases.json``: values a bound ``/selection/<key>`` holds.

``preset_cases.json``'s ``expected`` specs are golden output: after an
intentional template change, refresh them with ``render_preset`` and review
the diff.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from clio_schemas.a2ui.catalog_export import render_workspace_catalog
from clio_schemas.a2ui.chart_spec import (
    CHART_SPEC_RULES,
    PRESET_NAMES,
    ChartSpecError,
    check_chart_spec,
    fixture_path,
    load_preset,
    render_chart_resources,
    render_preset,
    serialized_size,
    validate_chart_spec,
)
from clio_schemas.a2ui.v0_9_1.bounded_components import ChartComponent
from clio_schemas.a2ui.v0_9_1.components import SelectionState
from clio_schemas.a2ui.validation import catalog_validators
from clio_schemas.export import package_schema_dir


def _load(name: str) -> dict[str, Any]:
    return json.loads(fixture_path(name.removesuffix(".json")).read_text(encoding="utf-8"))


GUARD_CASES = _load("guard_cases.json")["cases"]
PRESET_FIXTURE = _load("preset_cases.json")


@pytest.mark.parametrize("case", GUARD_CASES, ids=lambda c: c["name"])
def test_guard_fixture(case: dict[str, Any]) -> None:
    """Each shared guard case gets exactly its expected verdict and error codes."""

    codes = sorted({violation.code for violation in check_chart_spec(case["spec"])})
    assert codes == case.get("codes", [])
    assert (not codes) == case["valid"]
    if case["valid"]:
        assert validate_chart_spec(case["spec"]) is case["spec"]
    else:
        with pytest.raises(ChartSpecError) as excinfo:
            validate_chart_spec(case["spec"])
        assert sorted({v.code for v in excinfo.value.violations}) == codes


def test_guard_fixtures_cover_every_error_code() -> None:
    """Every rule has a shared fixture case — except ``spec_invalid_encoding``.

    A lone UTF-16 surrogate is the only way to trigger it, and a lone
    surrogate cannot itself be committed as UTF-8 package data (writing it
    into this very fixture file breaks ``HASHES.json``'s own hashing step —
    the identical failure mode this rule exists to catch). It gets dedicated,
    in-memory-only coverage instead: see
    ``test_lone_surrogate_is_a_typed_violation_not_a_raw_exception`` below.
    """

    covered = {code for case in GUARD_CASES for code in case.get("codes", [])}
    assert covered == set(CHART_SPEC_RULES["errorCodes"]) - {"spec_invalid_encoding"}


def test_lone_surrogate_is_a_typed_violation_not_a_raw_exception() -> None:
    spec = {"mark": "point", "description": "\ud800"}
    with pytest.raises(ChartSpecError) as excinfo:
        serialized_size(spec)
    assert [v.code for v in excinfo.value.violations] == ["spec_invalid_encoding"]
    assert [v.code for v in check_chart_spec(spec)] == ["spec_invalid_encoding"]
    with pytest.raises(ChartSpecError) as excinfo:
        validate_chart_spec(spec)
    assert [v.code for v in excinfo.value.violations] == ["spec_invalid_encoding"]


def test_very_deep_spec_is_refused_without_hitting_the_recursion_limit() -> None:
    spec: dict[str, Any] = {"mark": "point"}
    node = spec
    for _ in range(50_000):
        node["config"] = {}
        node = node["config"]
    assert [v.code for v in check_chart_spec(spec)] == ["spec_too_deep"]


def test_every_preset_is_shipped_and_committed_canonically() -> None:
    resources = render_chart_resources()
    for name in PRESET_NAMES:
        path = f"a2ui/chart/presets/{name}.json"
        committed = (package_schema_dir() / path).read_bytes().decode("utf-8")
        assert resources[path] == committed


# --------------------------------------------------------------------------- #
# Presets
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("case", PRESET_FIXTURE["cases"], ids=lambda c: c["name"])
def test_preset_fixture_renders_expected_spec(case: dict[str, Any]) -> None:
    assert render_preset(case["preset"], case["fields"]) == case["expected"]


@pytest.mark.parametrize("case", PRESET_FIXTURE["errorCases"], ids=lambda c: c["name"])
def test_preset_fixture_error_case_is_refused(case: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        render_preset(case["preset"], case["fields"])


def test_preset_fixtures_cover_every_preset() -> None:
    assert {case["preset"] for case in PRESET_FIXTURE["cases"]} == set(PRESET_NAMES)


def test_load_preset_refuses_unknown_names() -> None:
    with pytest.raises(ValueError, match="unknown chart preset"):
        load_preset("../catalogs/clio-workspace/v1/catalog")


# --------------------------------------------------------------------------- #
# Whole clio.chart.v1 components and SelectionState values
# --------------------------------------------------------------------------- #
COMPONENT_CASES = _load("component_cases.json")["cases"]
SELECTION_STATE_CASES = _load("selection_state_cases.json")["cases"]
WORKSPACE_CATALOG = render_workspace_catalog()
CHART_VALIDATOR = catalog_validators(WORKSPACE_CATALOG)["clio.chart.v1"]


@pytest.mark.parametrize("case", COMPONENT_CASES, ids=lambda c: c["name"])
def test_chart_component_case(case: dict[str, Any]) -> None:
    """The pydantic model decides ``valid``; the catalog's JSON Schema, ``jsonSchemaValid``.

    The cases the JSON Schema alone accepts are the deep spec-guard rules
    (``data.url``, size, view count) that only :mod:`clio_schemas.a2ui.chart_spec`
    can check.
    """

    payload = case["payload"]
    assert CHART_VALIDATOR.is_valid(payload) == case["jsonSchemaValid"]
    if case["valid"]:
        ChartComponent.model_validate(payload)
    else:
        with pytest.raises(ValidationError):
            ChartComponent.model_validate(payload)
    assert case["valid"] <= case["jsonSchemaValid"]


@pytest.mark.parametrize("preset", PRESET_NAMES)
def test_catalog_preset_rules_match_the_templates(preset: str) -> None:
    """Missing any one required field fails both sides; the full set passes both."""

    document = load_preset(preset)
    fields = {name: f"col_{name}" for name in document["requiredFields"]}
    payload = {
        "id": "ch",
        "component": "clio.chart.v1",
        "preset": preset,
        "dataUri": "artifact://artifact_runs01",
        **fields,
    }
    CHART_VALIDATOR.validate(payload)
    ChartComponent.model_validate(payload)
    for name in document["requiredFields"]:
        partial = {k: v for k, v in payload.items() if k != name}
        assert not CHART_VALIDATOR.is_valid(partial)
        with pytest.raises(ValidationError):
            ChartComponent.model_validate(partial)


@pytest.mark.parametrize("case", SELECTION_STATE_CASES, ids=lambda c: c["name"])
def test_selection_state_case(case: dict[str, Any]) -> None:
    """The value at /selection/<key>: pydantic SelectionState and $defs/SelectionState agree."""

    validator = Draft202012Validator(WORKSPACE_CATALOG["$defs"]["SelectionState"])
    assert validator.is_valid(case["value"]) == case["valid"]
    if case["valid"]:
        SelectionState.model_validate(case["value"])
    else:
        with pytest.raises(ValidationError):
            SelectionState.model_validate(case["value"])
