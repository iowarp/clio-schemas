"""The payloads clio-agent, gact-tui and clio-relay exchange, read and written both ways.

The corpus ships as package data (``clio_schemas/schemas/contract/*.json``) so
the consumers can run the same rows. Each row is ``{id, source, valid,
[modelOnly|catalogOnly], payload}``. ``source`` names where the payload came
from: a live CLIO run (``rig:<session>``), a fixture committed in a consumer
repo (``<repo>:<path>``), or ``reconstructed`` when it was written by hand.

Row semantics, checked against the pydantic model AND the JSON Schema side
(the committed export, the vendored A2UI wire schema, or the workspace
catalog):

- ``valid: true``: both sides accept. The model's write
  (``model_dump(mode="json", by_alias=True)``) is accepted by the same schema
  side and reads back to an equal model.
- ``valid: false``: both sides reject.
- ``modelOnly: <rule>``: the schema accepts and the model rejects with an
  error matching ``<rule>`` (a cross-field rule JSON Schema cannot express).
- ``catalogOnly: <rule>``: the model accepts and the schema side rejects
  (e.g. ``redos``: the catalog drops regex validation the model allows).

Python-only records (``tests/contract/``) cover persisted payloads that never
reach TypeScript: transform and artifact events captured from a live run, and
policy envelopes that an older release wrote onto managed computers.
"""

from __future__ import annotations

import json
import re
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ValidationError

from clio_schemas.a2ui.catalog_export import (
    BASIC_RELDIR,
    WORKSPACE_RELDIR,
    render_workspace_catalog,
)
from clio_schemas.a2ui.mermaid_authoring import MERMAID_AUTHORING
from clio_schemas.a2ui.sidecar import CatalogSidecar, render_narration
from clio_schemas.a2ui.v0_9_1.bounded_components import COMPONENT_MODELS
from clio_schemas.a2ui.validation import catalog_validators, message_validator
from clio_schemas.export import package_schema_dir, schema_filename
from clio_schemas.models import (
    EXPORTED_MODELS,
    A2UIClientCapabilities,
    A2UIClientMessage,
    A2UIServerMessage,
    ArtifactVersion,
    CatalogFile,
    PolicyEnvelope,
    TransformRecord,
)

Row = dict[str, Any]

CONTRACT_FILES = (
    "server_to_client.json",
    "client_to_server.json",
    "client_capabilities.json",
    "catalog_sidecars.json",
    "components.json",
    "records.json",
)
PYTHON_ONLY = Path(__file__).parent / "contract"

WORKSPACE_CATALOG = render_workspace_catalog()
CATALOG_VALIDATORS = catalog_validators(WORKSPACE_CATALOG)
COMPONENT_MODEL: dict[str, type[BaseModel]] = {
    model.model_fields["component"].default: model for model in COMPONENT_MODELS
}
MODELS_BY_NAME: dict[str, type[BaseModel]] = {model.__name__: model for model in EXPORTED_MODELS}

SERVER_WIRE = message_validator("server_to_client.json", catalog=WORKSPACE_CATALOG)
CLIENT_WIRE = message_validator("client_to_server.json")
CAPABILITIES_WIRE = message_validator("client_capabilities.json")


def _load(name: str) -> list[Row]:
    resource = files("clio_schemas") / "schemas" / "contract" / name
    return json.loads(resource.read_text(encoding="utf-8"))["rows"]


def _params(rows: list[Row]) -> list[Any]:
    return [pytest.param(row, id=row["id"]) for row in rows]


def _committed(model: type[BaseModel]) -> Draft202012Validator:
    path = package_schema_dir() / schema_filename(model)
    return Draft202012Validator(
        json.loads(path.read_text(encoding="utf-8")), format_checker=FormatChecker()
    )


def _schema_errors(validators: list[Draft202012Validator], payload: Any) -> list[str]:
    return [error.message for v in validators for error in v.iter_errors(payload)]


def _model_errors(model: type[BaseModel], payload: Any) -> list[str]:
    try:
        model.model_validate(payload)
    except ValidationError as error:
        return [str(error)]
    return []


def _component_errors(component: Any) -> list[str]:
    """Model-side errors for one component; a name outside the catalog is one."""

    name = component.get("component") if isinstance(component, dict) else None
    model = COMPONENT_MODEL.get(name) if isinstance(name, str) else None
    if model is not None:
        return _model_errors(model, component)
    if name not in WORKSPACE_CATALOG["components"]:
        return [f"component {name!r} is not in the workspace catalog"]
    return []


def _component_schema_errors(component: Any) -> list[str]:
    name = component.get("component") if isinstance(component, dict) else None
    validator = CATALOG_VALIDATORS.get(name) if isinstance(name, str) else None
    if validator is None:
        return [f"component {name!r} is not in the workspace catalog"]
    return _schema_errors([validator], component)


