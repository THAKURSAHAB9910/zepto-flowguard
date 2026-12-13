"""Contract ingestion and parsing for JSON Schema, OpenAPI 3.x, and Avro (.avsc)."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Set, Tuple
import yaml

from backend.flowguard.models import ContractFormat, NormalizedContract, NormalizedField

SUPPORTED_CONSTRAINT_KEYS = (
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "pattern",
    "minItems",
    "maxItems",
    "format",
)

ROOT_CONSTRAINT_KEYS = ("not", "allOf", "oneOf", "anyOf")
MAX_RECURSION_DEPTH = 12


class ContractParseError(ValueError):
    """Raised when a contract cannot be parsed or uses an unsupported format."""


def detect_format(raw_text: str, filename: Optional[str] = None, explicit_format: Optional[str] = None) -> ContractFormat:
    """Detect or validate contract format across JSON Schema, OpenAPI 3.x, and Avro."""
    if explicit_format:
        norm = explicit_format.strip().lower()
        if norm in ("avro", "avsc"):
            return ContractFormat.AVRO
        if norm in ("json_schema", "jsonschema"):
            return ContractFormat.JSON_SCHEMA
        if norm in ("openapi", "openapi3", "swagger"):
            return ContractFormat.OPENAPI
        raise ContractParseError(f"Unsupported contract format '{explicit_format}'. Use json_schema, openapi, or avro.")

    if filename and filename.lower().endswith((".avsc", ".avro")):
        return ContractFormat.AVRO

    try:
        parsed = _load_json_or_yaml(raw_text)
    except Exception as exc:
        raise ContractParseError(f"Failed to parse contract text as JSON/YAML: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ContractParseError("Contract root must be a JSON/YAML mapping object.")

    if "openapi" in parsed or "paths" in parsed or ("components" in parsed and "schemas" in parsed.get("components", {})):
        return ContractFormat.OPENAPI
    if parsed.get("type") == "record" and "fields" in parsed:
        return ContractFormat.AVRO
    if "properties" in parsed or "$schema" in parsed or "type" in parsed or "$defs" in parsed or "definitions" in parsed:
        return ContractFormat.JSON_SCHEMA
    raise ContractParseError("Unable to identify contract as JSON Schema, OpenAPI 3.x, or Avro.")


def _load_json_or_yaml(raw_text: str) -> Any:
    stripped = raw_text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return json.loads(raw_text)
    return yaml.safe_load(raw_text)


def _find_line_number(raw_text: str, key: str) -> Optional[int]:
    """Best-effort line locator for a field key in JSON or YAML text."""
    patterns = [f'"{key}"', f"{key}:"]
    for idx, line in enumerate(raw_text.splitlines(), start=1):
        if any(p in line for p in patterns):
            return idx
    return None


def _resolve_ref(ref: str, root_doc: Dict[str, Any]) -> Dict[str, Any]:
    # Support bundled URI-keyed definitions (e.g. AsyncAPI bundled schemas) strictly inside root_doc
    for defs_key in ("$defs", "definitions"):
        defs_map = root_doc.get(defs_key)
        if isinstance(defs_map, dict) and ref in defs_map and isinstance(defs_map[ref], dict):
            return defs_map[ref]
    if not ref.startswith("#/"):
        raise ContractParseError(f"External $ref is blocked for bounded safety: {ref}")
    parts = ref[2:].split("/")
    node: Any = root_doc
    for part in parts:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            raise ContractParseError(f"Unresolvable local $ref: {ref}")
    if not isinstance(node, dict):
        raise ContractParseError(f"$ref target is not a schema object: {ref}")
    return node


def _extract_types_and_nullability(prop_schema: Dict[str, Any]) -> Tuple[List[str], bool]:
    raw_type = prop_schema.get("type")
    nullable = bool(prop_schema.get("nullable", False))
    types: List[str] = []

    if isinstance(raw_type, list):
        for t in raw_type:
            if t == "null":
                nullable = True
            elif isinstance(t, str):
                types.append(t)
    elif isinstance(raw_type, str):
        if raw_type == "null":
            nullable = True
        else:
            types.append(raw_type)

    for combo_key in ("anyOf", "oneOf"):
        if isinstance(prop_schema.get(combo_key), list):
            for branch in prop_schema[combo_key]:
                if isinstance(branch, dict):
                    bt = branch.get("type")
                    if bt == "null":
                        nullable = True
                    elif isinstance(bt, str) and bt not in types:
                        types.append(bt)

    if not types and "properties" in prop_schema:
        types = ["object"]
    if not types:
        types = ["any"]

    return sorted(set(types)), nullable


def _flatten_schema(
    schema_obj: Dict[str, Any],
    root_doc: Dict[str, Any],
    raw_text: str,
    prefix: str,
    fields_out: Dict[str, NormalizedField],
    depth: int = 0,
    visited_refs: Optional[Set[str]] = None,
) -> None:
    if depth > MAX_RECURSION_DEPTH:
        return

    visited = set(visited_refs or set())
    if "$ref" in schema_obj:
        ref = schema_obj["$ref"]
        if ref in visited:
            return
        visited.add(ref)
        schema_obj = _resolve_ref(ref, root_doc)

    merged_props: Dict[str, Any] = {}
    merged_req: Set[str] = set()
    if isinstance(schema_obj.get("allOf"), list):
        for branch in schema_obj["allOf"]:
            if not isinstance(branch, dict):
                continue
            b_obj = _resolve_ref(branch["$ref"], root_doc) if "$ref" in branch else branch
            if isinstance(b_obj.get("properties"), dict):
                merged_props.update(b_obj["properties"])
            if isinstance(b_obj.get("required"), list):
                merged_req.update(b_obj["required"])

    if isinstance(schema_obj.get("properties"), dict):
        merged_props.update(schema_obj["properties"])
    if isinstance(schema_obj.get("required"), list):
        merged_req.update(schema_obj["required"])

    if not merged_props:
        return

    for prop_name, prop_def in merged_props.items():
        if not isinstance(prop_def, dict):
            continue
        resolved_prop = prop_def
        local_visited = set(visited)
        if "$ref" in prop_def:
            ref = prop_def["$ref"]
            if ref in local_visited:
                resolved_prop = {"type": "object"}
            else:
                local_visited.add(ref)
                resolved_prop = _resolve_ref(ref, root_doc)

        path = f"{prefix}.{prop_name}" if prefix else prop_name
        types, nullable = _extract_types_and_nullability(resolved_prop)
        constraints = {k: resolved_prop[k] for k in SUPPORTED_CONSTRAINT_KEYS if k in resolved_prop}
        enum_vals = resolved_prop.get("enum")
        if isinstance(enum_vals, list):
            if None in enum_vals:
                nullable = True
            enum_clean = [v for v in enum_vals if v is not None]
        else:
            enum_clean = None

        fields_out[path] = NormalizedField(
            path=path,
            name=prop_name,
            types=types,
            nullable=nullable,
            required=prop_name in merged_req,
            has_default="default" in resolved_prop,
            default_value=resolved_prop.get("default"),
            enum_values=enum_clean,
            constraints=constraints,
            description=resolved_prop.get("description"),
            source_line=_find_line_number(raw_text, prop_name),
        )

        if "object" in types and (isinstance(resolved_prop.get("properties"), dict) or isinstance(resolved_prop.get("allOf"), list)):
            _flatten_schema(resolved_prop, root_doc, raw_text, path, fields_out, depth + 1, local_visited)
        if "array" in types and isinstance(resolved_prop.get("items"), dict):
            items_schema = resolved_prop["items"]
            if "$ref" in items_schema:
                items_ref = items_schema["$ref"]
                if items_ref not in local_visited:
                    local_visited.add(items_ref)
                    items_schema = _resolve_ref(items_ref, root_doc)
            if isinstance(items_schema.get("properties"), dict) or isinstance(items_schema.get("allOf"), list):
                _flatten_schema(items_schema, root_doc, raw_text, f"{path}[]", fields_out, depth + 1, local_visited)


def _extract_avro_type(avro_type: Any) -> Tuple[List[str], bool, Optional[List[Any]], Optional[Dict[str, Any]]]:
    """Normalize Avro field type (primitive, union, map, array, enum, record)."""
    nullable = False
    types: List[str] = []
    enum_vals: Optional[List[Any]] = None
    nested_record: Optional[Dict[str, Any]] = None

    branches = avro_type if isinstance(avro_type, list) else [avro_type]
    for b in branches:
        if isinstance(b, str):
            if b == "null":
                nullable = True
            elif b in ("int", "long"):
                types.append("integer")
            elif b in ("float", "double"):
                types.append("number")
            else:
                types.append(b)
        elif isinstance(b, dict):
            btype = b.get("type")
            if btype == "record":
                types.append("object")
                nested_record = b
            elif btype == "enum":
                types.append("string")
                enum_vals = b.get("symbols")
            elif btype in ("map", "array"):
                types.append(btype)
            elif isinstance(btype, str):
                types.append(btype)

    return sorted(set(types)) or ["any"], nullable, enum_vals, nested_record


def _flatten_avro_record(
    record_obj: Dict[str, Any],
    raw_text: str,
    prefix: str,
    fields_out: Dict[str, NormalizedField],
    depth: int = 0,
    seen_records: Optional[Set[str]] = None,
) -> None:
    if depth > MAX_RECURSION_DEPTH:
        return
    rec_name = record_obj.get("name", prefix)
    seen = set(seen_records or set())
    if rec_name:
        if rec_name in seen:
            return
        seen.add(rec_name)

    for fld in record_obj.get("fields", []):
        if not isinstance(fld, dict) or "name" not in fld:
            continue
        fname = fld["name"]
        path = f"{prefix}.{fname}" if prefix else fname
        types, nullable, enum_vals, nested_rec = _extract_avro_type(fld.get("type"))
        has_default = "default" in fld
        required = not nullable and not has_default
        fields_out[path] = NormalizedField(
            path=path,
            name=fname,
            types=types,
            nullable=nullable,
            required=required,
            has_default=has_default,
            default_value=fld.get("default"),
            enum_values=enum_vals,
            constraints={"aliases": fld["aliases"]} if "aliases" in fld else {},
            description=fld.get("doc"),
            source_line=_find_line_number(raw_text, fname),
        )
        if nested_rec is not None:
            _flatten_avro_record(nested_rec, raw_text, path, fields_out, depth + 1, seen)


def _pick_openapi_schema(doc: Dict[str, Any], schema_name: Optional[str]) -> Tuple[str, Dict[str, Any]]:
    schemas = doc.get("components", {}).get("schemas", {})
    if isinstance(schemas, dict) and schemas:
        if schema_name:
            if schema_name not in schemas:
                raise ContractParseError(
                    f"Schema '{schema_name}' not found in OpenAPI components.schemas. Available: {list(schemas.keys())[:25]}"
                )
            return schema_name, schemas[schema_name]

        for name in schemas:
            if "response" in name.lower():
                return name, schemas[name]
        first_name = next(iter(schemas))
        return first_name, schemas[first_name]

    # Fallback: extract inline schema from OpenAPI paths (requestBody / responses)
    paths = doc.get("paths", {})
    if isinstance(paths, dict):
        for path_key, path_item in paths.items():
            if not isinstance(path_item, dict):
                continue
            for method, op in path_item.items():
                if not isinstance(op, dict):
                    continue
                rb_schema = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
                if isinstance(rb_schema, dict) and ("properties" in rb_schema or "$ref" in rb_schema):
                    return f"{method.upper()} {path_key} requestBody", rb_schema
                for code, resp in (op.get("responses") or {}).items():
                    if not isinstance(resp, dict):
                        continue
                    rs = resp.get("content", {}).get("application/json", {}).get("schema")
                    if isinstance(rs, dict) and ("properties" in rs or "$ref" in rs):
                        return f"{method.upper()} {path_key} ({code})", rs

    raise ContractParseError("OpenAPI document contains no components.schemas or inline path schemas.")


def _pick_json_schema_target(doc: Dict[str, Any], schema_name: Optional[str]) -> Tuple[Optional[str], Dict[str, Any]]:
    if not schema_name:
        return doc.get("title"), doc
    defs = doc.get("$defs") or doc.get("definitions") or {}
    if isinstance(defs, dict) and schema_name in defs:
        return schema_name, defs[schema_name]
    if doc.get("title") == schema_name:
        return schema_name, doc
    raise ContractParseError(f"Sub-schema '{schema_name}' not found in $defs/definitions.")


def parse_contract(
    raw_text: str,
    contract_name: str,
    explicit_format: Optional[str] = None,
    schema_name: Optional[str] = None,
    source_path: Optional[str] = None,
) -> NormalizedContract:
    """Parse raw JSON Schema, OpenAPI 3.x, or Avro document into NormalizedContract."""
    if not raw_text or not raw_text.strip():
        raise ContractParseError("Contract payload is empty.")
    if len(raw_text) > 5_000_000:
        raise ContractParseError("Contract exceeds bounded size limit (5 MB).")

    fmt = detect_format(raw_text, filename=source_path, explicit_format=explicit_format)
    doc = _load_json_or_yaml(raw_text)
    if not isinstance(doc, dict):
        raise ContractParseError("Parsed contract is not an object.")

    fields: Dict[str, NormalizedField] = {}
    root_constraints: Dict[str, Any] = {}

    if fmt == ContractFormat.AVRO:
        if doc.get("type") != "record" or not isinstance(doc.get("fields"), list):
            raise ContractParseError("Avro schema root must be a 'record' with 'fields'.")
        _flatten_avro_record(doc, raw_text, "", fields)
        title = doc.get("name") or contract_name
        version = str(doc.get("version", "")) or None
        addl = False
        raw_schema = doc
        resolved_schema_name = schema_name or doc.get("name")

    elif fmt == ContractFormat.OPENAPI:
        chosen_name, target_schema = _pick_openapi_schema(doc, schema_name)
        _flatten_schema(target_schema, doc, raw_text, "", fields)
        title = doc.get("info", {}).get("title") or chosen_name
        version = str(doc.get("info", {}).get("version", "")) or None
        addl = target_schema.get("additionalProperties", True)
        root_constraints = {k: target_schema[k] for k in ROOT_CONSTRAINT_KEYS if k in target_schema}
        raw_schema = target_schema
        resolved_schema_name = chosen_name

    else:
        chosen_name, target_schema = _pick_json_schema_target(doc, schema_name)
        _flatten_schema(target_schema, doc, raw_text, "", fields)
        title = target_schema.get("title") or doc.get("title") or contract_name
        version = str(doc.get("$id", "")) or None
        addl = target_schema.get("additionalProperties", True)
        root_constraints = {k: target_schema[k] for k in ROOT_CONSTRAINT_KEYS if k in target_schema}
        raw_schema = target_schema
        resolved_schema_name = chosen_name or contract_name

    if not isinstance(addl, bool):
        addl = True

    return NormalizedContract(
        contract_name=contract_name,
        format=fmt,
        schema_name=resolved_schema_name,
        title=title,
        version=version,
        source_path=source_path,
        additional_properties=addl,
        root_constraints=root_constraints,
        fields=fields,
        raw_schema=raw_schema,
    )
