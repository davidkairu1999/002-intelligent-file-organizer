"""Small argparse interface: preview first, mutate only with explicit --yes."""

import argparse
import sys
from pathlib import Path

from file_organizer import __version__
from file_organizer.executor import apply
from file_organizer.planner import RootValidationError, build_plan


def _destination(path: Path) -> str:
    return f"{path.parent.name}/{path.name!r}"


def main(argv: list[str] | None = None) -> int:
    """Return 0 for handled plans, 1 for I/O failures, 2 for invalid input."""
    parser = argparse.ArgumentParser(
        prog="file-organizer",
        description="Preview or organize visible regular files by extension.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    plan_command = commands.add_parser(
        "plan", help="Show a read-only organization plan."
    )
    plan_command.add_argument("directory", help="Explicit existing directory.")
    apply_command = commands.add_parser("apply", help="Organize files; requires --yes.")
    apply_command.add_argument("directory", help="Explicit existing directory.")
    apply_command.add_argument(
        "--yes", action="store_true", help="Confirm filesystem changes."
    )
    args = parser.parse_args(argv)
    if args.command == "apply" and not args.yes:
        parser.error("apply requires --yes; inspect the directory with plan first")

    try:
        if args.command == "plan":
            plan = build_plan(args.directory)
            print("PLAN — No files changed\n")
            for move in plan.moves:
                print(
                    f"{move.source.name!r} -> {_destination(move.destination)} "
                    f"[{move.category}]"
                )
            for skip in plan.skipped:
                print(f"SKIP {skip.source.name!r}: {skip.reason}")
            print(f"\nPlanned moves: {len(plan.moves)}\nSkipped: {len(plan.skipped)}")
            return 0

        result = apply(args.directory)
        for move in result.moved:
            print(f"MOVED {move.source.name!r} -> {_destination(move.destination)}")
        for skip in result.skipped:
            print(f"SKIP {skip.source.name!r}: {skip.reason}")
        for failure in result.failures:
            label = "PARTIAL" if failure.partial else "FAILED"
            print(
                f"{label} {failure.source.name!r} -> "
                f"{_destination(failure.destination)}: "
                f"{failure.reason}",
                file=sys.stderr,
            )
        print(
            f"\nMoved: {len(result.moved)}\nSkipped: {len(result.skipped)}\n"
            f"Failures: {len(result.failures)}\n"
            f"Partial operations: {sum(failure.partial for failure in result.failures)}"
        )
        return 1 if result.failures else 0
    except RootValidationError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
