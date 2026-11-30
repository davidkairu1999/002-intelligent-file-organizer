"""Read-only planning: inspect names and metadata, never create or move entries."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from file_organizer.classifier import CATEGORIES, classify


class RootValidationError(ValueError):
    """The explicitly selected directory is missing or unsafe."""


@dataclass(frozen=True)
class FileIdentity:
    """A metadata snapshot used to detect a changed source before execution."""

    device: int
    inode: int
    size: int
    mtime_ns: int

    @classmethod
    def from_stat(cls, metadata: os.stat_result) -> "FileIdentity":
        return cls(
            metadata.st_dev,
            metadata.st_ino,
            metadata.st_size,
            metadata.st_mtime_ns,
        )

    def same_entry(self, metadata: os.stat_result) -> bool:
        """Compare device/inode only; directory contents and link counts change."""
        return (self.device, self.inode) == (metadata.st_dev, metadata.st_ino)

    def same_file(self, metadata: os.stat_result) -> bool:
        """Link creation changes ctime, so compare content metadata separately."""
        return (
            stat.S_ISREG(metadata.st_mode)
            and self.same_entry(metadata)
            and self.size == metadata.st_size
            and self.mtime_ns == metadata.st_mtime_ns
        )


@dataclass(frozen=True)
class PlannedMove:
    source: Path
    destination: Path
    category: str
    identity: FileIdentity


@dataclass(frozen=True)
class SkippedFile:
    source: Path
    reason: str


@dataclass(frozen=True)
class Plan:
    root: Path
    moves: tuple[PlannedMove, ...]
    skipped: tuple[SkippedFile, ...]
    root_identity: FileIdentity


def validate_root(root: str | Path) -> Path:
    """Resolve an existing directory while refusing symlinks, root and home."""
    if not str(root).strip():
        raise RootValidationError("An explicit existing directory is required.")
    candidate = Path(root).expanduser().absolute()
    try:
        # Inspect the original path before resolve() could hide a symlink.
        if any(path.is_symlink() for path in (*reversed(candidate.parents), candidate)):
            raise RootValidationError(
                "Directory roots and ancestors cannot be symlinks."
            )
        resolved = candidate.resolve(strict=True)
        if not resolved.is_dir():
            raise RootValidationError("The selected path is not a directory.")
        if resolved == Path(resolved.anchor):
            raise RootValidationError("The filesystem root cannot be organized.")
        if resolved == Path.home().resolve():
            raise RootValidationError("The home directory cannot be organized.")
    except (OSError, RuntimeError) as error:
        raise RootValidationError(
            f"Cannot use the selected directory: {error}"
        ) from error
    return resolved


def category_problem(root: Path, category: str) -> str | None:
    """Check a category without following a category directory symlink."""
    if category not in CATEGORIES:
        return "Unknown category."
    for entry in root.iterdir():
        if entry.name.casefold() == category.casefold() and entry.name != category:
            return (
                "Unsafe category destination: case-insensitive collision "
                f"with {entry.name!r}."
            )
    destination = root / category
    try:
        metadata = destination.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(metadata.st_mode):
        return "Unsafe category destination: symbolic link."
    if not stat.S_ISDIR(metadata.st_mode):
        return "Unsafe category destination: not a directory."
    if destination.resolve(strict=True).parent != root:
        return "Unsafe category destination: outside the selected directory."
    return None


def destination_collision(destination: Path) -> bool:
    """Include all existing entries, even broken links, in collision checks."""
    try:
        entries = destination.parent.iterdir()
        return any(
            entry.name.casefold() == destination.name.casefold() for entry in entries
        )
    except FileNotFoundError:
        return False


def build_plan(root: str | Path) -> Plan:
    """Produce stable actions and skip reasons using metadata and names only."""
    directory = validate_root(root)
    root_identity = FileIdentity.from_stat(directory.lstat())
    moves: list[PlannedMove] = []
    skipped: list[SkippedFile] = []
    reserved: set[tuple[str, str]] = set()
    entries = sorted(
        directory.iterdir(), key=lambda entry: (entry.name.casefold(), entry.name)
    )

    for source in entries:
        reason = ""
        if source.name.startswith("."):
            reason = "Hidden entry."
        else:
            metadata = source.lstat()
            if stat.S_ISLNK(metadata.st_mode):
                reason = "Symbolic link."
            elif stat.S_ISDIR(metadata.st_mode):
                reason = "Existing directory."
            elif not stat.S_ISREG(metadata.st_mode):
                reason = "Special file; only regular files are organized."
        if reason:
            skipped.append(SkippedFile(source, reason))
            continue

        category = classify(source.name)
        destination = directory / category / source.name
        reason = category_problem(directory, category) or ""
        collision_key = (category, source.name.casefold())
        if not reason and (
            collision_key in reserved or destination_collision(destination)
        ):
            reason = "Destination filename collision (case-insensitive)."
        if reason:
            skipped.append(SkippedFile(source, reason))
            continue
        reserved.add(collision_key)
        moves.append(
            PlannedMove(source, destination, category, FileIdentity.from_stat(metadata))
        )

    return Plan(directory, tuple(moves), tuple(skipped), root_identity)
