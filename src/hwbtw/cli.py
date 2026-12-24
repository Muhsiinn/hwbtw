"""Command-line interface for hwbtw."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .backends import build
from .clean import clean
from .errors import UserError, render_error, suggestion
from .init_project import FORMATS, initialize
from .preview import preview
from .status import report

COMMANDS = ["init", "build", "preview", "clean", "status", "help"]
VALUE_CHOICES = {"--engine": ["pdflatex", "xelatex", "lualatex"],
                 "--export": ["html", "docx", "pdf"]}
EXAMPLES = {
    "init": "hwbtw init -qmd -tex",
    "build": "hwbtw build notes.qmd",
    "preview": "hwbtw preview notes.md",
    "clean": "hwbtw clean --temp",
    "status": "hwbtw status",
    "help": "hwbtw help build",
}
COMMAND_USAGES = {
    "init": "hwbtw init [-md] [-qmd] [-tex] [-all]",
    "build": "hwbtw build <file> [options] [-- backend-arguments...]",
    "preview": "hwbtw preview <file> [options] [-- backend-arguments...]",
    "clean": "hwbtw clean [--temp | --all] [--yes]",
    "status": "hwbtw status",
    "help": "hwbtw help [command]",
}


class FriendlyParser(argparse.ArgumentParser):
    command: str | None = None
    friendly_usage: str | None = None

    def __init__(self, *args: object, **kwargs: object) -> None:
        kwargs.setdefault("formatter_class", argparse.RawTextHelpFormatter)
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:
        command = self.command
        if "invalid choice:" in message and ("argument command" in message or "argument topic" in message):
            value = message.split("invalid choice:", 1)[1].split("(", 1)[0].strip().strip("'")
            choices = COMMANDS if "argument command" in message else COMMANDS[:-1]
            near = suggestion(value, choices)
            intro = f"Unknown command '{value}'." + (f"\n\nDid you mean '{near}'?" if near else "")
            if "argument command" in message:
                usage = "hwbtw <command> [options]"
                example = EXAMPLES.get(near or "help")
            else:
                usage = self._usage()
                example = EXAMPLES.get(near or command or "help")
            output = render_error(intro, usage, example)
        elif "invalid choice:" in message:
            value = message.split("invalid choice:", 1)[1].split("(", 1)[0].strip().strip("'")
            argument = message.split("argument ", 1)[1].split(":", 1)[0] if "argument " in message else "value"
            near = suggestion(value, VALUE_CHOICES.get(argument, []))
            valid = ", ".join(VALUE_CHOICES.get(argument, []))
            intro = f"Invalid value '{value}' for {argument}. Valid values: {valid or 'see the listed choices'}."
            if near:
                intro += f"\n\nDid you mean '{near}'?"
            output = render_error(intro,
                                  self._usage(), EXAMPLES.get(command or "help"))
        elif "unrecognized arguments:" in message and any(
                token.startswith("-") for token in message.split("unrecognized arguments:", 1)[1].split()):
            unknown = message.split("unrecognized arguments:", 1)[1].strip().split()[0]
            near = suggestion(unknown, ["-md", "-qmd", "-tex", "-all", "--engine", "--export", "--temp", "--all", "--yes"])
            intro = f"Unknown option '{unknown}'."
            if near:
                intro += f"\n\nDid you mean '{near}'?"
            available = ("  -qmd     Initialize Quarto support\n  -tex     Initialize LaTeX support\n"
                         "  -md      Initialize Markdown support\n  -all     Initialize all supported formats")
            output = render_error(intro, self._usage(), EXAMPLES.get(command or "help"),
                                  "Available options:\n" + available if command == "init" else None)
        elif "unrecognized arguments:" in message:
            unknown = message.split("unrecognized arguments:", 1)[1].strip()
            output = render_error(f"Unexpected argument '{unknown}'.", self._usage(), EXAMPLES.get(command or "help"))
        elif "expected one argument" in message:
            argument = message.split("argument ", 1)[1].split(":", 1)[0]
            output = render_error(f"Missing value for '{argument}'.", self._usage(), EXAMPLES.get(command or "help"))
        elif "required" in message:
            subject = "file" if command in {"build", "preview"} else "argument"
            output = render_error(f"Missing required argument <{subject}>.", self._usage(), EXAMPLES.get(command or "help"))
        else:
            output = render_error(message, self._usage(), EXAMPLES.get(command or "help"))
        self._emit(output)
        self.exit(2)

    def _usage(self) -> str:
        if self.friendly_usage:
            return self.friendly_usage
        return self.format_usage().strip().removeprefix("usage: ").replace("\n", "\n  ")

    @staticmethod
    def _emit(message: str) -> None:
        print(message, file=sys.stderr)


def _parser() -> FriendlyParser:
    parser = FriendlyParser(prog="hwbtw", description="Personal document workflow CLI",
                            formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--version", action="version", version=f"hwbtw {__version__}")
    sub = parser.add_subparsers(dest="command", parser_class=FriendlyParser)

    init = sub.add_parser("init", help="initialize document support in the current directory",
                          description="Initialize selected document formats in the current directory.",
                          epilog="Examples:\n  hwbtw init -qmd\n  hwbtw init -qmd -tex")
    init.command = "init"
    init.friendly_usage = "hwbtw init [-md] [-qmd] [-tex] [-all]"
    init.add_argument("-md", dest="md", action="store_true", help="initialize Markdown support")
    init.add_argument("-qmd", dest="qmd", action="store_true", help="initialize Quarto support")
    init.add_argument("-tex", dest="tex", action="store_true", help="initialize LaTeX support")
    init.add_argument("-all", dest="all_formats", action="store_true", help="initialize all formats")
    init.set_defaults(func=_do_init)

    for name, help_text, desc in (("build", "build a document", "Build a document based on its extension."),
                                  ("preview", "preview a document", "Preview a document with its native runtime.")):
        item = sub.add_parser(name, help=help_text, description=desc,
                              epilog=f"Examples:\n  hwbtw {name} notes.qmd\n  hwbtw {name} 'lecture notes.tex'")
        item.command = name
        item.friendly_usage = f"hwbtw {name} <file> [options] [-- backend-arguments...]"
        item.add_argument("file", help="document path")
        item.add_argument("--engine", choices=("pdflatex", "xelatex", "lualatex"), default="pdflatex",
                          help="TeX engine (default: pdflatex)")
        if name == "build":
            item.add_argument("--export", dest="markdown_export", choices=("html", "docx", "pdf"),
                              help="optional Markdown export format")
        item.set_defaults(func=_do_build if name == "build" else _do_preview)

    clean_parser = sub.add_parser("clean", help="remove generated files", description="Clean generated hwbtw output.",
                                  epilog="Examples:\n  hwbtw clean --temp --yes\n  hwbtw clean --all --yes")
    clean_parser.command = "clean"
    clean_parser.friendly_usage = "hwbtw clean [--temp | --all] [--yes]"
    group = clean_parser.add_mutually_exclusive_group()
    group.add_argument("--temp", action="store_true", help="clean temporary compilation files only (default)")
    group.add_argument("--all", action="store_true", help="clean all build outputs and generated diagram SVGs")
    clean_parser.add_argument("--yes", action="store_true", help="confirm removal after listing selected paths")
    clean_parser.set_defaults(func=_do_clean)

    status_parser = sub.add_parser("status", help="report project formats and available tools",
                                   description="Inspect documents, configuration, tools, and generated paths.",
                                   epilog="Example:\n  hwbtw status")
    status_parser.command = "status"
    status_parser.friendly_usage = "hwbtw status"
    status_parser.set_defaults(func=_do_status)

    help_parser = sub.add_parser("help", help="show help for hwbtw or a command")
    help_parser.command = "help"
    help_parser.friendly_usage = "hwbtw help [command]"
    help_parser.add_argument("topic", nargs="?", choices=COMMANDS[:-1], help="command to describe")
    help_parser.set_defaults(func=_do_help, root_parser=parser)
    return parser


def _select_formats(args: argparse.Namespace) -> set[str]:
    selected = {fmt for fmt in FORMATS if getattr(args, fmt)}
    if args.all_formats:
        selected = set(FORMATS)
    if selected:
        return selected
    if not sys.stdin.isatty():
        raise UserError("No format selected and interactive input is unavailable.\n"
                        "Usage: hwbtw init [-md] [-qmd] [-tex] [-all]\n"
                        "Example: hwbtw init -qmd -tex")
    print("Which formats should hwbtw initialize? Enter md, qmd, tex, or all (comma-separated).")
    answer = input("> ").strip().lower()
    values = {part.strip().lstrip("-") for part in answer.split(",") if part.strip()}
    if "all" in values:
        return set(FORMATS)
    invalid = values - set(FORMATS)
    if invalid or not values:
        raise UserError("Choose md, qmd, tex, or all.\n"
                        "Usage: hwbtw init [-md] [-qmd] [-tex] [-all]\n"
                        "Example: hwbtw init -qmd -tex")
    return values


def _do_init(args: argparse.Namespace) -> int:
    selected = _select_formats(args)
    created, skipped = initialize(Path.cwd(), selected)
    print(f"Initialized {Path.cwd().name} in {Path.cwd()}.")
    if created:
        print("Created:")
        for path in created:
            print(f"  {path}")
    if skipped:
        print("\nKept existing paths:")
        for path in skipped:
            print(f"  {path}")
    return 0


def _clean_extra(values: list[str]) -> list[str]:
    return [value for value in values if value != "--"]


def _do_build(args: argparse.Namespace) -> int:
    build(Path(args.file), engine=args.engine, extra_args=args.extra_args,
          markdown_export=args.markdown_export)
    return 0


def _do_preview(args: argparse.Namespace) -> int:
    preview(Path(args.file), engine=args.engine, extra_args=args.extra_args)
    return 0


def _do_clean(args: argparse.Namespace) -> int:
    clean(Path.cwd(), all_outputs=args.all, confirmed=args.yes)
    return 0


def _do_status(args: argparse.Namespace) -> int:
    report(Path.cwd())
    return 0


def _do_help(args: argparse.Namespace) -> int:
    if args.topic:
        parser = _parser()
        # argparse subparsers expose their parser mapping through _actions.
        commands = next(action.choices for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        commands[args.topic].print_help()
    else:
        args.root_parser.print_help()
    return 0


def main(argv: list[str] | None = None) -> int:
    values = list(sys.argv[1:] if argv is None else argv)
    parser = _parser()
    try:
        forwarded: list[str] = []
        if "--" in values:
            separator = values.index("--")
            forwarded = values[separator + 1:]
            values = values[:separator]
        _check_unknown_options(values)
        args = parser.parse_args(values)
        if getattr(args, "command", None) in {"build", "preview"}:
            args.extra_args = forwarded
        return args.func(args)
    except UserError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 1
    except OSError as exc:
        print(f"Error: File or process operation failed: {exc}", file=sys.stderr)
        return 1


def _check_unknown_options(argv: list[str]) -> None:
    if not argv:
        return
    command = argv[0]
    if command not in COMMANDS:
        return
    options = {
        "init": {"-md", "-qmd", "-tex", "-all", "-h", "--help"},
        "build": {"--engine", "--export", "-h", "--help"},
        "preview": {"--engine", "-h", "--help"},
        "clean": {"--temp", "--all", "--yes", "-h", "--help"},
        "status": {"-h", "--help"},
        "help": {"-h", "--help"},
    }[command]
    if "--" in argv:
        argv = argv[:argv.index("--") + 1]
    for value in argv[1:]:
        if value == "--":
            break
        option = value.split("=", 1)[0]
        if value.startswith("-") and option not in options:
            near = suggestion(option, sorted(options))
            message = f"Unknown option '{option}'."
            if command == "build" and option == "--to":
                message += " Quarto options must follow '--'; use --export for Markdown."
            if near and near != value:
                message += f"\n\nDid you mean '{near}'?"
            extra = None
            if command == "init":
                extra = ("Available options:\n  -qmd     Initialize Quarto support\n"
                         "  -tex     Initialize LaTeX support\n  -md      Initialize Markdown support\n"
                         "  -all     Initialize all supported formats")
            print(render_error(message, COMMAND_USAGES[command], EXAMPLES[command], extra), file=sys.stderr)
            raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
