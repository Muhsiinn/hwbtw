"""Format-specific build commands."""

from __future__ import annotations

import re
from pathlib import Path

from .errors import UserError
from .formats import detect_format, is_standalone_tikz
from .process import require_tool, run_checked
from .tikz import export_svg

ENGINES = {"pdflatex": "-pdf", "xelatex": "-pdfxe", "lualatex": "-pdflua"}


def build(path: Path, *, engine: str = "pdflatex", extra_args: list[str] | None = None,
          markdown_export: str | None = None) -> Path | None:
    fmt = detect_format(path)
    root = Path.cwd()
    source = path.resolve()
    extra_args = extra_args or []

    if fmt != "LaTeX" and engine != "pdflatex":
        raise UserError("--engine applies only to LaTeX documents.")
    if fmt != "Markdown" and markdown_export is not None:
        raise UserError("--export applies only to Markdown documents.")

    if fmt == "Quarto":
        quarto = require_tool("quarto", "building Quarto documents")
        project_root = next((parent for parent in (source.parent, *source.parents)
                             if (parent / "_quarto.yml").is_file()
                             or (parent / "_quarto.yaml").is_file()), root)
        output = (project_root / "build" / "quarto").resolve()
        command = [quarto, "render", str(source)]
        config = next((parent / name for parent in (source.parent, *source.parents)
                       for name in ("_quarto.yml", "_quarto.yaml") if (parent / name).is_file()), None)
        has_output_dir = config is not None and re.search(
            r"(?m)^\s*output-dir\s*:", config.read_text(encoding="utf-8")
        ) is not None
        if not has_output_dir:
            output.mkdir(parents=True, exist_ok=True)
            command.extend(["--output-dir", str(output)])
        command.extend(extra_args)
        run_checked(command)
        return output

    if fmt == "LaTeX":
        if engine not in ENGINES:
            raise UserError(f"Unsupported TeX engine '{engine}'. Choose pdflatex, xelatex, or lualatex.")
        latexmk = require_tool("latexmk", "building LaTeX documents")
        require_tool(engine, f"building LaTeX documents with {engine}")
        output_dir = (root / "build" / "pdf").resolve()
        aux_dir = (root / "build" / "tmp" / "tex").resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        aux_dir.mkdir(parents=True, exist_ok=True)
        command = [latexmk, ENGINES[engine], "-cd", f"-outdir={output_dir}",
                   f"-auxdir={aux_dir}", "-interaction=nonstopmode", "-file-line-error",
                   str(source), *extra_args]
        run_checked(command)
        pdf = output_dir / f"{source.stem}.pdf"
        if is_standalone_tikz(source):
            export_svg(pdf, source, root)
        return pdf

    if fmt == "Markdown":
        if markdown_export is None:
            raise UserError("Plain Markdown has no mandatory build output.\n"
                            "Usage: hwbtw build <file> --export {html,docx,pdf}\n"
                            "Examples: hwbtw build notes.md --export html; hwbtw preview notes.md\n"
                            "Install Pandoc to enable Markdown exports.")
        pandoc = require_tool("pandoc", "exporting Markdown")
        if markdown_export not in {"html", "docx", "pdf"}:
            raise UserError("Unsupported Markdown export format. Choose html, docx, or pdf.")
        output_dir = (root / "build" / markdown_export).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / f"{source.stem}.{markdown_export}"
        run_checked([pandoc, str(source), "-o", str(output), *extra_args])
        return output

    raise UserError(f"No build backend for {fmt}.")
