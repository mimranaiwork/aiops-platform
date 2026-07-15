"""
File system integration.

Provides safe helpers for opening/reading logs and files that live under the
platform's managed directories (LOG_WATCH_DIR / UPLOADS_DIR). Paths are
resolved and validated to stay inside those directories to avoid path
traversal outside the intended sandbox.
"""
import logging
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_ALLOWED_ROOTS = [Path(settings.LOG_WATCH_DIR).resolve(), Path(settings.UPLOADS_DIR).resolve()]


class FileServiceError(RuntimeError):
    pass


def _validate_path(path_str: str) -> Path:
    candidate = Path(path_str).resolve()
    if not any(str(candidate).startswith(str(root)) for root in _ALLOWED_ROOTS):
        raise FileServiceError(
            f"Path '{path_str}' is outside the allowed directories: "
            f"{[str(r) for r in _ALLOWED_ROOTS]}"
        )
    return candidate


def read_file(path_str: str) -> str:
    """Read a text file (log, config, csv, etc.) bounded by MAX_FILE_READ_BYTES."""
    path = _validate_path(path_str)
    if not path.is_file():
        raise FileServiceError(f"File not found: {path}")

    with open(path, "rb") as f:
        raw = f.read(settings.MAX_FILE_READ_BYTES)
    try:
        return raw.decode("utf-8", errors="replace")
    except Exception as exc:  # pragma: no cover - defensive
        raise FileServiceError(f"Could not decode file {path}: {exc}") from exc


def tail_file(path_str: str, lines: int = 200) -> str:
    """Return the last N lines of a file — useful for large rotating logs."""
    path = _validate_path(path_str)
    if not path.is_file():
        raise FileServiceError(f"File not found: {path}")

    with open(path, "r", errors="replace") as f:
        all_lines = f.readlines()
    return "".join(all_lines[-lines:])


def list_directory(dir_str: str | None = None, pattern: str = "*") -> list[str]:
    """List files in LOG_WATCH_DIR (default) or another allowed directory."""
    base = Path(dir_str).resolve() if dir_str else Path(settings.LOG_WATCH_DIR).resolve()
    _validate_path(str(base))
    if not base.is_dir():
        raise FileServiceError(f"Not a directory: {base}")
    return sorted(str(p) for p in base.glob(pattern) if p.is_file())


def search_pattern(path_str: str, needle: str, case_sensitive: bool = False) -> list[str]:
    """Return matching lines from a file containing `needle` (e.g. 'ERROR', 'Traceback')."""
    content = read_file(path_str)
    haystack_lines = content.splitlines()
    if case_sensitive:
        return [line for line in haystack_lines if needle in line]
    needle_lower = needle.lower()
    return [line for line in haystack_lines if needle_lower in line.lower()]
