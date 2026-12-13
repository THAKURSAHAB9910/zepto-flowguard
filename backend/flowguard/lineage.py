"""Evidence-grounded producer/consumer/transformation/table/test lineage discovery."""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from backend.flowguard.evidence import read_evidence_snippet
from backend.flowguard.models import (
    EvidenceSnippet,
    LineageEdge,
    LineageGraph,
    LineageNode,
    NormalizedContract,
    ProvenanceStatus,
    SchemaDiffResult,
)

CRITICALITY_SCORES = {"low": 1, "medium": 2, "high": 3, "critical": 4}
PRODUCER_RE = re.compile(r"@flowguard:producer\s+contract=([A-Za-z0-9_.-]+)")
CONSUMER_RE = re.compile(r"@flowguard:consumer\s+contract=([A-Za-z0-9_.-]+)(?:\s+criticality=([a-z]+))?")
SQL_SOURCE_RE = re.compile(r"@flowguard:source\s+contract=([A-Za-z0-9_.-]+)")
SQL_TARGET_RE = re.compile(r"@flowguard:target\s+table=([A-Za-z0-9_.-]+)")
TEST_RE = re.compile(r"@flowguard:test\s+contract=([A-Za-z0-9_.-]+)(?:\s+consumer=([A-Za-z0-9_.-]+))?")


class _FieldAccessVisitor(ast.NodeVisitor):
    """Extract literal and dynamic dictionary key accesses inside a Python function AST."""

    def __init__(self) -> None:
        self.confirmed_fields: List[Tuple[str, int]] = []
        self.dynamic_accesses: List[Tuple[str, int]] = []

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
            self.confirmed_fields.append((node.slice.value, node.lineno))
        elif isinstance(node.slice, ast.Name):
            self.dynamic_accesses.append((node.slice.id, node.lineno))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args:
            arg0 = node.args[0]
            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                self.confirmed_fields.append((arg0.value, node.lineno))
            elif isinstance(arg0, ast.Name):
                self.dynamic_accesses.append((arg0.id, node.lineno))
        self.generic_visit(node)


def _add_node(nodes: Dict[str, LineageNode], node: LineageNode) -> None:
    if node.id not in nodes:
        nodes[node.id] = node
    else:
        existing = nodes[node.id]
        # Upgrade provenance if CONFIRMED > INFERRED > UNKNOWN
        rank = {ProvenanceStatus.UNKNOWN: 0, ProvenanceStatus.INFERRED: 1, ProvenanceStatus.CONFIRMED: 2}
        if rank[node.provenance] > rank[existing.provenance]:
            existing.provenance = node.provenance
        existing.evidence.extend(node.evidence)
        existing.metadata.update(node.metadata)


def _add_edge(edges: Dict[str, LineageEdge], edge: LineageEdge) -> None:
    if edge.id not in edges:
        edges[edge.id] = edge


