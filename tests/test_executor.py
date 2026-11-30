import errno
import os
from dataclasses import replace
from pathlib import Path

import pytest

from file_organizer.executor import apply, execute_plan
from file_organizer.planner import build_plan


def test_apply_moves_files_preserving_names_contents_and_is_idempotent(tmp_path):
    files = {
        "report.PDF": b"document",
        "photo.jpg": b"\x00\xffimage",
        "README": b"other",
    }
    for name, contents in files.items():
        (tmp_path / name).write_bytes(contents)

    result = apply(tmp_path)

    assert len(result.moved) == 3
    assert not result.failures
    for move in result.moved:
        assert not move.source.exists()
        assert move.destination.name == move.source.name
        assert move.destination.read_bytes() == files[move.source.name]
    repeated = apply(tmp_path)
    assert not repeated.moved
    assert not repeated.failures
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "Documents",
        "Images",
        "Other",
    ]


def test_existing_collision_preserves_both_files(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("new")
    destination = tmp_path / "Documents"
    destination.mkdir()
    (destination / "report.txt").write_text("existing")

    result = apply(tmp_path)

    assert not result.moved
    assert not result.failures
    assert source.read_text() == "new"
    assert (destination / "report.txt").read_text() == "existing"


def test_apply_recomputes_the_plan(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("new")
    assert len(build_plan(tmp_path).moves) == 1
    destination = tmp_path / "Documents"
    destination.mkdir()
    (destination / "report.txt").write_text("late existing")

    result = apply(tmp_path)

    assert not result.moved
    assert source.read_text() == "new"
    assert (destination / "report.txt").read_text() == "late existing"


def test_changed_source_after_planning_is_preserved(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("before")
    plan = build_plan(tmp_path)
    source.write_text("modified after planning")

    result = execute_plan(plan)

    assert not result.moved
    assert result.skipped or result.failures
    assert source.read_text() == "modified after planning"
    assert not (tmp_path / "Documents" / "report.txt").exists()


def test_source_replaced_with_symlink_after_planning_is_preserved(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("before")
    target = tmp_path / ".target"
    target.write_text("protected")
    plan = build_plan(tmp_path)
    source.unlink()
    source.symlink_to(target)

    result = execute_plan(plan)

    assert not result.moved
    assert source.is_symlink()
    assert target.read_text() == "protected"
    assert not (tmp_path / "Documents" / "report.txt").exists()


def test_category_replaced_with_symlink_after_planning_is_rejected(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("safe")
    plan = build_plan(tmp_path)
    target = tmp_path / "unrelated"
    target.mkdir()
    (tmp_path / "Documents").symlink_to(target, target_is_directory=True)

    result = execute_plan(plan)

    assert not result.moved
    assert source.read_text() == "safe"
    assert not list(target.iterdir())


def test_late_destination_creation_never_overwrites(tmp_path, monkeypatch):
    source = tmp_path / "report.txt"
    source.write_text("source content")
    original_link = os.link

    def create_collision(src, dst, **kwargs):
        Path(dst).write_text("late arrival")
        return original_link(src, dst, **kwargs)

    monkeypatch.setattr(os, "link", create_collision)
    result = apply(tmp_path)

    assert not result.moved
    assert result.skipped or result.failures
    assert source.read_text() == "source content"
    assert (tmp_path / "Documents" / "report.txt").read_text() == "late arrival"


@pytest.mark.parametrize("error_number", [errno.EACCES, errno.EXDEV, errno.ENOTSUP])
def test_hard_link_failure_preserves_original_without_fallback(
    tmp_path, monkeypatch, error_number
):
    source = tmp_path / "report.txt"
    source.write_bytes(b"protected")

    def fail_link(*args, **kwargs):
        raise OSError(error_number, "synthetic link failure")

    monkeypatch.setattr(os, "link", fail_link)
    result = apply(tmp_path)

    assert not result.moved
    assert len(result.failures) == 1
    assert not result.failures[0].partial
    assert source.read_bytes() == b"protected"
    assert not (tmp_path / "Documents" / "report.txt").exists()


def test_source_unlink_failure_reports_partial_and_preserves_both_entries(
    tmp_path, monkeypatch
):
    source = tmp_path / "report.txt"
    source.write_text("preserved")
    original_unlink = os.unlink

    def fail_source_unlink(path, *args, **kwargs):
        if Path(path) == source:
            raise PermissionError("synthetic unlink denied")
        return original_unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(os, "unlink", fail_source_unlink)
        result = apply(tmp_path)

    destination = tmp_path / "Documents" / "report.txt"
    assert not result.moved
    assert len(result.failures) == 1
    assert result.failures[0].partial
    assert source.read_text() == destination.read_text() == "preserved"
    assert os.path.samefile(source, destination)
    retried = apply(tmp_path)
    assert not retried.moved
    assert source.exists() and destination.exists()


def test_directory_creation_failure_is_reported(tmp_path, monkeypatch):
    source = tmp_path / "report.txt"
    source.write_text("protected")
    original_mkdir = Path.mkdir

    def fail_category(self, *args, **kwargs):
        if self == tmp_path / "Documents":
            raise PermissionError("synthetic mkdir denied")
        return original_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", fail_category)
    result = apply(tmp_path)

    assert not result.moved
    assert len(result.failures) == 1
    assert source.read_text() == "protected"


def test_destination_identity_mismatch_after_link_preserves_source(
    tmp_path, monkeypatch
):
    source = tmp_path / "report.txt"
    source.write_text("protected source")
    original_link = os.link

    def replace_destination(src, dst, **kwargs):
        original_link(src, dst, **kwargs)
        Path(dst).unlink()
        Path(dst).write_text("different file")

    monkeypatch.setattr(os, "link", replace_destination)
    result = apply(tmp_path)

    assert not result.moved
    assert len(result.failures) == 1
    assert result.failures[0].partial
    assert source.read_text() == "protected source"
    assert (tmp_path / "Documents" / "report.txt").read_text() == "different file"


def test_failure_for_one_file_does_not_hide_other_results(tmp_path, monkeypatch):
    (tmp_path / "bad.txt").write_text("bad")
    (tmp_path / "good.jpg").write_text("good")
    original_link = os.link

    def selective_failure(src, dst, **kwargs):
        if Path(src).name == "bad.txt":
            raise PermissionError("synthetic failure")
        return original_link(src, dst, **kwargs)

    monkeypatch.setattr(os, "link", selective_failure)
    result = apply(tmp_path)

    assert [move.source.name for move in result.moved] == ["good.jpg"]
    assert len(result.failures) == 1
    assert (tmp_path / "bad.txt").read_text() == "bad"
    assert (tmp_path / "Images" / "good.jpg").read_text() == "good"


def test_forged_plan_cannot_target_outside_root(tmp_path):
    selected = tmp_path / "selected"
    selected.mkdir()
    source = selected / "report.txt"
    source.write_text("safe")
    plan = build_plan(selected)
    escaped = tmp_path / "escaped.txt"
    bad_move = replace(plan.moves[0], destination=escaped)

    result = execute_plan(replace(plan, moves=(bad_move,)))

    assert not result.moved
    assert result.skipped or result.failures
    assert source.read_text() == "safe"
    assert not escaped.exists()


def test_unsupported_link_implementation_reports_failure(tmp_path, monkeypatch):
    source = tmp_path / "report.txt"
    source.write_text("protected")

    def unsupported(*args, **kwargs):
        raise NotImplementedError("synthetic unsupported link option")

    monkeypatch.setattr(os, "link", unsupported)
    result = apply(tmp_path)

    assert not result.moved
    assert len(result.failures) == 1
    assert not result.failures[0].partial
    assert source.read_text() == "protected"


def test_source_is_revalidated_after_category_creation(tmp_path, monkeypatch):
    source = tmp_path / "report.txt"
    source.write_text("before")
    original_mkdir = Path.mkdir

    def change_source(self, *args, **kwargs):
        result = original_mkdir(self, *args, **kwargs)
        if self == tmp_path / "Documents":
            source.write_text("modified during category creation")
        return result

    monkeypatch.setattr(Path, "mkdir", change_source)
    result = apply(tmp_path)

    assert not result.moved
    assert result.skipped
    assert source.read_text() == "modified during category creation"
    assert not (tmp_path / "Documents" / "report.txt").exists()


def test_source_disappearance_after_planning_reports_failure(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("before")
    plan = build_plan(tmp_path)
    source.unlink()

    result = execute_plan(plan)

    assert not result.moved
    assert len(result.failures) == 1
    assert not result.failures[0].partial


def test_replaced_root_after_planning_is_not_organized(tmp_path):
    selected = tmp_path / "selected"
    selected.mkdir()
    (selected / "report.txt").write_text("original")
    plan = build_plan(selected)
    relocated = tmp_path / "relocated"
    selected.rename(relocated)
    selected.mkdir()
    (selected / "report.txt").write_text("replacement")

    result = execute_plan(plan)

    assert not result.moved
    assert result.skipped
    assert (selected / "report.txt").read_text() == "replacement"
    assert (relocated / "report.txt").read_text() == "original"
    assert not (selected / "Documents").exists()


def test_casefold_collision_appearing_after_plan_is_skipped(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("source")
    plan = build_plan(tmp_path)
    category = tmp_path / "Documents"
    category.mkdir()
    (category / "REPORT.TXT").write_text("late arrival")

    result = execute_plan(plan)

    assert not result.moved
    assert result.skipped
    assert source.read_text() == "source"
    assert (category / "REPORT.TXT").read_text() == "late arrival"


def test_source_replaced_after_link_is_never_unlinked(tmp_path, monkeypatch):
    source = tmp_path / "report.txt"
    source.write_text("original")
    original_link = os.link

    def replace_source(src, dst, **kwargs):
        original_link(src, dst, **kwargs)
        Path(src).unlink()
        Path(src).write_text("replacement")

    monkeypatch.setattr(os, "link", replace_source)
    result = apply(tmp_path)

    assert not result.moved
    assert len(result.failures) == 1
    assert result.failures[0].partial
    assert source.read_text() == "replacement"
    assert (tmp_path / "Documents" / "report.txt").read_text() == "original"


def test_existing_duplicate_and_directory_destinations_are_preserved(tmp_path):
    category = tmp_path / "Documents"
    category.mkdir()
    (tmp_path / "duplicate.txt").write_text("identical")
    (category / "duplicate.txt").write_text("identical")
    (tmp_path / "directory.txt").write_text("source")
    (category / "directory.txt").mkdir()
    (tmp_path / "broken.txt").write_text("source")
    (category / "broken.txt").symlink_to(tmp_path / "nonexistent")

    result = apply(tmp_path)

    assert not result.moved
    assert not result.failures
    assert (tmp_path / "duplicate.txt").read_text() == "identical"
    assert (category / "duplicate.txt").read_text() == "identical"
    assert (tmp_path / "directory.txt").read_text() == "source"
    assert (category / "directory.txt").is_dir()
    assert (tmp_path / "broken.txt").read_text() == "source"
    assert (category / "broken.txt").is_symlink()
