"""User-facing errors and command suggestions."""

from __future__ import annotations

import difflib


class UserError(Exception):
    """An expected error that should be shown without a traceback."""


def suggestion(value: str, choices: list[str]) -> str | None:
    matches = difflib.get_close_matches(value, choices, n=1, cutoff=0.55)
    return matches[0] if matches else None


def render_error(message: str, usage: str, example: str | None = None,
                 extra: str | None = None) -> str:
    lines = [f"Error: {message}"]
    if extra:
        lines.extend(["", extra])
    lines.extend(["", "Usage:", f"  {usage}"])
    if example:
        lines.extend(["", "Example:", f"  {example}"])
    return "\n".join(lines)
