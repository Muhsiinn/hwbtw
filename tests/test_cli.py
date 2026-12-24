from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hwbtw import backends
from hwbtw.cli import main
from hwbtw.clean import clean
from hwbtw.init_project import initialize


class InitTests(unittest.TestCase):
    def test_mixed_initialization_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "graph-theory"
            root.mkdir()
            first = initialize(root, {"qmd", "tex"})
            self.assertIn("notes.qmd", first[0])
            self.assertIn("notes.tex", first[0])
            self.assertTrue((root / "_quarto.yml").exists())
            self.assertTrue((root / "templates/latex/tikz-standalone.tex").exists())
            preamble = (root / "templates/latex/preamble.tex").read_text()
            self.assertIn("\\ifPDFTeX", preamble)
            self.assertLess(preamble.index("\\ifPDFTeX"), preamble.index("\\usepackage[T1]{fontenc}"))
            second = initialize(root, {"qmd", "tex"})
            self.assertNotIn("notes.qmd", second[0])
            self.assertEqual((root / "notes.qmd").read_text(),
                             '---\ntitle: "Graph Theory"\n---\n\n# Overview\n\nStart writing here.\n')

    def test_existing_sources_and_configuration_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "custom.md").write_text("mine\n")
            (root / "_quarto.yml").write_text("project: custom\n")
            initialize(root, {"md", "qmd"})
            self.assertFalse((root / "notes.md").exists())
            self.assertEqual((root / "_quarto.yml").read_text(), "project: custom\n")
            self.assertEqual((root / "custom.md").read_text(), "mine\n")


class CliTests(unittest.TestCase):
    def test_typo_suggestion_and_missing_argument(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as caught:
                main(["preveiw", "notes.qmd"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("Did you mean 'preview'?", err.getvalue())

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                main(["build"])
        self.assertIn("Missing required argument <file>", err.getvalue())

    def test_unknown_init_option_is_not_ignored(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as caught:
                main(["init", "--unknown"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("Unknown option '--unknown'", err.getvalue())
        self.assertIn("Available options:", err.getvalue())

    def test_backend_arguments_require_separator_and_are_forwarded(self) -> None:
        with patch("hwbtw.cli.build") as build:
            self.assertEqual(main(["build", "notes.qmd", "--", "--to", "html"]), 0)
        self.assertEqual(build.call_args.kwargs["extra_args"], ["--to", "html"])


class BuildTests(unittest.TestCase):
    def test_latex_build_preserves_spaces_and_uses_build_directories(self) -> None:
        with tempfile.TemporaryDirectory(prefix="hwbtw space ") as temp:
            root = Path(temp)
            source = root / "notes with spaces.tex"
            source.write_text("\\documentclass{article}\\begin{document}ok\\end{document}\n")
            with patch("pathlib.Path.cwd", return_value=root), \
                    patch("hwbtw.backends.require_tool", side_effect=lambda name, purpose: "/usr/bin/" + name), \
                    patch("hwbtw.backends.run_checked") as run:
                output = backends.build(source)
            self.assertEqual(output, root / "build/pdf/notes with spaces.pdf")
            command = run.call_args.args[0]
            self.assertIn(str(source), command)
            self.assertTrue(any(part.startswith("-auxdir=") and "build/tmp/tex" in part for part in command))

    def test_quarto_arguments_and_standalone_tikz_svg_dispatch(self) -> None:
        with tempfile.TemporaryDirectory(prefix="hwbtw space ") as temp:
            root = Path(temp)
            source = root / "notes with spaces.qmd"
            source.write_text("# hi\n")
            with patch("pathlib.Path.cwd", return_value=root), \
                    patch("hwbtw.backends.require_tool", return_value="/usr/bin/quarto"), \
                    patch("hwbtw.backends.run_checked") as run:
                backends.build(source, extra_args=["--to", "html"])
            self.assertEqual(run.call_args.args[0][-2:], ["--to", "html"])
            self.assertIn(str(source), run.call_args.args[0])

            (root / "_quarto.yml").write_text("project:\n  output-dir: custom-output\n")
            with patch("pathlib.Path.cwd", return_value=root), \
                    patch("hwbtw.backends.require_tool", return_value="/usr/bin/quarto"), \
                    patch("hwbtw.backends.run_checked") as run:
                backends.build(source)
            self.assertNotIn("--output-dir", run.call_args.args[0])

            diagram = root / "graph.tex"
            diagram.write_text("\\documentclass[tikz,border=2pt]{standalone}\n"
                               "\\begin{document}\\begin{tikzpicture}\\node{v};"
                               "\\end{tikzpicture}\\end{document}\n")
            with patch("pathlib.Path.cwd", return_value=root), \
                    patch("hwbtw.backends.require_tool", side_effect=lambda name, purpose: "/usr/bin/" + name), \
                    patch("hwbtw.backends.run_checked") as run, \
                    patch("hwbtw.tikz.require_tool", return_value="/usr/bin/pdf2svg"), \
                    patch("hwbtw.tikz.run_checked") as svg_run:
                backends.build(diagram)
            self.assertEqual(svg_run.call_args.args[0][0], "/usr/bin/pdf2svg")
            self.assertTrue((root / "build/.hwbtw-generated-svg.json").exists())


class CleanTests(unittest.TestCase):
    def test_dry_run_preserves_outputs_and_confirmed_clean_preserves_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "build/tmp").mkdir(parents=True)
            (root / "build/tmp/notes.aux").write_text("aux")
            (root / "build/tmp/notes.tex").write_text("source inside build")
            (root / "build/pdf/original.png").parent.mkdir(parents=True)
            (root / "build/pdf/original.png").write_bytes(b"image")
            (root / "build/pdf/notes.pdf").write_bytes(b"generated")
            (root / "notes.tex").write_text("source")
            clean(root, confirmed=False)
            self.assertTrue((root / "build/tmp/notes.aux").exists())
            clean(root, confirmed=True)
            self.assertFalse((root / "build/tmp/notes.aux").exists())
            self.assertTrue((root / "build/tmp/notes.tex").exists())
            self.assertEqual((root / "notes.tex").read_text(), "source")
            clean(root, all_outputs=True, confirmed=True)
            self.assertFalse((root / "build/pdf/notes.pdf").exists())
            self.assertEqual((root / "build/pdf/original.png").read_bytes(), b"image")
            self.assertEqual((root / "build/tmp/notes.tex").read_text(), "source inside build")


@unittest.skipUnless(shutil.which("pandoc"), "Pandoc is needed for the Markdown preview server")
class MarkdownPreviewTests(unittest.TestCase):
    def test_markdown_output_includes_reload_and_relative_resource_support(self) -> None:
        from hwbtw import preview as preview_module

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "note.md"
            source.write_text("# Original\n\n![diagram](diagram.svg)\n")
            html = preview_module._render_markdown_html(source, shutil.which("pandoc"))
            self.assertIn("Original", html)
            self.assertIn("diagram.svg", html)
            self.assertIn("location.reload()", html)


class ProcessTests(unittest.TestCase):
    def test_preview_child_process_is_terminated_as_a_group(self) -> None:
        from hwbtw.preview import _stop_process

        process = subprocess.Popen(["python3", "-c", "import time; time.sleep(30)"], start_new_session=True)
        _stop_process(process)
        self.assertIsNotNone(process.poll())


if __name__ == "__main__":
    unittest.main()