def _init_contract_and_fields(
    repo_root: Path,
    contract: NormalizedContract,
    diff_result: Optional[SchemaDiffResult],
    nodes: Dict[str, LineageNode],
    edges: Dict[str, LineageEdge],
) -> Tuple[str, Set[str], List[EvidenceSnippet]]:
    contract_name = contract.contract_name
    contract_node_id = f"contract:{contract_name}"
    contract_evidence: List[EvidenceSnippet] = []
    if contract.source_path:
        try:
            contract_evidence.append(read_evidence_snippet(repo_root, contract.source_path, 1, 14, rule="contract_source"))
        except Exception:
            pass

    _add_node(
        nodes,
        LineageNode(
            id=contract_node_id,
            layer="Contract",
            label=f"{contract_name}" + (f" ({contract.schema_name})" if contract.schema_name and contract.schema_name != contract_name else ""),
            provenance=ProvenanceStatus.CONFIRMED,
            metadata={"format": contract.format.value, "schema_name": contract.schema_name},
            evidence=contract_evidence,
        ),
    )

    changed_paths: Set[str] = set()
    if diff_result:
        for fd in diff_result.field_diffs:
            if fd.old_path:
                changed_paths.add(fd.old_path.split(".")[0].replace("[]", ""))
            if fd.new_path:
                changed_paths.add(fd.new_path.split(".")[0].replace("[]", ""))

    known_field_names: Set[str] = {f.path.split(".")[0].replace("[]", "") for f in contract.fields.values()} | changed_paths
    for fname in sorted(known_field_names):
        if fname.startswith("$root"):
            continue
        f_obj = contract.fields.get(fname)
        ev: List[EvidenceSnippet] = []
        if f_obj and contract.source_path and f_obj.source_line:
            try:
                ev.append(
                    read_evidence_snippet(
                        repo_root,
                        contract.source_path,
                        max(1, f_obj.source_line - 1),
                        f_obj.source_line + 2,
                        rule="schema_field_declaration",
                    )
                )
            except Exception:
                pass
        field_id = f"field:{fname}"
        _add_node(
            nodes,
            LineageNode(
                id=field_id,
                layer="Field",
                label=fname,
                provenance=ProvenanceStatus.CONFIRMED,
                metadata={"changed": fname in changed_paths},
                evidence=ev,
            ),
        )
        _add_edge(
            edges,
            LineageEdge(
                id=f"{contract_node_id}->{field_id}",
                source=contract_node_id,
                target=field_id,
                relation="DECLARES_FIELD",
                provenance=ProvenanceStatus.CONFIRMED,
                evidence=ev,
            ),
        )
    return contract_node_id, changed_paths, contract_evidence


