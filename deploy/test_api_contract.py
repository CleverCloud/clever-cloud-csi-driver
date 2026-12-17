#!/usr/bin/env python3
"""Validate the proposed backend contract and its positive/negative schema fixtures."""
import argparse
import json
from pathlib import Path
import sys

import yaml
from jsonschema import Draft202012Validator, FormatChecker, ValidationError, validators
from openapi_spec_validator import validate
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

BASE = "urn:clever-csi:openapi-validation"

def utf8_bounds(validator, maximum, instance, schema):
    if isinstance(instance, str) and len(instance.encode("utf-8")) > maximum:
        yield ValidationError(f"UTF-8 length exceeds documented x-maxUtf8Bytes={maximum}")

def serialized_bounds(validator, maximum, instance, schema):
    serialized = json.dumps(instance, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(serialized) > maximum:
        yield ValidationError(f"Serialized JSON exceeds documented x-maxSerializedBytes={maximum}")

ContractValidator = validators.extend(Draft202012Validator, {
    "x-maxUtf8Bytes": utf8_bounds,
    "x-maxSerializedBytes": serialized_bounds,
})


class UniqueLoader(yaml.SafeLoader):
    pass

def unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise yaml.constructor.ConstructorError("mapping", node.start_mark,
                f"duplicate YAML key {key!r}", key_node.start_mark)
        result[key] = loader.construct_object(value_node, deep=deep)
    return result

UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)

def main():
    parser = argparse.ArgumentParser()
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("document", type=Path, nargs="?", default=root / "docs/backend-openapi.yaml")
    parser.add_argument("--cases", type=Path, default=root / "deploy/fixtures/backend-contract.json",
        help="JSON array: {label, schema, valid, value}")
    args = parser.parse_args()
    document = yaml.load(args.document.read_text(), Loader=UniqueLoader)
    assert document.get("openapi", "").startswith("3.1."), "OpenAPI 3.1 required"
    validate(document)
    registry = Registry().with_resource(BASE, Resource(document, DRAFT202012))
    schemas = document.get("components", {}).get("schemas", {})
    for name, schema in schemas.items():
        Draft202012Validator.check_schema(schema)
    operations = []
    for path, item in document.get("paths", {}).items():
        for method, operation in item.items():
            if method in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}:
                operations.append((method, path, operation.get("operationId")))
    ids = [operation_id for _, _, operation_id in operations]
    assert all(ids), "every operation must have operationId"
    assert len(ids) == len(set(ids)), "operationIds must be unique"
    catalogue = document["x-csi-error-codes"]
    published = schemas["ApiErrorBody"]
    assert published["required"] == ["code", "context", "error", "requestId"], "ApiErrorBody members"
    assert published["properties"]["context"] == {"description": published["properties"]["context"]["description"], "type": "object"}, \
        "ApiErrorBody.context is an open object whose members the code fixes"
    context_schemas = {kind: f"KubernetesCsi{kind}Context" for kind in ("Empty", "Field", "Resource", "Operation")}
    assert all(name in schemas for name in context_schemas.values()), "context schemas missing"
    enum = set(schemas["KubernetesCsiErrorCode"]["enum"])
    assert enum == set(catalogue), "KubernetesCsiErrorCode must list exactly the catalogue codes"
    for code, entry in catalogue.items():
        segments = code.split(".")
        assert segments[0] == "clever" and (segments[1] == "core" and len(segments) == 3
            or segments[1:3] == ["kubernetes", "csi"] and len(segments) == 4), f"{code}: not clever.core.<x> or clever.kubernetes.csi.<reason>"
        context_type = entry["contextType"]
        assert context_type in context_schemas, f"{code}: contextType {context_type} names no context schema"
        if segments[1] == "core" and code != "clever.core.not-found":
            assert context_type == "Empty", f"{code}: a generic clever.core code carries {{}}"
        if code == "clever.core.not-found":
            assert context_type == "Resource" and entry.get("kinds"), "clever.core.not-found maps by kind"
            for kind, mapping in entry["kinds"].items():
                assert mapping.get("csiCode"), f"{code} {kind}: csiCode missing"
        example = entry.get("contextExample")
        if example is not None:
            validator = ContractValidator({"$ref": f"{BASE}#/components/schemas/{context_schemas[context_type]}"}, registry=registry)
            assert not list(validator.iter_errors(example)), f"{code}: contextExample does not match {context_schemas[context_type]}"
    for path, item in document["paths"].items():
        for method, operation in item.items():
            if method not in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}:
                continue
            for code in operation.get("x-csi-error-codes", []):
                assert code in catalogue, f"{method} {path}: unknown code {code}"
                status = str(catalogue[code]["httpStatus"])
                assert status in operation["responses"], f"{method} {path}: no response for {code} ({status})"
    failures = []
    cases = json.loads(args.cases.read_text()) if args.cases else []
    for case in cases:
        name = case["schema"]
        if name not in schemas:
            failures.append(f"{case['label']}: schema {name} missing")
            continue
        validator = ContractValidator({"$ref": f"{BASE}#/components/schemas/{name}"},
            registry=registry, format_checker=FormatChecker())
        errors = list(validator.iter_errors(case["value"]))
        actual = not errors
        if actual != case["valid"]:
            reason = "; ".join(f"{'/'.join(map(str, error.path))}: {error.message}" for error in errors[:3])
            failures.append(f"{case['label']}: expected valid={case['valid']}, got {actual}; {reason}")
    print(f"OpenAPI 3.1 valid; {len(schemas)} schemas, {len(operations)} unique operations; {len(cases)-len(failures)}/{len(cases)} fixture cases passed")
    for failure in failures:
        print(f"FAIL: {failure}")
    if failures:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
