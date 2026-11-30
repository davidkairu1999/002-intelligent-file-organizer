from pathlib import Path

import pytest

from file_organizer.classifier import classify


@pytest.mark.parametrize(
    ("category", "extensions"),
    [
        ("Documents", "pdf txt md doc docx xls xlsx csv ppt pptx"),
        ("Images", "jpg jpeg png gif webp svg"),
        ("Audio", "mp3 wav m4a flac"),
        ("Videos", "mp4 mov mkv avi"),
        ("Archives", "zip tar gz 7z"),
        ("Code", "py js ts html css json"),
    ],
)
def test_supported_extensions_are_case_insensitive(category, extensions):
    for extension in extensions.split():
        assert classify(f"example.{extension}") == category
        assert classify(Path(f"example.{extension.upper()}")) == category


def test_unknown_missing_and_final_extensions():
    assert classify("README") == "Other"
    assert classify("example.unknown") == "Other"
    assert classify("example.") == "Other"
    assert classify("backup.tar.gz") == "Archives"
    assert classify("photo.jpg.txt") == "Documents"
