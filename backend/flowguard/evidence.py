"""Bounded evidence retrieval and secret redaction utilities."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, Optional

from backend.flowguard.models import EvidenceSnippet

SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|authorization)\s*[:=]\s*['\"]?([A-Za-z0-9_\-\.]{8,})['\"]?"),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def redact_secrets(text: str) -> str:
    """Redact common credential patterns before persisting logs or returning snippets."""
    redacted = text
    for pat in SECRET_PATTERNS:
        if pat.groups >= 2:
            redacted = pat.sub(lambda m: f"{m.group(1)}=[REDACTED]", redacted)
        else:
            redacted = pat.sub("[REDACTED_SECRET]", redacted)
    return redacted


def resolve_safe_repo_path(repo_root: Path, rel_path: str) -> Path:
    """Resolve a path strictly inside repo_root; raise ValueError on traversal."""
    root_resolved = repo_root.resolve()
    candidate = (root_resolved / rel_path).resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise ValueError(f"Path traversal blocked: {rel_path}")
    return candidate


def read_evidence_snippet(
    repo_root: Path,
    rel_path: str,
    line_start: int,
    line_end: Optional[int] = None,
    rule: str = "direct_lookup",
    max_lines: int = 40,
) -> EvidenceSnippet:
    """Read bounded snippet from an actual file in the repository."""
    target = resolve_safe_repo_path(repo_root, rel_path)
    if not target.is_file():
        raise FileNotFoundError(f"Evidence file not found: {rel_path}")
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(lines)
    start = max(1, line_start)
    end = min(total, line_end if line_end is not None else start)
    if end - start + 1 > max_lines:
        end = start + max_lines - 1
    excerpt = "\n".join(f"{idx}: {lines[idx - 1]}" for idx in range(start, end + 1))
    return EvidenceSnippet(
        file_path=rel_path.replace("\\", "/"),
        line_start=start,
        line_end=end,
        snippet=redact_secrets(excerpt),
        rule=rule,
    )


def sanitized_subprocess_env(extra_env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Return scrubbed environment dict without host secrets for bounded subprocess execution."""
    blocked_tokens = ("KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL", "AUTH")
    clean_env: Dict[str, str] = {}
    for k, v in os.environ.items():
        if any(tok in k.upper() for tok in blocked_tokens):
            continue
        clean_env[k] = v
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        clean_env.update(extra_env)
    return clean_env
