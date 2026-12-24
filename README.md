# hwbtw

`hwbtw` is a terminal-first workflow for Markdown, Quarto, LaTeX, and TikZ documents.

## Install

With Python 3.10 or newer:

```sh
ln -s "$PWD/bin/hwbtw" "$HOME/.local/bin/hwbtw"
```

The launcher resolves the checkout path, so it can be used from any working directory.
`~/.local/bin` must be on `PATH`. For development, run `PYTHONPATH=src python -m hwbtw`.

## Quick start

```sh
mkdir graph-theory && cd graph-theory
hwbtw init -qmd -tex
hwbtw build notes.qmd
hwbtw preview notes.tex
hwbtw status
```

Run `hwbtw help` or `hwbtw <command> --help` for command details.

## Optional tools

- Quarto for `.qmd` rendering and preview.
- `latexmk` and a TeX engine (`pdflatex`, `xelatex`, or `lualatex`) for `.tex`.
- `pdf2svg` to turn standalone TikZ documents into SVG.
- Pandoc to render Markdown previews and optional exports.
- `xdg-open` or a PDF viewer for opening generated PDFs.

On Arch Linux, install only the tools you plan to use:

```sh
sudo pacman -S quarto-cli                 # Quarto
sudo pacman -S pandoc-cli                 # Markdown preview/export
sudo pacman -S texlive-bin texlive-binextra texlive-latex texlive-latexrecommended texlive-latexextra texlive-pictures
sudo pacman -S pdf2svg                    # standalone TikZ SVG export
```

Add `texlive-xetex` or `texlive-luatex` if you need those engines. `hwbtw status`
reports which commands are available on this machine.

## Output and safety

Generated output goes under `build/`; TeX auxiliary files go under `build/tmp/`.
`hwbtw clean` previews its deletion plan. Use `--yes` to confirm removal.
Initialization never overwrites an existing file or configuration.
