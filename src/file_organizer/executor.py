"""Execute validated moves with exclusive hard links, never overwriting."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from file_organizer.classifier import CATEGORIES
from file_organizer.planner import (
    Plan,
    PlannedMove,
    SkippedFile,
    build_plan,
    category_problem,
    destination_collision,
    validate_root,
)


@dataclass(frozen=True)
class FailedMove:
    source: Path
    destination: Path
    reason: str
    partial: bool = False


@dataclass(frozen=True)
class OperationResult:
    moved: tuple[PlannedMove, ...]
    skipped: tuple[SkippedFile, ...]
    failures: tuple[FailedMove, ...]


def _validate_action(plan: Plan, move: PlannedMove) -> str | None:
    """Reject forged/stale paths before creating even a category directory."""
    if (
        move.category not in CATEGORIES
        or move.source.parent != plan.root
        or move.source.name.startswith(".")
        or move.destination != plan.root / move.category / move.source.name
    ):
        return "Unsafe planned paths."
    current_root = validate_root(plan.root)
    if current_root != plan.root or not plan.root_identity.same_entry(
        current_root.lstat()
    ):
        return "The selected directory changed since planning."
    source_metadata = move.source.lstat()
    if not move.identity.same_file(source_metadata):
        return "Source changed since planning or is no longer a regular file."
    problem = category_problem(plan.root, move.category)
    if problem:
        return problem
    if destination_collision(move.destination):
        return "Destination filename collision (case-insensitive)."
    return None


def execute_plan(plan: Plan) -> OperationResult:
    """Revalidate each action; retain both entries if unlink or verification fails.

    A hard link is exclusive: an existing destination makes os.link fail. There
    is no copying/renaming fallback for unsupported or cross-device links.
    These path checks assume one operator, not a hostile concurrent process.
    """
    moved: list[PlannedMove] = []
    skipped = list(plan.skipped)
    failures: list[FailedMove] = []

    for move in plan.moves:
        linked = False
        try:
            problem = _validate_action(plan, move)
            if problem:
                skipped.append(SkippedFile(move.source, problem))
                continue

            move.destination.parent.mkdir(exist_ok=True)
            # Recheck after mkdir and immediately before exclusive link creation.
            problem = _validate_action(plan, move)
            if problem:
                skipped.append(SkippedFile(move.source, problem))
                continue
            os.link(move.source, move.destination, follow_symlinks=False)
            linked = True

            source_metadata = move.source.lstat()
            destination_metadata = move.destination.lstat()
            if (
                not move.identity.same_file(source_metadata)
                or not stat.S_ISREG(destination_metadata.st_mode)
                or not move.identity.same_entry(destination_metadata)
            ):
                failures.append(
                    FailedMove(
                        move.source,
                        move.destination,
                        "Identity verification failed after linking; "
                        "no entry was removed.",
                        partial=True,
                    )
                )
                continue
            # Only the original regular-file entry is removed, never a directory.
            os.unlink(move.source)
            moved.append(move)
        except FileExistsError as error:
            if linked:
                failures.append(
                    FailedMove(move.source, move.destination, str(error), partial=True)
                )
            else:
                skipped.append(
                    SkippedFile(
                        move.source, "Destination collision appeared during execution."
                    )
                )
        except (OSError, ValueError, NotImplementedError) as error:
            failures.append(
                FailedMove(move.source, move.destination, str(error), partial=linked)
            )

    return OperationResult(tuple(moved), tuple(skipped), tuple(failures))


def apply(root: str | Path) -> OperationResult:
    """Recompute a fresh plan immediately before applying it."""
    return execute_plan(build_plan(root))
