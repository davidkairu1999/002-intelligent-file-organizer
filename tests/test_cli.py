import os
import subprocess
import sys
from pathlib import Path

import pytest

from file_organizer import __version__
from file_organizer.cli import main


@pytest.mark.parametrize(
    "arguments", [[], ["plan"], ["apply"], ["unknown"], ["plan", "--yes"]]
)
def test_missing_and_invalid_arguments_exit_two(arguments):
    with pytest.raises(SystemExit) as error:
        main(arguments)
    assert error.value.code == 2


def test_apply_requires_explicit_confirmation(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("safe")

    with pytest.raises(SystemExit) as error:
        main(["apply", str(tmp_path)])

    assert error.value.code == 2
    assert source.read_text() == "safe"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["report.txt"]


def test_plan_reports_moves_categories_skips_and_totals(tmp_path, capsys):
    (tmp_path / "report.txt").write_text("safe")
    (tmp_path / ".hidden").write_text("hidden")

    assert main(["plan", str(tmp_path)]) == 0

    output = capsys.readouterr().out
    assert "No files changed" in output
    assert "report.txt" in output
    assert "Documents/" in output and repr("report.txt") in output
    assert "Planned moves: 1" in output
    assert "Skipped: 1" in output
    assert "hidden" in output.lower()
    assert not (tmp_path / "Documents").exists()


def test_apply_reports_success_and_returns_zero(tmp_path, capsys):
    (tmp_path / "report.txt").write_text("safe")
    assert main(["apply", str(tmp_path), "--yes"]) == 0
    output = capsys.readouterr().out
    assert "report.txt" in output
    assert "Documents/" in output and repr("report.txt") in output
    assert (tmp_path / "Documents" / "report.txt").read_text() == "safe"


def test_invalid_root_returns_two(tmp_path, capsys):
    assert main(["plan", str(tmp_path / "missing")]) == 2
    output = capsys.readouterr()
    assert "error" in (output.out + output.err).lower()


def test_empty_directory_argument_is_rejected(capsys):
    assert main(["plan", ""]) == 2
    output = capsys.readouterr()
    assert "explicit" in output.err.lower()


def test_planning_io_failure_returns_one(tmp_path, monkeypatch, capsys):
    def denied(self):
        raise PermissionError("synthetic listing failure")

    monkeypatch.setattr(Path, "iterdir", denied)
    assert main(["plan", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert "synthetic listing failure" in output.err


def test_conflict_is_reported_as_skip_with_zero_exit_code(tmp_path, capsys):
    (tmp_path / "report.txt").write_text("source")
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "report.txt").write_text("destination")
    assert main(["apply", str(tmp_path), "--yes"]) == 0
    output = capsys.readouterr().out
    assert "SKIP" in output and "collision" in output.lower()
    assert "Moved: 0" in output


def test_output_escapes_control_characters_in_filenames(tmp_path, capsys):
    filename = "line\nbreak.txt"
    (tmp_path / filename).write_text("safe")
    assert main(["plan", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert repr(filename) in output
    assert filename not in output


def test_operational_failure_returns_one(tmp_path, monkeypatch, capsys):
    (tmp_path / "report.txt").write_text("safe")

    def denied(*args, **kwargs):
        raise PermissionError("synthetic failure")

    monkeypatch.setattr(os, "link", denied)
    assert main(["apply", str(tmp_path), "--yes"]) == 1
    output = capsys.readouterr()
    assert "synthetic failure" in output.out + output.err
    assert (tmp_path / "report.txt").read_text() == "safe"


def test_partial_failure_is_visible_and_returns_one(tmp_path, monkeypatch, capsys):
    source = tmp_path / "report.txt"
    source.write_text("safe")
    original_unlink = os.unlink

    def denied(path, *args, **kwargs):
        if Path(path) == source:
            raise PermissionError("synthetic unlink failure")
        return original_unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(os, "unlink", denied)
        assert main(["apply", str(tmp_path), "--yes"]) == 1

    output = capsys.readouterr()
    assert "partial" in (output.out + output.err).lower()
    assert source.exists()
    assert (tmp_path / "Documents" / "report.txt").exists()


def test_help_and_version(capsys):
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    assert help_exit.value.code == 0
    help_text = capsys.readouterr().out
    assert "plan" in help_text and "apply" in help_text
    with pytest.raises(SystemExit) as version_exit:
        main(["--version"])
    assert version_exit.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_installed_command_and_module_entrypoint(tmp_path):
    command = Path(sys.executable).parent / (
        "file-organizer.exe" if os.name == "nt" else "file-organizer"
    )
    assert command.is_file(), (
        "Install the package with pip install -e '.[dev]' before testing"
    )
    source = tmp_path / "sample.txt"
    source.write_text("synthetic installed-command test")
    planned = subprocess.run(
        [str(command), "plan", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert planned.returncode == 0, planned.stderr
    assert "Documents/" in planned.stdout and repr("sample.txt") in planned.stdout
    assert source.exists()
    applied = subprocess.run(
        [str(command), "apply", str(tmp_path), "--yes"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert applied.returncode == 0, applied.stderr
    assert (
        tmp_path / "Documents" / "sample.txt"
    ).read_text() == "synthetic installed-command test"
    version = subprocess.run(
        [sys.executable, "-m", "file_organizer", "--version"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert version.returncode == 0, version.stderr
    assert __version__ in version.stdout