def discover_real_lineage(
    repo_root: Path,
    contract: NormalizedContract,
    diff_result: Optional[SchemaDiffResult],
    real_repo_key: str,
) -> LineageGraph:
    """Strictly evidence-backed lineage for public OSS repositories (never invents links)."""
    nodes: Dict[str, LineageNode] = {}
    edges: Dict[str, LineageEdge] = {}
    contract_node_id, changed_paths, contract_evidence = _init_contract_and_fields(
        repo_root, contract, diff_result, nodes, edges
    )
    consumers_found: List[Tuple[str, int]] = []
    tests_found: Set[str] = set()
    limitation: Optional[str] = None
    repos_root = repo_root / "real_data" / "repos"

    if real_repo_key in ("cloudevents-spec", "cloudevents-sdk-python"):
        sdk_dir = repos_root / "cloudevents-sdk-python"
        targets = [
            ("cloudevents_json_format", sdk_dir / "src/cloudevents/core/formats/json.py", 3),
            ("cloudevents_v1_event", sdk_dir / "src/cloudevents/core/v1/event.py", 3),
        ]
        for cname, fpath, crit in targets:
            if fpath.is_file():
                rel = fpath.relative_to(repo_root).as_posix()
                lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
                consumers_found.append((cname, crit))
                cid = f"consumer:{cname}"
                ev = [read_evidence_snippet(repo_root, rel, 1, min(len(lines), 45), "real_sdk_reference")]
                _add_node(
                    nodes,
                    LineageNode(
                        id=cid,
                        layer="Consumer",
                        label=cname,
                        provenance=ProvenanceStatus.CONFIRMED,
                        metadata={"file": rel, "repo": "cloudevents/sdk-python"},
                        evidence=ev,
                    ),
                )
                # Only connect fields explicitly referenced in code (plus data/data_base64 for root mutual exclusion)
                watch_fields = set(changed_paths) | ({"data", "data_base64"} if "$root.constraints" in changed_paths else set())
                for fname in sorted(watch_fields):
                    if fname.startswith("$root"):
                        continue
                    hit_line = next((i for i, l in enumerate(lines, 1) if f'"{fname}"' in l or f"'{fname}'" in l or f".{fname}" in l), None)
                    if hit_line is not None and f"field:{fname}" in nodes:
                        fev = [read_evidence_snippet(repo_root, rel, max(1, hit_line - 1), hit_line + 1, "real_code_field_ref")]
                        _add_edge(
                            edges,
                            LineageEdge(
                                id=f"field:{fname}->{cid}",
                                source=f"field:{fname}",
                                target=cid,
                                relation="SDK_HANDLES_ATTR",
                                provenance=ProvenanceStatus.CONFIRMED,
                                evidence=fev,
                            ),
                        )

        for tpath in [
            sdk_dir / "tests/test_core/test_format/test_json.py",
            sdk_dir / "tests/test_core/test_v1/test_event.py",
        ]:
            if tpath.is_file():
                rel = tpath.relative_to(repo_root).as_posix()
                tname = tpath.stem
                tests_found.add(tname)
                tid = f"test:{tname}"
                tev = [read_evidence_snippet(repo_root, rel, 1, 30, "real_sdk_pytest")]
                _add_node(
                    nodes,
                    LineageNode(
                        id=tid,
                        layer="Test",
                        label=tname,
                        provenance=ProvenanceStatus.CONFIRMED,
                        metadata={"file": rel},
                        evidence=tev,
                    ),
                )
                for cname, _ in consumers_found:
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"consumer:{cname}->{tid}",
                            source=f"consumer:{cname}",
                            target=tid,
                            relation="VERIFIED_BY_SDK_TEST",
                            provenance=ProvenanceStatus.CONFIRMED,
                            evidence=tev,
                        ),
                    )
        limitation = "External downstream CloudEvents emitters/brokers outside cloudevents/sdk-python are not present in this repository."

    elif real_repo_key == "mcp-spec":
        # Match TypeScript schema.ts right next to schema.json (or snapshot _schema.ts) if present
        ts_rel = None
        if contract.source_path and contract.source_path.endswith("schema.json"):
            for cand_path in (
                contract.source_path.replace("schema.json", "schema.ts"),
                contract.source_path.replace("_schema.json", "_schema.ts"),
            ):
                cand = repo_root / cand_path
                if cand.is_file():
                    ts_rel = cand.relative_to(repo_root).as_posix()
                    break
        if ts_rel and contract.schema_name:
            ts_lines = (repo_root / ts_rel).read_text(encoding="utf-8", errors="replace").splitlines()
            iface_pat = re.compile(rf"\b(?:interface|type)\s+{re.escape(contract.schema_name)}\b")
            iface_line = next((i for i, l in enumerate(ts_lines, 1) if iface_pat.search(l)), None)
            if iface_line is not None:
                cname = f"ts:{contract.schema_name}"
                consumers_found.append((cname, 2))
                cid = f"consumer:{cname}"
                ev = [read_evidence_snippet(repo_root, ts_rel, iface_line, min(len(ts_lines), iface_line + 18), "ts_type_definition")]
                _add_node(
                    nodes,
                    LineageNode(
                        id=cid,
                        layer="Consumer",
                        label=cname,
                        provenance=ProvenanceStatus.CONFIRMED,
                        metadata={"file": ts_rel, "line": iface_line},
                        evidence=ev,
                    ),
                )
                block = ts_lines[iface_line - 1 : min(len(ts_lines), iface_line + 30)]
                for fname in sorted(changed_paths):
                    if fname.startswith("$root"):
                        continue
                    rel_hit = next((idx for idx, l in enumerate(block) if re.search(rf"\b{re.escape(fname)}\b", l)), None)
                    if rel_hit is not None and f"field:{fname}" in nodes:
                        fev = [read_evidence_snippet(repo_root, ts_rel, iface_line + rel_hit, iface_line + rel_hit, "ts_field_binding")]
                        _add_edge(
                            edges,
                            LineageEdge(
                                id=f"field:{fname}->{cid}",
                                source=f"field:{fname}",
                                target=cid,
                                relation="TS_INTERFACE_FIELD",
                                provenance=ProvenanceStatus.CONFIRMED,
                                evidence=fev,
                            ),
                        )
        limitation = "mcp-spec contains specification JSON Schema and TypeScript type definitions; runtime MCP servers/clients live in external SDK repositories (UNKNOWN downstream runtime usage)."

    elif real_repo_key == "asyncapi-schemas":
        test_dir = repos_root / "asyncapi-schemas" / "test"
        if (test_dir / "schemas.test.mjs").is_file():
            rel = (test_dir / "schemas.test.mjs").relative_to(repo_root).as_posix()
            tests_found.add("schemas.test.mjs")
            tid = "test:schemas.test.mjs"
            tev = [read_evidence_snippet(repo_root, rel, 1, 25, "real_schema_test")]
            _add_node(
                nodes,
                LineageNode(
                    id=tid,
                    layer="Test",
                    label="schemas.test.mjs",
                    provenance=ProvenanceStatus.INFERRED,
                    metadata={"file": rel},
                    evidence=tev,
                ),
            )
            _add_edge(
                edges,
                LineageEdge(
                    id=f"{contract_node_id}->{tid}",
                    source=contract_node_id,
                    target=tid,
                    relation="VALIDATES_SPEC_FIXTURES",
                    provenance=ProvenanceStatus.INFERRED,
                    evidence=tev,
                ),
            )
        limitation = "asyncapi/spec-json-schemas defines specification schemas and validation fixtures only; no application consumer services exist in this repository."

    else:
        limitation = f"Public repository '{real_repo_key}' contains schema specifications without application consumer source code; downstream consumer dependencies are UNKNOWN."

    # Explicitly represent missing external consumers as UNKNOWN (never fabricate links)
    unk_id = "consumer:unknown_external_consumers"
    _add_node(
        nodes,
        LineageNode(
            id=unk_id,
            layer="Consumer",
            label="unknown_external_consumers",
            provenance=ProvenanceStatus.UNKNOWN,
            metadata={"reason": limitation},
        ),
    )
    _add_edge(
        edges,
        LineageEdge(
            id=f"{contract_node_id}->{unk_id}",
            source=contract_node_id,
            target=unk_id,
            relation="UNOBSERVED_EXTERNAL_CONSUMERS",
            provenance=ProvenanceStatus.UNKNOWN,
            evidence=contract_evidence,
        ),
    )

    edge_list = list(edges.values())
    confirmed_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.CONFIRMED)
    inferred_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.INFERRED)
    unknown_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.UNKNOWN)
    crit_scores = [c[1] for c in consumers_found] or [1]

    return LineageGraph(
        contract_name=contract.contract_name,
        nodes=list(nodes.values()),
        edges=edge_list,
        confirmed_edge_count=confirmed_cnt,
        inferred_edge_count=inferred_cnt,
        unknown_edge_count=unknown_cnt,
        affected_consumers=sorted({c[0] for c in consumers_found}),
        affected_tables=[],
        affected_tests=sorted(tests_found),
        max_consumer_criticality=max(crit_scores),
        mean_consumer_criticality=round(sum(crit_scores) / len(crit_scores), 3),
        lineage_depth=2 if consumers_found else 1,
        transformation_complexity=len(consumers_found),
        repo_scope="real",
        lineage_limitation=limitation,
    )


