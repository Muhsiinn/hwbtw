"""Create a minimal, format-aware document project."""

from __future__ import annotations

from pathlib import Path

from .formats import document_sources

FORMATS = ("md", "qmd", "tex")

STARTERS = {
    "md": "# {project}\n\nWrite notes in Markdown.\n",
    "qmd": "---\ntitle: \"{project}\"\n---\n\n# Overview\n\nStart writing here.\n",
    "tex": "\\documentclass{{article}}\n\\input{{templates/latex/preamble.tex}}\n\\title{{{project}}}\n\\author{{}}\n\\date{{\\today}}\n\\begin{{document}}\n\\maketitle\n\\section{{Overview}}\nStart writing here.\n\\end{{document}}\n",
}

QUARTO_CONFIG = """project:
  output-dir: build/quarto
format:
  html: default
  pdf:
    include-in-header: templates/latex/preamble.tex
"""

LATEX_PREAMBLE = r"""% Shared packages for mathematical notes and TikZ diagrams.
\usepackage{iftex}
\ifPDFTeX
  \usepackage[T1]{fontenc}
\fi
\usepackage{amsmath,amssymb,mathtools}
\usepackage{graphicx}
\usepackage{tikz}
\usetikzlibrary{positioning,arrows.meta,shapes.geometric,calc,graphs,quotes}
"""

TIKZ_TEMPLATE = r"""\documentclass[tikz,border=2pt]{standalone}
\input{preamble.tex}
\begin{document}
\begin{tikzpicture}
  \node[draw,circle] (a) {$v_1$};
  \node[draw,circle,right=of a] (b) {$v_2$};
  \draw[-{Stealth}] (a) -- (b);
\end{tikzpicture}
\end{document}
"""


def initialize(root: Path, selected: set[str]) -> tuple[list[str], list[str]]:
    created: list[str] = []
    skipped: list[str] = []

    def mkdir(relative: str) -> None:
        target = root / relative
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created.append(relative + "/")

    def write(relative: str, content: str) -> None:
        target = root / relative
        if target.exists():
            skipped.append(relative)
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(relative)

    present = {fmt for fmt, suffix in (("md", ".md"), ("qmd", ".qmd"), ("tex", ".tex"))
               if document_sources(root, suffix)}
    project = root.name.replace("_", " ").replace("-", " ").title()

    write("README.md", f"# {project}\n\nDocuments managed with hwbtw. Run `hwbtw help` for commands.\n")
    write(".gitignore", "build/\nlogs/\n")
    mkdir("assets/images")

    if "md" in selected:
        mkdir("assets/images")
        if "md" not in present:
            write("notes.md", STARTERS["md"].format(project=project))
        else:
            skipped.append("notes.md (Markdown source already exists)")

    if "qmd" in selected:
        mkdir("assets/diagrams/src")
        mkdir("assets/diagrams/svg")
        mkdir("templates/latex")
        mkdir("build/html")
        mkdir("build/pdf")
        mkdir("build/tmp")
        write("templates/latex/preamble.tex", LATEX_PREAMBLE)
        write("_quarto.yml", QUARTO_CONFIG)
        if "qmd" not in present:
            write("notes.qmd", STARTERS["qmd"].format(project=project))
        else:
            skipped.append("notes.qmd (Quarto source already exists)")

    if "tex" in selected:
        mkdir("assets/diagrams/src")
        mkdir("assets/diagrams/svg")
        mkdir("templates/latex")
        mkdir("build/pdf")
        mkdir("build/tmp")
        write("templates/latex/preamble.tex", LATEX_PREAMBLE)
        write("templates/latex/tikz-standalone.tex", TIKZ_TEMPLATE)
        if "tex" not in present:
            write("notes.tex", STARTERS["tex"].format(project=project))
        else:
            skipped.append("notes.tex (LaTeX source already exists)")

    return created, skipped
