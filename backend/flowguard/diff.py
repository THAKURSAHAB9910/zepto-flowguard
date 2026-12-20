"""Field-level schema diff engine with explicit rename support."""
from __future__ import annotations

from typing import Dict, List, Optional, Set

from backend.flowguard.models import (
    ChangeKind,
    FieldDiff,
    NormalizedContract,
    NormalizedField,
    SchemaDiffResult,
)


def _compare_pair(
    field_path: str,
    old_f: NormalizedField,
    new_f: NormalizedField,
    renamed: bool = False,
) -> Optional[FieldDiff]:
    kinds: List[ChangeKind] = []
    details: List[str] = []

    if renamed:
        kinds.append(ChangeKind.RENAMED)
        details.append(f"Explicit rename mapping: '{old_f.path}' -> '{new_f.path}'")

    if old_f.types != new_f.types:
        kinds.append(ChangeKind.TYPE_CHANGED)
        details.append(f"Type changed: {old_f.types} -> {new_f.types}")

    if old_f.required != new_f.required:
        kinds.append(ChangeKind.REQUIRED_CHANGED)
        details.append(f"Required changed: {old_f.required} -> {new_f.required}")

    if old_f.nullable != new_f.nullable:
        kinds.append(ChangeKind.NULLABILITY_CHANGED)
        details.append(f"Nullable changed: {old_f.nullable} -> {new_f.nullable}")

    if old_f.has_default != new_f.has_default or old_f.default_value != new_f.default_value:
        kinds.append(ChangeKind.DEFAULT_CHANGED)
        details.append(
            f"Default changed: {old_f.default_value if old_f.has_default else '<none>'} -> "
            f"{new_f.default_value if new_f.has_default else '<none>'}"
        )

    if old_f.enum_values != new_f.enum_values:
        kinds.append(ChangeKind.ENUM_CHANGED)
        old_set = set(old_f.enum_values or [])
        new_set = set(new_f.enum_values or [])
        added_e = sorted(str(x) for x in (new_set - old_set))
        removed_e = sorted(str(x) for x in (old_set - new_set))
        details.append(f"Enum changed: added={added_e}, removed={removed_e}")

    if old_f.constraints != new_f.constraints:
        kinds.append(ChangeKind.CONSTRAINT_CHANGED)
        details.append(f"Constraints changed: {old_f.constraints} -> {new_f.constraints}")

    if not kinds:
        return None

    return FieldDiff(
        field_path=field_path,
        old_path=old_f.path,
        new_path=new_f.path,
        change_kinds=kinds,
        old_field=old_f,
        new_field=new_f,
        details=details,
    )


def diff_contracts(
    v1: NormalizedContract,
    v2: NormalizedContract,
    rename_map: Optional[Dict[str, str]] = None,
) -> SchemaDiffResult:
    """Compute structured field-level diff between v1 and v2 contracts."""
    rename_map = rename_map or {}
    valid_renames: Dict[str, str] = {
        old_p: new_p
        for old_p, new_p in rename_map.items()
        if old_p in v1.fields and new_p in v2.fields
    }
    renamed_old: Set[str] = set(valid_renames.keys())
    renamed_new: Set[str] = set(valid_renames.values())

    diffs: List[FieldDiff] = []
    added_count = 0
    removed_count = 0
    modified_count = 0
    renamed_count = 0

    # 1. Process explicit renames
    for old_p, new_p in sorted(valid_renames.items()):
        fd = _compare_pair(f"{old_p} -> {new_p}", v1.fields[old_p], v2.fields[new_p], renamed=True)
        if fd:
            diffs.append(fd)
            renamed_count += 1

    # 2. Process fields present in both v1 and v2 (excluding renamed targets)
    for path in sorted(set(v1.fields.keys()) & set(v2.fields.keys())):
        if path in renamed_old or path in renamed_new:
            continue
        fd = _compare_pair(path, v1.fields[path], v2.fields[path], renamed=False)
        if fd:
            diffs.append(fd)
            modified_count += 1

    # 3. Process removals
    for path in sorted(set(v1.fields.keys()) - set(v2.fields.keys()) - renamed_old):
        old_f = v1.fields[path]
        diffs.append(
            FieldDiff(
                field_path=path,
                old_path=path,
                new_path=None,
                change_kinds=[ChangeKind.REMOVED],
                old_field=old_f,
                new_field=None,
                details=[f"Field '{path}' removed (was required={old_f.required}, nullable={old_f.nullable})"],
            )
        )
        removed_count += 1

    # 4. Process additions
    for path in sorted(set(v2.fields.keys()) - set(v1.fields.keys()) - renamed_new):
        new_f = v2.fields[path]
        diffs.append(
            FieldDiff(
                field_path=path,
                old_path=None,
                new_path=path,
                change_kinds=[ChangeKind.ADDED],
                old_field=None,
                new_field=new_f,
                details=[
                    f"Field '{path}' added (type={new_f.types}, required={new_f.required}, "
                    f"nullable={new_f.nullable}, has_default={new_f.has_default})"
                ],
            )
        )
        added_count += 1

    # 5. Track root additionalProperties & root composition rules (not / oneOf / allOf / anyOf)
    if v1.additional_properties != v2.additional_properties:
        diffs.append(
            FieldDiff(
                field_path="$root.additionalProperties",
                change_kinds=[ChangeKind.ADDITIONAL_PROPERTIES_CHANGED],
                details=[
                    f"additionalProperties changed: {v1.additional_properties} -> {v2.additional_properties}"
                ],
            )
        )
        modified_count += 1

    if v1.root_constraints != v2.root_constraints:
        diffs.append(
            FieldDiff(
                field_path="$root.constraints",
                change_kinds=[ChangeKind.ROOT_RULE_CHANGED],
                details=[
                    f"Root composition constraints changed: {list(v1.root_constraints.keys())} -> {list(v2.root_constraints.keys())}"
                ],
            )
        )
        modified_count += 1

    return SchemaDiffResult(
        contract_name=v2.contract_name,
        added_count=added_count,
        removed_count=removed_count,
        modified_count=modified_count,
        renamed_count=renamed_count,
        additional_properties_old=v1.additional_properties,
        additional_properties_new=v2.additional_properties,
        field_diffs=diffs,
    )
