"""Bounded validation runner executing real schema payload checks and allowlisted consumer tests."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from backend.flowguard.evidence import redact_secrets, sanitized_subprocess_env
from backend.flowguard.models import (
    NormalizedContract,
    NormalizedField,
    ValidationCheck,
    ValidationResult,
)

# Strictly allowlisted (test_file, pytest -k filter) inside synthetic_repo/tests
ALLOWED_CONTRACT_TESTS: Dict[str, tuple[str, str]] = {
    "product_catalogue": ("synthetic_repo/tests/test_catalogue_and_inventory.py", "test_catalogue_"),
    "inventory_snapshot": ("synthetic_repo/tests/test_catalogue_and_inventory.py", "test_inventory_"),
    "pricing_quote": ("synthetic_repo/tests/test_pricing_and_order.py", "test_pricing_"),
    "order_lifecycle": ("synthetic_repo/tests/test_pricing_and_order.py", "test_order_lifecycle_"),
    "delivery_assignment": ("synthetic_repo/tests/test_delivery_and_notifications.py", "test_delivery_assignment_"),
    "notifications_event": ("synthetic_repo/tests/test_delivery_and_notifications.py", "test_notification_metadata_"),
}


def _check_python_type(value: Any, allowed_types: List[str]) -> bool:
    if "any" in allowed_types:
        return True
    for t in allowed_types:
        if t == "string" and isinstance(value, str):
            return True
        if t == "integer" and isinstance(value, int) and not isinstance(value, bool):
            return True
        if t == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if t == "boolean" and isinstance(value, bool):
            return True
        if t == "array" and isinstance(value, list):
            return True
        if t == "object" and isinstance(value, dict):
            return True
    return False


def _validate_object_scope(
    payload: Dict[str, Any],
    fields_by_path: Dict[str, NormalizedField],
    prefix: str,
    additional_properties: Optional[bool],
    errors: List[str],
) -> None:
    """Recursively validate fields at `prefix` level (top-level or nested object)."""
    scoped: Dict[str, NormalizedField] = {}
    for path, fld in fields_by_path.items():
        if prefix:
            if not path.startswith(f"{prefix}."):
                continue
            rem = path[len(prefix) + 1 :]
        else:
            rem = path
        if "." not in rem and "[]" not in rem:
            scoped[rem] = fld

    for fname, field in scoped.items():
        full_label = f"{prefix}.{fname}" if prefix else fname
        if field.required and fname not in payload:
            errors.append(f"Missing required field '{full_label}'")
            continue
        if fname not in payload:
            continue
        val = payload[fname]
        if val is None:
            if not field.nullable:
                errors.append(f"Field '{full_label}' cannot be null")
            continue
        if not _check_python_type(val, field.types):
            errors.append(f"Field '{full_label}' expected type {field.types}, got {type(val).__name__}")
            continue
        if field.enum_values is not None and val not in field.enum_values:
            errors.append(f"Field '{full_label}' value '{val}' not in enum {field.enum_values}")
        c = field.constraints
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            if "minimum" in c and val < c["minimum"]:
                errors.append(f"Field '{full_label}'={val} < minimum {c['minimum']}")
            if "maximum" in c and val > c["maximum"]:
                errors.append(f"Field '{full_label}'={val} > maximum {c['maximum']}")
        if isinstance(val, str):
            if "minLength" in c and len(val) < c["minLength"]:
                errors.append(f"Field '{full_label}' len < minLength {c['minLength']}")
            if "maxLength" in c and len(val) > c["maxLength"]:
                errors.append(f"Field '{full_label}' len > maxLength {c['maxLength']}")
            if "pattern" in c and not re.search(c["pattern"], val):
                errors.append(f"Field '{full_label}' does not match pattern {c['pattern']}")
        if isinstance(val, dict) and "object" in field.types:
            has_nested = any(p.startswith(f"{full_label}.") for p in fields_by_path)
            if has_nested:
                _validate_object_scope(val, fields_by_path, full_label, True, errors)
        if isinstance(val, list) and "array" in field.types:
            arr_prefix = f"{full_label}[]"
            has_item_fields = any(p.startswith(f"{arr_prefix}.") for p in fields_by_path)
            if has_item_fields:
                for idx, item in enumerate(val):
                    if isinstance(item, dict):
                        _validate_object_scope(item, fields_by_path, arr_prefix, True, errors)

    if not prefix and additional_properties is False:
        extra = set(payload.keys()) - set(scoped.keys())
        if extra:
            errors.append(f"Disallowed additionalProperties present: {sorted(extra)}")


def _check_subschema_rule(payload: Dict[str, Any], sub: Dict[str, Any]) -> bool:
    """Return True if payload satisfies a JSON Schema sub-rule (e.g. inside not/allOf/anyOf)."""
    req = sub.get("required")
    if isinstance(req, list) and not all(k in payload for k in req):
        return False
    props = sub.get("properties")
    if isinstance(props, dict):
        for k, spec in props.items():
            if k in payload and isinstance(spec, dict) and "const" in spec and payload[k] != spec["const"]:
                return False
    return True


def validate_payload_against_contract(payload: Dict[str, Any], contract: NormalizedContract) -> List[str]:
    """Validate a concrete JSON payload against a NormalizedContract (nested + root rules)."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return ["Payload must be a JSON object."]

    _validate_object_scope(payload, contract.fields, "", contract.additional_properties, errors)

    rc = contract.root_constraints or {}
    if isinstance(rc.get("not"), dict) and _check_subschema_rule(payload, rc["not"]):
        errors.append(f"Payload violates root 'not' exclusion rule: {rc['not'].get('description') or rc['not']}")
    if isinstance(rc.get("allOf"), list):
        for branch in rc["allOf"]:
            if isinstance(branch, dict) and not _check_subschema_rule(payload, branch):
                errors.append(f"Payload fails root 'allOf' branch: {branch}")
    if isinstance(rc.get("anyOf"), list) and rc["anyOf"]:
        if not any(isinstance(b, dict) and _check_subschema_rule(payload, b) for b in rc["anyOf"]):
            errors.append("Payload fails all root 'anyOf' branches")
    if isinstance(rc.get("oneOf"), list) and rc["oneOf"]:
        hits = sum(1 for b in rc["oneOf"] if isinstance(b, dict) and _check_subschema_rule(payload, b))
        if hits != 1:
            errors.append(f"Payload matched {hits} root 'oneOf' branches (expected exactly 1)")

    return errors


