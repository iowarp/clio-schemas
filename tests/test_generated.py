"""Generated artifacts stay fresh and well-formed.

``export --verify`` (a CI step) proves the committed schemas are exactly what
the models render, with their hashes. This file covers what it does not:

- the TypeScript module graph generated from the committed schemas matches the
  committed golden directory (file set and bytes), and declares each type once;
- every committed schema is valid against its metaschema;
- each schema's ``additionalProperties`` agrees with its model's ``extra``.

The TypeScript test needs Node.js and ``tools/ts-gen/node_modules``
(``cd tools/ts-gen && npm ci``). It fails, never skips, when they are missing.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, validators

from clio_schemas.constants import AGGREGATE_FILENAME
from clio_schemas.export import package_schema_dir, read_committed, schema_filename
from clio_schemas.models import EXPORTED_MODELS

REPO_ROOT = Path(__file__).resolve().parents[1]
TS_GEN_DIR = REPO_ROOT / "tools" / "ts-gen"
GENERATOR = TS_GEN_DIR / "schemas-to-ts.mjs"
GOLDEN_DIR = REPO_ROOT / "tests" / "golden"

#: The committed A2UI catalog that is a JSON Schema (the ``*.clio.json``
#: sidecars and the chart presets/fixtures are data, not schemas).
SCHEMA_FILES: tuple[str, ...] = (
    *sorted(schema_filename(model) for model in EXPORTED_MODELS),
    AGGREGATE_FILENAME,
    "a2ui/catalogs/clio-workspace/v1/catalog.json",
)


def test_generated_typescript_matches_the_golden_directory(tmp_path: Path) -> None:
    """Generate the TS graph from the committed schemas: same files, same bytes, no dupes."""

    schema_dir = tmp_path / "schemas"
    ts_dir = tmp_path / "generated-ts"
    schema_dir.mkdir()
    for name, content in read_committed().items():
        if "/" not in name:  # the catalog tree is not a model export
            (schema_dir / name).write_text(content, encoding="utf-8")
    result = subprocess.run(
        ["node", str(GENERATOR), "--in", str(schema_dir), "--out", str(ts_dir)],
        cwd=str(TS_GEN_DIR),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"TS generation failed:\n{result.stderr}"

    generated = {p.name for p in ts_dir.glob("*.ts")}
    golden = {p.name for p in GOLDEN_DIR.glob("*.ts")}
    assert generated == golden, (
        f"file-set drift: extra={generated - golden}, missing={golden - generated}"
    )
    for name in sorted(golden):
        generated_text = (ts_dir / name).read_text(encoding="utf-8")
        assert generated_text == (GOLDEN_DIR / name).read_text(encoding="utf-8"), (
            f"generated {name} drifted from the committed golden. If intended, regenerate: "
            "`node tools/ts-gen/schemas-to-ts.mjs "
            "--in src/clio_schemas/schemas --out tests/golden`."
        )

    decl = re.compile(r"^export (?:interface|type|enum|class) (\w+)", re.MULTILINE)
    counts: dict[str, int] = {}
    for path in ts_dir.glob("*.ts"):
        for name in decl.findall(path.read_text(encoding="utf-8")):
            counts[name] = counts.get(name, 0) + 1
    assert not {name: n for name, n in counts.items() if n > 1}


def test_committed_schemas_are_valid_against_their_metaschema() -> None:
    for name in SCHEMA_FILES:
        schema: dict[str, Any] = json.loads(
            (package_schema_dir() / name).read_text(encoding="utf-8")
        )
        validator_cls = validators.validator_for(schema, default=Draft202012Validator)
        assert validator_cls is Draft202012Validator, (
            f"{name} declares {schema.get('$schema')!r}; expected JSON Schema 2020-12"
        )
        validator_cls.check_schema(schema)


def test_schema_is_closed_exactly_when_the_model_forbids_extras() -> None:
    for model in EXPORTED_MODELS:
        additional = model.model_json_schema().get("additionalProperties")
        if model.model_config.get("extra") == "forbid":
            assert additional is False, f"{model.__name__} is extra='forbid' but schema is open"
        else:
            assert additional is not False, f"{model.__name__} tolerates extras but schema closes"