def _assert_row(row: Row, schema_errors: list[str], model_errors: list[str]) -> None:
    rid = row["id"]
    if row["valid"]:
        assert not schema_errors, f"{rid}: the schema side rejects a valid payload: {schema_errors}"
        assert not model_errors, f"{rid}: the model rejects a valid payload: {model_errors}"
    elif "modelOnly" in row:
        assert not schema_errors, (
            f"{rid}: the schema side now rejects this payload too; drop modelOnly: {schema_errors}"
        )
        assert model_errors, f"{rid}: the model accepts a payload it must reject"
        assert any(re.search(row["modelOnly"], e) for e in model_errors), (
            f"{rid}: the model rejects for another reason than {row['modelOnly']!r}: {model_errors}"
        )
    elif "catalogOnly" in row:
        assert not model_errors, f"{rid}: the model now rejects too; drop catalogOnly"
        assert schema_errors, f"{rid}: the schema side accepts a payload it must reject"
    else:
        assert schema_errors, f"{rid}: the schema side accepts an invalid payload"
        assert model_errors, f"{rid}: the model accepts an invalid payload"


def _assert_writes_back(
    model: type[BaseModel], payload: Any, validators: list[Draft202012Validator]
) -> dict[str, Any]:
    """The model's own write passes the schema side and reads back to an equal model."""

    parsed = model.model_validate(payload)
    written = parsed.model_dump(mode="json", by_alias=True)
    errors = _schema_errors([_committed(model), *validators], written)
    assert not errors, f"{model.__name__} writes a payload its schema rejects: {errors}"
    assert model.model_validate_json(json.dumps(written)) == parsed
    return written


# --------------------------------------------------------------------------- #
# Corpus shape
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", CONTRACT_FILES)
def test_corpus_ships_as_package_data_with_sourced_unique_rows(name: str) -> None:
    rows = _load(name)
    ids = [row["id"] for row in rows]
    assert rows and len(ids) == len(set(ids))
    for row in rows:
        assert row["source"] and isinstance(row["valid"], bool)
        assert not ({"modelOnly", "catalogOnly"} <= set(row))
        assert row["valid"] is False or not ({"modelOnly", "catalogOnly"} & set(row))


def test_every_exported_model_has_a_valid_contract_row() -> None:
    covered = {row["model"] for row in _load("records.json") if row["valid"]}
    covered |= {"A2UIServerMessage", "A2UIClientMessage", "A2UIClientCapabilities"}
    covered |= {"CatalogSidecar", "CatalogFile"}
    assert covered == set(MODELS_BY_NAME), set(MODELS_BY_NAME) ^ covered


# --------------------------------------------------------------------------- #
# agent -> tui: A2UI server messages and their components
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("row", _params(_load("server_to_client.json")))
def test_server_message(row: Row) -> None:
    payload = row["payload"]
    model_errors = _model_errors(A2UIServerMessage, payload)
    if not model_errors and isinstance(payload.get("updateComponents"), dict):
        for component in payload["updateComponents"].get("components", []):
            model_errors += _component_errors(component)
    _assert_row(row, _schema_errors([SERVER_WIRE], payload), model_errors)
    if row["valid"]:
        _assert_writes_back(A2UIServerMessage, payload, [SERVER_WIRE])


@pytest.mark.parametrize("row", _params(_load("components.json")))
def test_component(row: Row) -> None:
    payload = row["payload"]
    _assert_row(row, _component_schema_errors(payload), _component_errors(payload))
    model = COMPONENT_MODEL.get(payload["component"])
    if row["valid"] and model is not None:
        written = model.model_validate(payload).model_dump(mode="json", by_alias=True)
        errors = _component_schema_errors(written)
        assert not errors, f"{model.__name__} writes a component the catalog rejects: {errors}"
        assert model.model_validate_json(json.dumps(written)) == model.model_validate(payload)


# --------------------------------------------------------------------------- #
# tui -> agent: client messages and capabilities
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("row", _params(_load("client_to_server.json")))
def test_client_message(row: Row) -> None:
    payload = row["payload"]
    schema_errors = _schema_errors([CLIENT_WIRE], payload)
    _assert_row(row, schema_errors, _model_errors(A2UIClientMessage, payload))
    if row["valid"]:
        _assert_writes_back(A2UIClientMessage, payload, [CLIENT_WIRE])


@pytest.mark.parametrize("row", _params(_load("client_capabilities.json")))
def test_client_capabilities(row: Row) -> None:
    payload = row["payload"]
    validators = [CAPABILITIES_WIRE, _committed(A2UIClientCapabilities)]
    _assert_row(
        row, _schema_errors(validators, payload), _model_errors(A2UIClientCapabilities, payload)
    )
    if row["valid"]:
        _assert_writes_back(A2UIClientCapabilities, payload, [CAPABILITIES_WIRE])


# --------------------------------------------------------------------------- #
# Catalog files and sidecars (packaging that agent, tui and relay all read)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("row", _params(_load("catalog_sidecars.json")))
def test_catalog_sidecar(row: Row) -> None:
    payload = row["payload"]
    schema_errors = _schema_errors([_committed(CatalogSidecar)], payload)
    _assert_row(row, schema_errors, _model_errors(CatalogSidecar, payload))
    if row["valid"]:
        _assert_writes_back(CatalogSidecar, payload, [])


