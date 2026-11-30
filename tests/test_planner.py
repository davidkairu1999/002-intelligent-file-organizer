import os
from pathlib import Path

import pytest

from file_organizer.planner import RootValidationError, build_plan, validate_root


def test_plan_is_deterministic_and_uses_fixed_categories(tmp_path):
    for filename in ["z.py", "B.jpg", "a.PDF", "README"]:
        (tmp_path / filename).write_text(filename)

    first = build_plan(tmp_path)
    second = build_plan(tmp_path)

    assert first == second
    assert [move.source.name for move in first.moves] == [
        "a.PDF",
        "B.jpg",
        "README",
        "z.py",
    ]
    assert [move.category for move in first.moves] == [
        "Documents",
        "Images",
        "Other",
        "Code",
    ]
    for move in first.moves:
        assert move.destination == tmp_path / move.category / move.source.name


def test_plan_preserves_files_names_contents_and_file_metadata(tmp_path):
    source = tmp_path / "report.txt"
    source.write_bytes(b"synthetic content\x00\xff")
    source.chmod(0o640)
    os.utime(source, ns=(1_600_000_000_000_000_000, 1_600_000_001_000_000_000))
    before = source.stat()
    root_before = tmp_path.stat()

    plan = build_plan(tmp_path)

    after = source.stat()
    assert len(plan.moves) == 1
    assert sorted(path.name for path in tmp_path.iterdir()) == ["report.txt"]
    assert (after.st_ino, after.st_size, after.st_mode) == (
        before.st_ino,
        before.st_size,
        before.st_mode,
    )
    assert (after.st_atime_ns, after.st_mtime_ns, after.st_ctime_ns) == (
        before.st_atime_ns,
        before.st_mtime_ns,
        before.st_ctime_ns,
    )
    assert tmp_path.stat().st_mtime_ns == root_before.st_mtime_ns
    assert source.read_bytes() == b"synthetic content\x00\xff"


def test_empty_directory_plan_is_empty(tmp_path):
    plan = build_plan(tmp_path)
    assert plan.moves == ()
    assert plan.skipped == ()


def test_hidden_entries_directories_and_symlinks_are_skipped(tmp_path):
    (tmp_path / "visible.txt").write_text("visible")
    (tmp_path / ".secret.txt").write_text("hidden")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "inside.txt").write_text("nested")
    (tmp_path / "linked.txt").symlink_to(tmp_path / "visible.txt")
    (tmp_path / "broken.txt").symlink_to(tmp_path / "missing")
    (tmp_path / "linked-directory").symlink_to(nested, target_is_directory=True)

    plan = build_plan(tmp_path)

    assert [move.source.name for move in plan.moves] == ["visible.txt"]
    reasons = {item.source.name: item.reason.lower() for item in plan.skipped}
    assert "hidden" in reasons[".secret.txt"]
    assert "director" in reasons["nested"]
    for name in ["linked.txt", "broken.txt", "linked-directory"]:
        assert "link" in reasons[name]
    assert (nested / "inside.txt").read_text() == "nested"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO creation is unavailable")
def test_special_file_is_skipped_without_opening_it(tmp_path):
    os.mkfifo(tmp_path / "queue.txt")
    plan = build_plan(tmp_path)
    assert not plan.moves
    assert len(plan.skipped) == 1
    assert plan.skipped[0].source.name == "queue.txt"
    assert any(
        word in plan.skipped[0].reason.lower() for word in ["regular", "special"]
    )


@pytest.mark.parametrize("existing_name", ["report.txt", "REPORT.TXT"])
def test_existing_destination_collision(tmp_path, existing_name):
    (tmp_path / "report.txt").write_text("new")
    destination = tmp_path / "Documents"
    destination.mkdir()
    (destination / existing_name).write_text("existing")

    plan = build_plan(tmp_path)

    assert not plan.moves
    assert any(item.source.name == "report.txt" for item in plan.skipped)
    assert (destination / existing_name).read_text() == "existing"


def test_casefold_collision_between_planned_files(tmp_path, monkeypatch):
    first = tmp_path / "straße.txt"
    second = tmp_path / "STRASSE.txt"
    first.write_text("first")
    if not second.exists():
        second.write_text("second")
    original_iterdir = Path.iterdir
    entry_count = len(list(tmp_path.iterdir()))

    def simulated_case_sensitive_listing(self):
        # APFS can treat these as one name; emulate a case-sensitive listing
        # so the planned-name collision check is exercised on both platforms.
        if self == tmp_path:
            return iter([first, second])
        return original_iterdir(self)

    monkeypatch.setattr(Path, "iterdir", simulated_case_sensitive_listing)

    plan = build_plan(tmp_path)

    assert len(plan.moves) == 1
    assert len(plan.skipped) == 1
    assert plan.moves[0].source.name == "STRASSE.txt"
    assert plan.skipped[0].source.name == "straße.txt"
    assert len(list(original_iterdir(tmp_path))) == entry_count


@pytest.mark.parametrize("kind", ["file", "symlink", "broken-symlink"])
def test_unsafe_category_destination_is_rejected(tmp_path, kind):
    source = tmp_path / "report.txt"
    source.write_text("safe")
    category = tmp_path / "Documents"
    if kind == "file":
        category.write_text("obstruction")
    elif kind == "symlink":
        target = tmp_path / "existing"
        target.mkdir()
        category.symlink_to(target, target_is_directory=True)
    else:
        category.symlink_to(tmp_path / "missing", target_is_directory=True)

    plan = build_plan(tmp_path)

    assert all(move.source != source for move in plan.moves)
    assert any(item.source == source and item.reason for item in plan.skipped)
    assert source.read_text() == "safe"


def test_case_variant_category_directory_is_not_used(tmp_path):
    (tmp_path / "documents").mkdir()
    (tmp_path / "report.txt").write_text("safe")
    plan = build_plan(tmp_path)
    assert not plan.moves
    assert any(item.source.name == "report.txt" for item in plan.skipped)
    assert not list((tmp_path / "documents").iterdir())


def test_invalid_missing_and_file_roots(tmp_path):
    file_root = tmp_path / "regular.txt"
    file_root.write_text("not a directory")
    for invalid in [tmp_path / "missing", file_root]:
        with pytest.raises(RootValidationError):
            validate_root(invalid)


def test_filesystem_root_is_rejected():
    with pytest.raises(RootValidationError):
        validate_root(Path(Path.cwd().anchor))


def test_home_directory_is_rejected_using_synthetic_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    with pytest.raises(RootValidationError):
        validate_root(tmp_path)


def test_symlink_root_and_symlink_ancestor_are_rejected(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (real / "nested").mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    for invalid in [alias, alias / "nested"]:
        with pytest.raises(RootValidationError):
            validate_root(invalid)


def test_relative_root_resolves_to_selected_directory(tmp_path, monkeypatch):
    selected = tmp_path / "selected"
    selected.mkdir()
    monkeypatch.chdir(tmp_path)
    assert validate_root("selected") == selected


def test_directory_listing_failure_is_reported(tmp_path, monkeypatch):
    def denied(self):
        raise PermissionError("synthetic listing denied")

    monkeypatch.setattr(Path, "iterdir", denied)
    with pytest.raises((OSError, RootValidationError), match="denied"):
        build_plan(tmp_path)
