"""The vendored upstream A2UI 0.9.1 corpus, run through this repo's validators.

Reproduces ``tests/a2ui_corpus/v0_9_1/run_tests.py`` semantics on top of
``jsonschema`` + ``referencing`` instead of shelling out to ``ajv``:

- ``*.json`` suites: each has a ``schema`` (one of the upstream target schemas)
  and a list of ``tests``, each with ``data`` and an expected ``valid`` flag
  (defaulting to ``True``, matching the upstream runner).
- ``contact_form_example.jsonl``: every line is one ``server_to_client.json``
  message, all expected valid.
- ``examples/*.json``: each has a ``messages`` array, every message expected
  valid against ``server_to_client.json``.

All of the above validate against the vendored Basic catalog, exactly like
upstream's ``setup_catalog_alias``. CLIO's own payloads are in
``tests/test_contract.py``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from clio_schemas.a2ui.validation import message_validator
from clio_schemas.export import package_schema_dir

REPO_ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = REPO_ROOT / "tests" / "a2ui_corpus" / "v0_9_1"

BASIC_CATALOG: dict[str, Any] = json.loads(
    (package_schema_dir() / "a2ui" / "v0_9_1" / "catalogs" / "basic" / "catalog.json").read_text(
        encoding="utf-8"
    )
)

# Suite files: every tests/a2ui_corpus/v0_9_1/*.json that carries a "schema" +
# "tests" pair (excludes SOURCE.json, README.md, run_tests.py, contact_form_example_test.json
# uses the same shape too and IS included).
_CASE_SUITE_FILES = sorted(
    path for path in CORPUS_ROOT.glob("*.json") if path.name != "SOURCE.json"
)


def _iter_case_params() -> list[Any]:
    params = []
    for path in _CASE_SUITE_FILES:
        suite = json.loads(path.read_text(encoding="utf-8"))
        schema_name = suite["schema"]
        for index, case in enumerate(suite["tests"]):
            description = case.get("description", f"case_{index}")
            params.append(
                pytest.param(
                    schema_name,
                    case["data"],
                    case.get("valid", True),
                    id=f"{path.stem}::{index}::{description}",
                )
            )
    return params


CASE_PARAMS = _iter_case_params()


@pytest.mark.parametrize(("schema_name", "data", "expect_valid"), CASE_PARAMS)
def test_corpus_case(schema_name: str, data: Any, expect_valid: bool) -> None:  # noqa: FBT001
    """Every vendored ``cases/*.json`` test validates as the upstream suite expects."""

    validator = message_validator(schema_name, catalog=BASIC_CATALOG)
    assert validator.is_valid(data) == expect_valid


def _read_jsonl_messages(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


JSONL_MESSAGES = _read_jsonl_messages(CORPUS_ROOT / "contact_form_example.jsonl")


@pytest.mark.parametrize(
    "message", JSONL_MESSAGES, ids=[f"line_{i}" for i in range(len(JSONL_MESSAGES))]
)
def test_contact_form_jsonl_line_is_valid(message: dict[str, Any]) -> None:
    """Every line of the vendored contact-form JSONL example validates."""

    validator = message_validator("server_to_client.json", catalog=BASIC_CATALOG)
    validator.validate(message)


EXAMPLE_FILES = sorted((CORPUS_ROOT / "examples").glob("*.json"))


@pytest.mark.parametrize("example_path", EXAMPLE_FILES, ids=lambda p: p.name)
def test_example_messages_validate_against_basic_catalog(example_path: Path) -> None:
    """Every vendored gallery example validates against the Basic catalog."""

    payload = json.loads(example_path.read_text(encoding="utf-8"))
    validator = message_validator("server_to_client.json", catalog=BASIC_CATALOG)
    for message in payload["messages"]:
        validator.validate(message)


def test_server_to_client_requires_a_catalog() -> None:
    """A validator that cannot resolve catalog.json must raise, never skip."""

    with pytest.raises(ValueError, match="catalog"):
        message_validator("server_to_client.json")
