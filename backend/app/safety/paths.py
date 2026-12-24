from __future__ import annotations

from pathlib import Path


class PathSafetyError(ValueError):
    """Raised when a path escapes the allowed bundle root."""


def resolve_safe_bundle_path(bundle_root: Path, relative_path: str) -> Path:
    """Resolve a relative path inside bundle_root, blocking traversal and symlink escapes."""
    if not relative_path or relative_path.startswith("/") or relative_path.startswith("\\"):
        raise PathSafetyError(f"Absolute or empty paths are not allowed: {relative_path!r}")
    if ".." in Path(relative_path).parts:
        raise PathSafetyError(f"Path traversal ('..') is blocked: {relative_path!r}")
    if ":" in relative_path:
        raise PathSafetyError(f"Drive letters or URI schemes are blocked: {relative_path!r}")

    root_resolved = bundle_root.resolve()
    candidate = (root_resolved / relative_path).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise PathSafetyError(f"Resolved path {candidate} escapes bundle root {root_resolved}") from exc
    return candidate
