"""Cross-platform path safety validation for local file and folder operations."""
from pathlib import Path
import platform
from typing import Literal

_SENSITIVE_UNIX_PREFIXES = (
    Path("/System"),
    Path("/etc"),
    Path("/private/etc"),
    Path("/usr"),
    Path("/bin"),
    Path("/sbin"),
    Path("/Library/System"),
)

_SENSITIVE_WINDOWS_PARTS = {
    "windows",
    "program files",
    "program files (x86)",
    "system32",
}


def _is_sensitive_system_path(resolved: Path) -> bool:
    if platform.system() == "Windows":
        parts = [p.lower() for p in resolved.parts]
        if len(parts) >= 2 and parts[1] in _SENSITIVE_WINDOWS_PARTS:
            return True
        return False
    for prefix in _SENSITIVE_UNIX_PREFIXES:
        try:
            if resolved == prefix or resolved.is_relative_to(prefix):
                return True
        except ValueError:
            continue
    return False


def validate_user_path(
    raw: str,
    *,
    kind: Literal["file", "dir", "write_file"],
    allowed_exts: tuple[str, ...] = (),
    base_dir: Path | None = None,
) -> Path:
    """Validate and resolve a user-supplied filesystem path safely."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Path is required")
    if "\x00" in raw:
        raise ValueError("Invalid characters in path")

    cleaned = raw.strip()
    candidate = Path(cleaned).expanduser()
    if not candidate.is_absolute() and base_dir is not None:
        if ".." in Path(cleaned).parts:
            raise ValueError("Relative path traversal is not allowed")
        candidate = base_dir / candidate

    resolved = candidate.resolve()

    if allowed_exts:
        normalized_exts = tuple(ext.lower() for ext in allowed_exts)
        if resolved.suffix.lower() not in normalized_exts:
            raise ValueError(f"Unsupported file type. Allowed: {', '.join(normalized_exts)}")

    if kind == "write_file":
        if _is_sensitive_system_path(resolved):
            raise ValueError("Writing to protected system directories is not allowed")
        if resolved.exists() and resolved.is_dir():
            raise ValueError("Target path is a directory, not a file")
    elif kind == "file":
        if not resolved.is_file():
            raise ValueError(f"File not found: {resolved.name}")
    elif kind == "dir":
        if not resolved.is_dir():
            raise ValueError("Folder not found")
    else:
        raise ValueError(f"Unsupported path kind: {kind}")

    return resolved
