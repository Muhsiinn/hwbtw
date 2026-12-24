"""Safe subprocess helpers."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .errors import UserError

PACMAN_PACKAGES = {
    "quarto": "quarto-cli",
    "latexmk": "texlive-binextra",
    "pdflatex": "texlive-bin texlive-latex texlive-latexrecommended texlive-pictures",
    "xelatex": "texlive-bin texlive-latex texlive-latexrecommended texlive-pictures texlive-xetex",
    "lualatex": "texlive-bin texlive-latex texlive-latexrecommended texlive-pictures texlive-luatex",
    "pdf2svg": "pdf2svg",
    "pandoc": "pandoc-cli",
}


def require_tool(name: str, purpose: str) -> str:
    found = shutil.which(name)
    if not found:
        packages = PACMAN_PACKAGES.get(name, name)
        raise UserError(f"Missing dependency '{name}' required for {purpose}.\n"
                        f"Install it with: sudo pacman -S {packages}")
    return found


def run_checked(args: list[str], *, cwd: Path | None = None) -> None:
    try:
        result = subprocess.run(args, cwd=cwd, check=False)
    except OSError as exc:
        raise UserError(f"Could not start {args[0]}: {exc}") from None
    if result.returncode:
        raise UserError(f"Command failed with exit code {result.returncode}: {args[0]}")
