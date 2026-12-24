"""Standalone TikZ diagram export helpers."""

from __future__ import annotations

import json
from pathlib import Path

from .process import require_tool, run_checked


def export_svg(pdf: Path, source: Path, root: Path) -> Path:
    pdf2svg = require_tool("pdf2svg", "exporting standalone TikZ diagrams to SVG")
    output_dir = root / "assets" / "diagrams" / "svg"
    output_dir.mkdir(parents=True, exist_ok=True)
    svg = output_dir / f"{source.stem}.svg"
    run_checked([pdf2svg, str(pdf), str(svg)])

    manifest = root / "build" / ".hwbtw-generated-svg.json"
    generated: list[str] = []
    if manifest.exists():
        try:
            generated = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            generated = []
    relative = str(svg.relative_to(root))
    if relative not in generated:
        generated.append(relative)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(generated, indent=2) + "\n", encoding="utf-8")
    return svg