@pytest.mark.parametrize("reldir", [WORKSPACE_RELDIR, BASIC_RELDIR])
def test_shipped_sidecar_reads_and_writes_back(reldir: str) -> None:
    path = package_schema_dir() / reldir / "catalog.clio.json"
    _assert_writes_back(CatalogSidecar, json.loads(path.read_text(encoding="utf-8")), [])


@pytest.mark.parametrize(
    "relpath", [f"{WORKSPACE_RELDIR}/catalog.json", "a2ui/v0_9_1/catalogs/basic/catalog.json"]
)
def test_shipped_catalog_file_reads_and_writes_back(relpath: str) -> None:
    catalog = json.loads((package_schema_dir() / relpath).read_text(encoding="utf-8"))
    assert not _schema_errors([_committed(CatalogFile)], catalog)
    assert not _model_errors(CatalogFile, catalog)
    _assert_writes_back(CatalogFile, catalog, [])


def test_narration_renders_resolved_context() -> None:
    """The dispatcher's narration: lists as compact JSON, unknown placeholders literal."""

    sidecar = CatalogSidecar.model_validate(
        {
            "catalogId": "https://example.test/catalog",
            "protocolVersion": "0.9.1",
            "trust": {"source": "builtin"},
            "events": {"pick": {"narration": "Picked {ids} at {where}"}},
        }
    )
    rendered = render_narration(sidecar.events["pick"], {"ids": ["MTA1", "PKRD"]})
    assert rendered == 'Picked ["MTA1","PKRD"] at {where}'


@pytest.mark.parametrize("family", MERMAID_AUTHORING["families"], ids=lambda f: f["family"])
def test_each_mermaid_recipe_is_an_ordinary_source_payload(family: dict[str, Any]) -> None:
    CATALOG_VALIDATORS["clio.mermaid.v1"].validate(
        {"id": "diagram", "component": "clio.mermaid.v1", "source": family["example"]}
    )


# --------------------------------------------------------------------------- #
# Records: message blocks, model facts, sources, knowledge, provenance
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("row", _params(_load("records.json")))
def test_record(row: Row) -> None:
    model = MODELS_BY_NAME[row["model"]]
    payload = row["payload"]
    _assert_row(row, _schema_errors([_committed(model)], payload), _model_errors(model, payload))
    if row["valid"]:
        _assert_writes_back(model, payload, [])


# --------------------------------------------------------------------------- #
# Python-only persisted records
# --------------------------------------------------------------------------- #
def _python_only(name: str) -> list[Row]:
    return json.loads((PYTHON_ONLY / name).read_text(encoding="utf-8"))["rows"]


@pytest.mark.parametrize("row", _params(_python_only("transform_records.json")))
def test_transform_event_reads_and_writes_back_unchanged(row: Row) -> None:
    payload = row["payload"]
    record = TransformRecord.model_validate(payload)
    assert record.to_payload() == payload
    provenance = record.to_relay_provenance()
    assert provenance["activity_id"] == payload["call_id"]
    assert provenance["instrument"] == payload["instrument"]
    assert provenance["environment"] == payload["environment"]
    assert len(provenance["used_evidence"]) == len(payload["used"])


@pytest.mark.parametrize("row", _params(_python_only("artifact_events.json")))
def test_artifact_event_reads_into_an_artifact_version(row: Row) -> None:
    payload = row["payload"]
    version = ArtifactVersion.model_validate(payload)
    written = version.model_dump(mode="json")
    kept = set(ArtifactVersion.model_fields) - {"evidence", "producer", "created_at"}
    for key in sorted(kept & set(payload)):
        assert written[key] == payload[key], key
    assert version.evidence.evidence_class.value == payload["evidence"]["evidence_class"]
    # Envelope keys of the event (name, event_id, ...) are tolerated, not stored.
    assert set(version.model_dump()) <= set(ArtifactVersion.model_fields)
    assert version.to_artifact_ref()["metadata"] == {
        "kind": payload["kind"],
        "version": payload["version"],
        "custody": payload["custody"],
        "mechanism": payload["mechanism"],
        "evidence_class": payload["evidence"]["evidence_class"],
    }


@pytest.mark.parametrize("row", _params(_python_only("policy_envelopes.json")))
def test_deployed_policy_envelope_still_loads(row: Row) -> None:
    payload = row["payload"]
    written = PolicyEnvelope.model_validate(payload).model_dump(mode="json")
    assert written == {**_in_shape_of(written, payload), "source": row["reads_as"]}


def _in_shape_of(shape: Any, value: Any) -> Any:
    """``value`` with the keys ``shape`` has, at every level: the settings that still exist."""
    if not isinstance(shape, dict):
        return value
    return {key: _in_shape_of(inner, value[key]) for key, inner in shape.items()}
