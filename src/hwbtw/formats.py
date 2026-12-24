"""Document format and standalone TikZ detection."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .errors import UserError

SUPPORTED = {".md": "Markdown", ".qmd": "Quarto", ".tex": "LaTeX"}
IGNORED_SOURCE_DIRS = {".git", ".venv", "venv", ".cache", ".local", ".npm", ".cargo", ".tox",
                       "build", "dist", "target", "vendor", "node_modules", "templates",
                       "__pycache__", ".pytest_cache", ".mypy_cache"}


def document_sources(root: Path, suffix: str) -> list[Path]:
    found: list[Path] = []
    for current, directories, files in os.walk(root):
        directories[:] = [name for name in directories
                          if name not in IGNORED_SOURCE_DIRS and not name.startswith(".")]
        for name in files:
            if not name.lower().endswith(suffix):
                continue
            if suffix == ".md" and name.lower() == "readme.md":
                continue
            found.append(Path(current) / name)
    return found


def detect_format(path: Path, *, operation: str = "build") -> str:
    fmt = SUPPORTED.get(path.suffix.lower())
    if fmt is None:
        raise UserError(f"Unsupported file type '{path.suffix or '(none)'}'. Supported formats: .md, .qmd, .tex.\n"
                        f"Usage: hwbtw {operation} <file>\n"
                        f"Example: hwbtw {operation} notes.qmd")
    if not path.is_file():
        raise UserError(f"File not found: {path}")
    return fmt


def is_standalone_tikz(path: Path) -> bool:
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    has_standalone_class = re.search(r"\\documentclass(?:\[[^]]*\])?\s*\{standalone\}", source)
    has_tikz_picture = re.search(r"\\begin\s*\{\s*tikzpicture\s*\}", source)
    return bool(has_standalone_class and has_tikz_picture)