def discover_lineage(
    repo_root: Path,
    contract: NormalizedContract,
    diff_result: Optional[SchemaDiffResult] = None,
    repo_scope: str = "synthetic",
    real_repo_key: Optional[str] = None,
) -> LineageGraph:
    """Discover real Contract -> Field -> Producer/Consumer -> Transformation -> DownstreamTable -> Test graph."""
    if repo_scope == "real" and real_repo_key:
        return discover_real_lineage(repo_root, contract, diff_result, real_repo_key)

    contract_name = contract.contract_name
    nodes: Dict[str, LineageNode] = {}
    edges: Dict[str, LineageEdge] = {}

    contract_node_id = f"contract:{contract_name}"
    contract_evidence: List[EvidenceSnippet] = []
    if contract.source_path:
        try:
            contract_evidence.append(read_evidence_snippet(repo_root, contract.source_path, 1, 12, rule="contract_source"))
        except Exception:
            pass

    _add_node(
        nodes,
        LineageNode(
            id=contract_node_id,
            layer="Contract",
            label=contract_name,
            provenance=ProvenanceStatus.CONFIRMED,
            metadata={"format": contract.format.value, "schema_name": contract.schema_name},
            evidence=contract_evidence,
        ),
    )

    # Register schema fields (focus on top-level & changed fields so graph stays readable)
    changed_paths: Set[str] = set()
    if diff_result:
        for fd in diff_result.field_diffs:
            if fd.old_path:
                changed_paths.add(fd.old_path.split(".")[0].replace("[]", ""))
            if fd.new_path:
                changed_paths.add(fd.new_path.split(".")[0].replace("[]", ""))

    known_field_names: Set[str] = {f.path.split(".")[0].replace("[]", "") for f in contract.fields.values()} | changed_paths
    for fname in sorted(known_field_names):
        f_obj = contract.fields.get(fname)
        ev: List[EvidenceSnippet] = []
        if f_obj and contract.source_path and f_obj.source_line:
            try:
                ev.append(
                    read_evidence_snippet(
                        repo_root,
                        contract.source_path,
                        max(1, f_obj.source_line - 1),
                        f_obj.source_line + 2,
                        rule="schema_field_declaration",
                    )
                )
            except Exception:
                pass
        field_id = f"field:{fname}"
        _add_node(
            nodes,
            LineageNode(
                id=field_id,
                layer="Field",
                label=fname,
                provenance=ProvenanceStatus.CONFIRMED,
                metadata={"changed": fname in changed_paths},
                evidence=ev,
            ),
        )
        _add_edge(
            edges,
            LineageEdge(
                id=f"{contract_node_id}->{field_id}",
                source=contract_node_id,
                target=field_id,
                relation="DECLARES_FIELD",
                provenance=ProvenanceStatus.CONFIRMED,
                evidence=ev,
            ),
        )

    synthetic_dir = repo_root / "synthetic_repo"
    consumers_found: List[Tuple[str, int]] = []  # (func_name, criticality_score)
    tables_found: Set[str] = set()
    tests_found: Set[str] = set()
    transformation_complexity = 0

    # 1. Scan Python services for Producers and Consumers
    services_dir = synthetic_dir / "services"
    if services_dir.is_dir():
        for py_file in sorted(services_dir.glob("*.py")):
            rel_path = py_file.relative_to(repo_root).as_posix()
            text = py_file.read_text(encoding="utf-8")
            lines = text.splitlines()
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef):
                    continue
                # Inspect up to 4 comment lines directly preceding function definition
                header_start = max(1, node.lineno - 4)
                header_text = "\n".join(lines[header_start - 1 : node.lineno - 1])

                prod_match = PRODUCER_RE.search(header_text)
                cons_match = CONSUMER_RE.search(header_text)

                if prod_match and prod_match.group(1) == contract_name:
                    prod_id = f"producer:{node.name}"
                    ev = [read_evidence_snippet(repo_root, rel_path, header_start, min(len(lines), node.lineno + 6), "ast_producer")]
                    _add_node(
                        nodes,
                        LineageNode(
                            id=prod_id,
                            layer="Producer",
                            label=node.name,
                            provenance=ProvenanceStatus.CONFIRMED,
                            metadata={"file": rel_path, "line": node.lineno},
                            evidence=ev,
                        ),
                    )
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"{prod_id}->{contract_node_id}",
                            source=prod_id,
                            target=contract_node_id,
                            relation="PRODUCES_CONTRACT",
                            provenance=ProvenanceStatus.CONFIRMED,
                            evidence=ev,
                        ),
                    )

                if cons_match and cons_match.group(1) == contract_name:
                    crit_label = (cons_match.group(2) or "medium").lower()
                    crit_score = CRITICALITY_SCORES.get(crit_label, 2)
                    consumers_found.append((node.name, crit_score))

                    cons_id = f"consumer:{node.name}"
                    func_ev = [
                        read_evidence_snippet(
                            repo_root,
                            rel_path,
                            header_start,
                            min(len(lines), node.end_lineno or node.lineno + 10),
                            "ast_consumer",
                        )
                    ]
                    _add_node(
                        nodes,
                        LineageNode(
                            id=cons_id,
                            layer="Consumer",
                            label=node.name,
                            provenance=ProvenanceStatus.CONFIRMED,
                            metadata={"file": rel_path, "line": node.lineno, "criticality": crit_label},
                            evidence=func_ev,
                        ),
                    )

                    visitor = _FieldAccessVisitor()
                    visitor.visit(node)
                    transformation_complexity += max(1, len(visitor.confirmed_fields) + len(visitor.dynamic_accesses))

                    # Link accessed fields -> consumer
                    seen_f: Set[str] = set()
                    for accessed_field, ln in visitor.confirmed_fields:
                        if accessed_field in known_field_names and accessed_field not in seen_f:
                            seen_f.add(accessed_field)
                            f_ev = [read_evidence_snippet(repo_root, rel_path, ln, ln, "ast_field_access")]
                            _add_edge(
                                edges,
                                LineageEdge(
                                    id=f"field:{accessed_field}->{cons_id}",
                                    source=f"field:{accessed_field}",
                                    target=cons_id,
                                    relation="CONSUMES_FIELD",
                                    provenance=ProvenanceStatus.CONFIRMED,
                                    evidence=f_ev,
                                ),
                            )

                    # Dynamic attribute accesses yield INFERRED / UNKNOWN edges on changed fields
                    for dyn_var, ln in visitor.dynamic_accesses:
                        dyn_ev = [read_evidence_snippet(repo_root, rel_path, max(1, ln - 1), ln + 1, "ast_dynamic_lookup")]
                        _add_edge(
                            edges,
                            LineageEdge(
                                id=f"{contract_node_id}->{cons_id}:dynamic:{dyn_var}",
                                source=contract_node_id,
                                target=cons_id,
                                relation=f"DYNAMIC_LOOKUP({dyn_var})",
                                provenance=ProvenanceStatus.INFERRED,
                                evidence=dyn_ev,
                            ),
                        )
                        for ch_f in changed_paths:
                            if f"field:{ch_f}->{cons_id}" not in edges:
                                _add_edge(
                                    edges,
                                    LineageEdge(
                                        id=f"field:{ch_f}->{cons_id}:inferred",
                                        source=f"field:{ch_f}",
                                        target=cons_id,
                                        relation="POSSIBLE_DYNAMIC_READ",
                                        provenance=ProvenanceStatus.UNKNOWN,
                                        evidence=dyn_ev,
                                    ),
                                )
                elif not cons_match and not prod_match:
                    # Unannotated AST fallback: infer consumer when >= 2 schema fields are literally accessed
                    visitor = _FieldAccessVisitor()
                    visitor.visit(node)
                    matched_fields = [(f, ln) for f, ln in visitor.confirmed_fields if f in known_field_names]
                    unique_matched = {f for f, _ in matched_fields}
                    if len(unique_matched) >= 2:
                        cons_id = f"consumer:{node.name}"
                        consumers_found.append((node.name, 2))
                        func_ev = [
                            read_evidence_snippet(
                                repo_root,
                                rel_path,
                                node.lineno,
                                min(len(lines), node.end_lineno or node.lineno + 10),
                                "ast_inferred_field_overlap",
                            )
                        ]
                        _add_node(
                            nodes,
                            LineageNode(
                                id=cons_id,
                                layer="Consumer",
                                label=node.name,
                                provenance=ProvenanceStatus.INFERRED,
                                metadata={"file": rel_path, "line": node.lineno, "criticality": "medium"},
                                evidence=func_ev,
                            ),
                        )
                        seen_inf: Set[str] = set()
                        for af, ln in matched_fields:
                            if af not in seen_inf:
                                seen_inf.add(af)
                                f_ev = [read_evidence_snippet(repo_root, rel_path, ln, ln, "ast_inferred_field_access")]
                                _add_edge(
                                    edges,
                                    LineageEdge(
                                        id=f"field:{af}->{cons_id}",
                                        source=f"field:{af}",
                                        target=cons_id,
                                        relation="INFERRED_CONSUMES_FIELD",
                                        provenance=ProvenanceStatus.INFERRED,
                                        evidence=f_ev,
                                    ),
                                )

    # 2. Scan SQL models for Transformations & Downstream Tables
    sql_dir = synthetic_dir / "sql"
    if sql_dir.is_dir():
        for sql_file in sorted(sql_dir.glob("*.sql")):
            rel_path = sql_file.relative_to(repo_root).as_posix()
            text = sql_file.read_text(encoding="utf-8")
            lines = text.splitlines()
            src_match = SQL_SOURCE_RE.search(text)
            tgt_match = SQL_TARGET_RE.search(text)
            if not src_match or src_match.group(1) != contract_name:
                continue

            model_name = sql_file.stem
            table_name = tgt_match.group(1) if tgt_match else f"tbl_{model_name}"
            tables_found.add(table_name)

            tx_id = f"transform:{model_name}"
            tbl_id = f"table:{table_name}"
            sql_ev = [read_evidence_snippet(repo_root, rel_path, 1, len(lines), "sql_model")]

            has_select_star = bool(re.search(r"(?i)\bSELECT\b[\s\S]*?\*", text))
            if re.search(r"(?i)\b(CAST|COALESCE|ROUND|CASE)\b", text):
                transformation_complexity += 3
            else:
                transformation_complexity += 1

            _add_node(
                nodes,
                LineageNode(
                    id=tx_id,
                    layer="Transformation",
                    label=f"{model_name}.sql",
                    provenance=ProvenanceStatus.INFERRED if has_select_star else ProvenanceStatus.CONFIRMED,
                    metadata={"file": rel_path, "has_select_star": has_select_star},
                    evidence=sql_ev,
                ),
            )
            _add_node(
                nodes,
                LineageNode(
                    id=tbl_id,
                    layer="DownstreamTable",
                    label=table_name,
                    provenance=ProvenanceStatus.INFERRED if has_select_star else ProvenanceStatus.CONFIRMED,
                    metadata={"sql_model": rel_path},
                    evidence=sql_ev,
                ),
            )
            _add_edge(
                edges,
                LineageEdge(
                    id=f"{tx_id}->{tbl_id}",
                    source=tx_id,
                    target=tbl_id,
                    relation="MATERIALIZES_TABLE",
                    provenance=ProvenanceStatus.INFERRED if has_select_star else ProvenanceStatus.CONFIRMED,
                    evidence=sql_ev,
                ),
            )

            # Link individual SQL-referenced fields -> Transformation
            for fname in sorted(known_field_names):
                matched_line: Optional[int] = None
                for idx, line in enumerate(lines, start=1):
                    if line.strip().startswith("--"):
                        continue
                    if re.search(rf"\b{re.escape(fname)}\b", line):
                        matched_line = idx
                        break
                if matched_line is not None:
                    f_ev = [read_evidence_snippet(repo_root, rel_path, matched_line, matched_line, "sql_column_ref")]
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"field:{fname}->{tx_id}",
                            source=f"field:{fname}",
                            target=tx_id,
                            relation="PROJECTS_COLUMN",
                            provenance=ProvenanceStatus.CONFIRMED,
                            evidence=f_ev,
                        ),
                    )
                elif has_select_star and fname in changed_paths:
                    star_line = next((i for i, l in enumerate(lines, 1) if "*" in l), 1)
                    star_ev = [read_evidence_snippet(repo_root, rel_path, star_line, star_line, "sql_select_star")]
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"field:{fname}->{tx_id}:star",
                            source=f"field:{fname}",
                            target=tx_id,
                            relation="SELECT_STAR_WILDCARD",
                            provenance=ProvenanceStatus.UNKNOWN,
                            evidence=star_ev,
                        ),
                    )

    # 3. Scan Tests
    tests_dir = synthetic_dir / "tests"
    if tests_dir.is_dir():
        for test_file in sorted(tests_dir.glob("test_*.py")):
            rel_path = test_file.relative_to(repo_root).as_posix()
            text = test_file.read_text(encoding="utf-8")
            lines = text.splitlines()
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test_"):
                    continue
                header_start = max(1, node.lineno - 3)
                header_text = "\n".join(lines[header_start - 1 : node.lineno - 1])
                t_match = TEST_RE.search(header_text)
                if not t_match or t_match.group(1) != contract_name:
                    continue

                tests_found.add(node.name)
                test_id = f"test:{node.name}"
                t_ev = [
                    read_evidence_snippet(
                        repo_root,
                        rel_path,
                        header_start,
                        min(len(lines), node.end_lineno or node.lineno + 8),
                        "ast_contract_test",
                    )
                ]
                _add_node(
                    nodes,
                    LineageNode(
                        id=test_id,
                        layer="Test",
                        label=node.name,
                        provenance=ProvenanceStatus.CONFIRMED,
                        metadata={"file": rel_path, "line": node.lineno},
                        evidence=t_ev,
                    ),
                )
                target_consumer = t_match.group(2)
                if target_consumer and f"consumer:{target_consumer}" in nodes:
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"consumer:{target_consumer}->{test_id}",
                            source=f"consumer:{target_consumer}",
                            target=test_id,
                            relation="VERIFIED_BY_TEST",
                            provenance=ProvenanceStatus.CONFIRMED,
                            evidence=t_ev,
                        ),
                    )
                else:
                    _add_edge(
                        edges,
                        LineageEdge(
                            id=f"{contract_node_id}->{test_id}",
                            source=contract_node_id,
                            target=test_id,
                            relation="VERIFIED_BY_TEST",
                            provenance=ProvenanceStatus.CONFIRMED,
                            evidence=t_ev,
                        ),
                    )

    # 4. Flag untracked changed fields when open schema or missing consumer test coverage
    for ch_f in sorted(changed_paths):
        has_confirmed_downstream = any(
            e.source == f"field:{ch_f}" and e.provenance == ProvenanceStatus.CONFIRMED for e in edges.values()
        )
        has_any_downstream = any(e.source == f"field:{ch_f}" for e in edges.values())
        if not has_any_downstream and contract.additional_properties:
            unk_id = f"consumer:untracked_external_{ch_f}"
            _add_node(
                nodes,
                LineageNode(
                    id=unk_id,
                    layer="Consumer",
                    label=f"untracked_consumer ({ch_f})",
                    provenance=ProvenanceStatus.UNKNOWN,
                    metadata={"reason": "Open additionalProperties=true with no static consumer reference found"},
                ),
            )
            _add_edge(
                edges,
                LineageEdge(
                    id=f"field:{ch_f}->{unk_id}",
                    source=f"field:{ch_f}",
                    target=unk_id,
                    relation="UNVERIFIED_EXTERNAL_USAGE",
                    provenance=ProvenanceStatus.UNKNOWN,
                    evidence=contract_evidence,
                ),
            )
        elif not has_confirmed_downstream and has_any_downstream:
            # Already connected via UNKNOWN / INFERRED edges (e.g. SELECT * or dynamic lookup)
            pass

    # Link tables -> tests if tests exist for this contract, or compute depth
    for tbl in sorted(tables_found):
        for tst in sorted(tests_found):
            _add_edge(
                edges,
                LineageEdge(
                    id=f"table:{tbl}->test:{tst}",
                    source=f"table:{tbl}",
                    target=f"test:{tst}",
                    relation="REGRESSION_COVERED",
                    provenance=ProvenanceStatus.INFERRED,
                ),
            )

    edge_list = list(edges.values())
    confirmed_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.CONFIRMED)
    inferred_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.INFERRED)
    unknown_cnt = sum(1 for e in edge_list if e.provenance == ProvenanceStatus.UNKNOWN)

    crit_scores = [c[1] for c in consumers_found] or [1]
    depth = 1
    if consumers_found or tables_found:
        depth += 1
    if tables_found:
        depth += 1
    if tests_found:
        depth += 1

    return LineageGraph(
        contract_name=contract_name,
        nodes=list(nodes.values()),
        edges=edge_list,
        confirmed_edge_count=confirmed_cnt,
        inferred_edge_count=inferred_cnt,
        unknown_edge_count=unknown_cnt,
        affected_consumers=sorted({c[0] for c in consumers_found}),
        affected_tables=sorted(tables_found),
        affected_tests=sorted(tests_found),
        max_consumer_criticality=max(crit_scores),
        mean_consumer_criticality=round(sum(crit_scores) / len(crit_scores), 3),
        lineage_depth=depth,
        transformation_complexity=transformation_complexity,
    )
