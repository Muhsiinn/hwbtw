"""Report detected project formats and local capabilities."""

from __future__ import annotations

import shutil
from pathlib import Path

from .formats import document_sources


TOOLS = ("quarto", "latexmk", "pdflatex", "xelatex", "lualatex", "pdf2svg", "pandoc", "xdg-open")


def _mark(value: bool) -> str:
    return "[x]" if value else "[ ]"


def report(root: Path) -> None:
    formats = {
        "Markdown": bool(document_sources(root, ".md")),
        "Quarto": bool(document_sources(root, ".qmd")),
        "LaTeX": bool(document_sources(root, ".tex")),
    }
    tools = {name: shutil.which(name) is not None for name in TOOLS}
    print("hwbtw project status\n")
    print(f"Project: {root.name}\n")
    print("Formats:")
    for name, found in formats.items():
        print(f"  {_mark(found)} {name}")
    print("\nConfiguration:")
    for name, path in (("Quarto", root / "_quarto.yml"),
                       ("LaTeX preamble", root / "templates" / "latex" / "preamble.tex")):
        print(f"  {_mark(path.exists())} {name}")
    print("\nDependencies:")
    for name in TOOLS:
        print(f"  {_mark(tools[name])} {name}")
    print("\nPreview:")
    print(f"  {_mark(tools['quarto'])} Quarto preview" + ("" if tools["quarto"] else " (requires Quarto)"))
    viewer = tools["xdg-open"] or any(shutil.which(name) for name in ("zathura", "okular", "evince", "atril"))
    tex_preview = tools["latexmk"] and any(tools[x] for x in ("pdflatex", "xelatex", "lualatex")) and viewer
    print(f"  {_mark(tex_preview)} LaTeX continuous preview" + ("" if tex_preview else " (requires latexmk, a TeX engine, and a PDF viewer)"))
    markdown_preview = tools["pandoc"] and viewer
    print(f"  {_mark(markdown_preview)} Markdown browser preview" + ("" if markdown_preview else " (requires Pandoc and a browser opener)"))
    images = (root / "assets" / "images").is_dir()
    diagrams = (root / "assets" / "diagrams").is_dir()
    print("\nAssets:")
    print(f"  {_mark(images)} Images")
    print(f"  {_mark(diagrams)} TikZ diagrams")
    build = root / "build"
    print("\nBuild:")
    tex_ready = tools["latexmk"] and any(tools[x] for x in ("pdflatex", "xelatex", "lualatex"))
    print(f"  {_mark(tex_ready)} PDF (LaTeX)" + ("" if tex_ready else " (requires latexmk and a TeX engine)"))
    print(f"  {_mark(tools['quarto'])} Quarto render" + ("" if tools["quarto"] else " (requires Quarto)"))
    print(f"  {_mark(tools['pandoc'])} Markdown export" + ("" if tools["pandoc"] else " (requires Pandoc)"))
    print(f"  {_mark(build.is_dir())} Build directory")