def run_bounded_validation(
    repo_root: Path,
    contract_name: str,
    v1_contract: NormalizedContract,
    v2_contract: NormalizedContract,
    case_id: Optional[str] = None,
    timeout_seconds: int = 15,
    data_origin: str = "SYNTHETIC",
) -> ValidationResult:
    """Execute actual payload compatibility checks and allowlisted consumer pytest checks."""
    started = time.perf_counter()
    checks: List[ValidationCheck] = []
    stdout_parts: List[str] = []
    stderr_parts: List[str] = []
    exit_code: Optional[int] = None

    # A. Real OSS repository validation path
    if data_origin == "REAL_OSS":
        real_bench = repo_root / "real_data" / "real_benchmark.json"
        rec = None
        if real_bench.is_file() and case_id:
            records = json.loads(real_bench.read_text(encoding="utf-8")).get("records", [])
            rec = next((r for r in records if r["id"] == case_id), None)

        if rec and rec["repo_key"] == "cloudevents-spec" and rec["format"] == "json_schema":
            # 1. Validate dual data + data_base64 payload against v1 vs v2 JSON schema
            dual_payload = {
                "specversion": "1.0",
                "type": "io.cloudevents.demo",
                "source": "/real/test",
                "id": "ce-001",
                "data": {"msg": "hello"},
                "data_base64": "aGVsbG8=",
            }
            dual_errs_v1 = validate_payload_against_contract(dual_payload, v1_contract)
            dual_errs_v2 = validate_payload_against_contract(dual_payload, v2_contract)
            checks.append(
                ValidationCheck(
                    name="cloudevents_dual_data_vs_v1_schema",
                    passed=len(dual_errs_v1) == 0,
                    detail="v1 schema accepted dual data+data_base64 payload." if not dual_errs_v1 else "; ".join(dual_errs_v1),
                    blocking=False,
                )
            )
            checks.append(
                ValidationCheck(
                    name="cloudevents_dual_data_vs_v2_schema",
                    passed=len(dual_errs_v2) == 0,
                    detail="; ".join(dual_errs_v2) if dual_errs_v2 else "v2 schema accepted dual payload.",
                    blocking=True,
                )
            )
            sdk_dir = repo_root / "real_data" / "repos" / "cloudevents-sdk-python"
            if sdk_dir.is_dir():
                env = sanitized_subprocess_env({"PYTHONPATH": str(sdk_dir / "src")})
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        str(sdk_dir / "tests/test_core/test_format/test_json.py"),
                        str(sdk_dir / "tests/test_core/test_v1/test_event.py"),
                        "-q",
                        "-p",
                        "no:cacheprovider",
                    ],
                    cwd=str(repo_root),
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                )
                exit_code = proc.returncode
                stdout_parts.append(redact_secrets(proc.stdout))
                stderr_parts.append(redact_secrets(proc.stderr))
                checks.append(
                    ValidationCheck(
                        name="real_pytest:cloudevents-sdk-python (test_json + test_v1_event)",
                        passed=proc.returncode == 0,
                        detail=f"Real CloudEvents Python SDK pytest exited with code {proc.returncode}",
                        blocking=True,
                    )
                )
            else:
                checks.append(
                    ValidationCheck(
                        name="real_pytest:cloudevents-sdk-python",
                        passed=True,
                        detail="External repo clone (real_data/repos/) not bundled in this runtime; schema payload check executed.",
                        blocking=False,
                    )
                )
        elif rec and rec["repo_key"] == "asyncapi-schemas":
            ex = rec.get("executable_validation") or {}
            fixture_rel = ex.get("fixture")
            if fixture_rel and (repo_root / fixture_rel).is_file():
                ex_data = json.loads((repo_root / fixture_rel).read_text(encoding="utf-8"))
                sample_obj = ex_data[0] if isinstance(ex_data, list) and ex_data else ex_data
                if isinstance(sample_obj, dict):
                    e1 = validate_payload_against_contract(sample_obj, v1_contract)
                    e2 = validate_payload_against_contract(sample_obj, v2_contract)
                    checks.append(
                        ValidationCheck(
                            name=f"real_fixture_v1:{fixture_rel}",
                            passed=len(e1) == 0,
                            detail="Official v1 example valid under v1" if not e1 else "; ".join(e1),
                            blocking=False,
                        )
                    )
                    checks.append(
                        ValidationCheck(
                            name=f"real_fixture_v2:{fixture_rel}",
                            passed=len(e2) == 0,
                            detail="Official v1 example valid under v2 schema" if not e2 else "; ".join(e2),
                            blocking=True,
                        )
                    )
            else:
                checks.append(
                    ValidationCheck(
                        name="real_consumer_tests",
                        passed=True,
                        detail="No matching executable example fixture found for this sub-definition.",
                        blocking=False,
                    )
                )
        else:
            checks.append(
                ValidationCheck(
                    name="real_consumer_execution_coverage",
                    passed=False,
                    detail="No executable downstream consumer test suite exists in this public specification repository (missing consumer evidence).",
                    blocking=True,
                )
            )

        duration_ms = int((time.perf_counter() - started) * 1000)
        blocking_checks = [c for c in checks if c.blocking]
        overall_passed = all(c.passed for c in blocking_checks) if blocking_checks else False
        return ValidationResult(
            executed=True,
            overall_passed=overall_passed,
            exit_code=exit_code if exit_code is not None else (0 if overall_passed else 1),
            checks=checks,
            stdout="\n".join(p for p in stdout_parts if p),
            stderr="\n".join(p for p in stderr_parts if p),
            duration_ms=duration_ms,
            executed_at=datetime.now(timezone.utc).isoformat(),
        )

    # B. Synthetic demo validation path (quarantined)
    # 1. Payload cross-validation using synthetic demo payloads if case matches
    demo_path = repo_root / "synthetic_repo" / "contracts" / "demo_cases.json"
    if demo_path.is_file() and case_id:
        demo_data = json.loads(demo_path.read_text(encoding="utf-8"))
        case_obj = next((c for c in demo_data.get("demo_cases", []) if c["id"] == case_id), None)
        if case_obj:
            for idx, p1 in enumerate(case_obj.get("sample_payloads_v1", [])):
                errs = validate_payload_against_contract(p1, v2_contract)
                checks.append(
                    ValidationCheck(
                        name=f"backward_compat_v1_payload[{idx}]_against_v2_schema",
                        passed=len(errs) == 0,
                        detail="v1 payload valid under v2 schema" if not errs else "; ".join(errs),
                        blocking=True,
                    )
                )
            for idx, p2 in enumerate(case_obj.get("sample_payloads_v2", [])):
                errs = validate_payload_against_contract(p2, v1_contract)
                checks.append(
                    ValidationCheck(
                        name=f"forward_compat_v2_payload[{idx}]_against_v1_schema",
                        passed=len(errs) == 0,
                        detail=(
                            "v2 payload valid under v1 schema"
                            if not errs
                            else f"Non-blocking forward-compat note: {'; '.join(errs)}"
                        ),
                        blocking=False,
                    )
                )

    # 2. Run allowlisted pytest suite with FLOWGUARD_TARGET_VERSION=v2
    exit_code: Optional[int] = None
    test_spec = ALLOWED_CONTRACT_TESTS.get(contract_name)
    if test_spec and (repo_root / test_spec[0]).is_file():
        test_rel, k_filter = test_spec
        env = sanitized_subprocess_env({"FLOWGUARD_TARGET_VERSION": "v2"})
        cmd = [sys.executable, "-m", "pytest", test_rel, "-k", k_filter, "-v", "--tb=short", "-p", "no:cacheprovider"]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(repo_root),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            exit_code = proc.returncode
            stdout_parts.append(redact_secrets(proc.stdout))
            stderr_parts.append(redact_secrets(proc.stderr))
            checks.append(
                ValidationCheck(
                    name=f"pytest:{test_rel} (FLOWGUARD_TARGET_VERSION=v2)",
                    passed=proc.returncode == 0,
                    detail=f"Pytest exited with code {proc.returncode}",
                )
            )
        except subprocess.TimeoutExpired:
            exit_code = 124
            stderr_parts.append(f"Validation timed out after {timeout_seconds}s")
            checks.append(
                ValidationCheck(
                    name=f"pytest:{test_rel}",
                    passed=False,
                    detail=f"Timed out after {timeout_seconds}s",
                )
            )
    else:
        checks.append(
            ValidationCheck(
                name="consumer_pytest_suite",
                passed=True,
                detail=f"No allowlisted consumer pytest module registered for '{contract_name}'; schema payload validation only.",
            )
        )

    duration_ms = int((time.perf_counter() - started) * 1000)
    blocking_checks = [c for c in checks if c.blocking]
    overall_passed = all(c.passed for c in blocking_checks) if blocking_checks else False

    return ValidationResult(
        executed=True,
        overall_passed=overall_passed,
        exit_code=exit_code if exit_code is not None else (0 if overall_passed else 1),
        checks=checks,
        stdout="\n".join(p for p in stdout_parts if p),
        stderr="\n".join(p for p in stderr_parts if p),
        duration_ms=duration_ms,
        executed_at=datetime.now(timezone.utc).isoformat(),
    )
