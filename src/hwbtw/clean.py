"""Conservative cleanup for known generated output paths."""

from __future__ import annotations

import json
from pathlib import Path

TEMP_SUFFIXES = {".aux", ".bcf", ".blg", ".fdb_latexmk", ".fls", ".idx", ".ilg", ".ind",
                 ".lof", ".log", ".lot", ".nav", ".out", ".run.xml", ".snm", ".synctex.gz",
                 ".toc", ".vrb", ".xdv"}
SOURCE_SUFFIXES = {".md", ".qmd", ".tex"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".tif", ".tiff"}


def _files_under(folder: Path, suffixes: set[str]) -> list[Path]:
    if not folder.is_dir():
        return []
    return [path for path in folder.rglob("*")
            if (path.is_file() or path.is_symlink())
            and any(path.name.lower().endswith(suffix) for suffix in suffixes)
            and path.suffix.lower() not in SOURCE_SUFFIXES
            and path.suffix.lower() not in IMAGE_SUFFIXES]


def _manifest_svgs(root: Path) -> list[Path]:
    manifest = root / "build" / ".hwbtw-generated-svg.json"
    try:
        values = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    paths: list[Path] = []
    for value in values:
        path = (root / value).resolve()
        generated_root = (root / "assets" / "diagrams" / "svg").resolve()
        if path.parent == generated_root and path.suffix.lower() == ".svg" and path.is_file():
            paths.append(path)
    return paths


def _prune_empty(folder: Path, stop: Path) -> None:
    for directory in sorted((p for p in folder.rglob("*") if p.is_dir()),
                            key=lambda p: len(p.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass
    for directory in (folder, *folder.parents):
        if directory == stop.parent or not directory.is_relative_to(stop):
            break
        try:
            directory.rmdir()
        except OSError:
            break


def clean(root: Path, *, all_outputs: bool = False, confirmed: bool = False) -> list[str]:
    targets: list[Path] = []
    build_dir = root / "build"
    if all_outputs:
        for folder in (build_dir / "pdf", build_dir / "html", build_dir / "quarto"):
            targets.extend(_files_under(folder, {".pdf", ".html"}))
        targets.extend(_files_under(build_dir / "tmp", TEMP_SUFFIXES))
        targets.extend(_manifest_svgs(root))
        manifest = build_dir / ".hwbtw-generated-svg.json"
        if manifest.is_file():
            targets.append(manifest)
    else:
        temp = build_dir / "tmp"
        targets.extend(_files_under(temp, TEMP_SUFFIXES))
    targets = list(dict.fromkeys(target for target in targets if target.exists()))
    names = [str(target.relative_to(root)) for target in targets]
    if not targets:
        print("Nothing to clean.")
        return []
    print("Generated paths selected for removal:")
    for name in names:
        print(f"  {name}")
    if not confirmed:
        print("\nDry run only. Pass --yes to confirm removal.")
        return names
    for target in targets:
        if target.is_symlink() or target.is_file():
            target.unlink()
    for folder in (build_dir / "pdf", build_dir / "html", build_dir / "quarto", build_dir / "tmp"):
        if folder.is_dir():
            _prune_empty(folder, build_dir)
    print("Cleaned generated files.")
    return names
