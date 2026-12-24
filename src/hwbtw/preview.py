"""Foreground preview runtimes."""

from __future__ import annotations

import http.server
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import webbrowser
from functools import partial
from pathlib import Path

from .backends import ENGINES
from .errors import UserError
from .formats import detect_format, is_standalone_tikz
from .process import require_tool
from .tikz import export_svg


def _stop_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGINT)
        process.wait(timeout=4)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def _run_attached(command: list[str], *, cwd: Path | None = None) -> None:
    try:
        process = subprocess.Popen(command, cwd=cwd, start_new_session=True)
    except OSError as exc:
        raise UserError(f"Could not start {command[0]}: {exc}") from None
    try:
        code = process.wait()
    except KeyboardInterrupt:
        _stop_process(process)
        print("\nPreview stopped.")
        return
    if code:
        raise UserError(f"Preview command exited with code {code}: {command[0]}")


def _pdf_viewer_command(pdf: Path) -> list[str] | None:
    for name in ("zathura", "okular", "evince", "atril"):
        path = shutil.which(name)
        if path:
            return [path, str(pdf)]
    opener = shutil.which("xdg-open")
    return [opener, str(pdf)] if opener else None


def _has_open_pdf(pdf: Path) -> bool:
    proc = Path("/proc")
    if not proc.exists():
        return False
    expected = str(pdf.resolve()).encode()
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if expected in (entry / "cmdline").read_bytes().split(b"\0"):
                return True
        except OSError:
            continue
    return False


def _preview_tex(path: Path, engine: str, extra_args: list[str] | None = None) -> None:
    if engine not in ENGINES:
        raise UserError(f"Unsupported TeX engine '{engine}'. Choose pdflatex, xelatex, or lualatex.")
    latexmk = require_tool("latexmk", "previewing LaTeX documents")
    require_tool(engine, f"previewing LaTeX documents with {engine}")
    root = Path.cwd()
    source = path.resolve()
    diagram = is_standalone_tikz(source)
    output_dir = (root / "build" / "pdf").resolve()
    aux_dir = (root / "build" / "tmp" / "tex").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    aux_dir.mkdir(parents=True, exist_ok=True)
    pdf = output_dir / f"{source.stem}.pdf"
    if diagram:
        require_tool("pdf2svg", "watching standalone TikZ diagrams")
    command = [latexmk, ENGINES[engine], "-pvc", "-cd", f"-outdir={output_dir}",
               f"-auxdir={aux_dir}", "-interaction=nonstopmode", "-file-line-error",
               str(source), *(extra_args or [])]
    try:
        process = subprocess.Popen(command, start_new_session=True)
    except OSError as exc:
        raise UserError(f"Could not start latexmk: {exc}") from None

    viewer: subprocess.Popen[bytes] | None = None
    last_pdf_mtime: int | None = None
    viewer_started = False
    try:
        while process.poll() is None:
            if pdf.exists():
                mtime = pdf.stat().st_mtime_ns
                if mtime != last_pdf_mtime:
                    if diagram:
                        export_svg(pdf, source, root)
                    last_pdf_mtime = mtime
                if not viewer_started and not _has_open_pdf(pdf):
                    viewer_command = _pdf_viewer_command(pdf)
                    if viewer_command:
                        viewer = subprocess.Popen(viewer_command, start_new_session=True,
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        viewer_started = True
                    else:
                        print(f"PDF created at {pdf}; install a PDF viewer to open it automatically.")
                        viewer_started = True
            time.sleep(0.25)
        code = process.returncode
    except KeyboardInterrupt:
        _stop_process(process)
        if viewer and viewer.poll() is None:
            _stop_process(viewer)
        print("\nPreview stopped.")
        return
    except UserError:
        _stop_process(process)
        if viewer and viewer.poll() is None:
            _stop_process(viewer)
        raise
    if viewer and viewer.poll() is None:
        _stop_process(viewer)
    if code:
        raise UserError(f"latexmk preview exited with code {code}.")


def _render_markdown_html(source: Path, pandoc: str, extra_args: list[str] | None = None) -> str:
    try:
        result = subprocess.run([pandoc, str(source), "--from", "markdown", "--to", "html5",
                                 "--standalone", "--resource-path", str(source.parent), *(extra_args or [])],
                                capture_output=True, check=False)
    except OSError as exc:
        raise UserError(f"Could not start Pandoc: {exc}") from None
    if result.returncode:
        message = result.stderr.decode(errors="replace")[-3000:]
        raise UserError(message or "Pandoc could not render the Markdown document.")
    html = result.stdout.decode("utf-8", errors="replace")
    script = """<script>
let seen = null;
setInterval(async () => {
  try {
    const data = await (await fetch('/__hwbtw_version', {cache:'no-store'})).json();
    if (seen !== null && data.mtime !== seen) location.reload();
    seen = data.mtime;
  } catch (_) {}
}, 800);
</script>"""
    return html.replace("</body>", script + "</body>")


def _preview_markdown(path: Path, extra_args: list[str] | None = None) -> None:
    pandoc = require_tool("pandoc", "rendering Markdown previews")
    source = path.resolve()
    source_dir = source.parent

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.split("?", 1)[0] == "/__hwbtw_version":
                payload = json.dumps({"mtime": source.stat().st_mtime_ns}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if self.path.split("?", 1)[0] in {"/", "/index.html"}:
                try:
                    html = _render_markdown_html(source, pandoc, extra_args)
                except UserError as exc:
                    self.send_error(500, str(exc))
                    return
                body = html.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def log_message(self, fmt: str, *args: object) -> None:
            print("[markdown] " + (fmt % args))

    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(source_dir)))
    except OSError as exc:
        raise UserError(f"Could not start the local Markdown preview server: {exc}") from None
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Markdown preview: {url}  (Ctrl+C to stop)")
    try:
        if not webbrowser.open(url):
            print(f"Open this URL in a browser: {url}")
    except webbrowser.Error:
        print(f"Open this URL in a browser: {url}")
    try:
        server.serve_forever(poll_interval=0.4)
    except KeyboardInterrupt:
        print("\nPreview stopped.")
    finally:
        server.shutdown()
        server.server_close()


def preview(path: Path, *, engine: str = "pdflatex", extra_args: list[str] | None = None) -> None:
    fmt = detect_format(path, operation="preview")
    source = path.resolve()
    if fmt != "LaTeX" and engine != "pdflatex":
        raise UserError("--engine applies only to LaTeX documents.")
    key = hashlib.sha256(f"{fmt}:{source}".encode()).hexdigest()[:20]
    lock_path = Path(tempfile.gettempdir()) / f"hwbtw-preview-{os.getuid()}-{key}.lock"
    with lock_path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise UserError(f"A {fmt} preview is already running for {source}.") from None
        if fmt == "Quarto":
            quarto = require_tool("quarto", "previewing Quarto documents")
            _run_attached([quarto, "preview", str(source), *(extra_args or [])])
        elif fmt == "LaTeX":
            _preview_tex(source, engine, extra_args)
        elif fmt == "Markdown":
            _preview_markdown(source, extra_args)
