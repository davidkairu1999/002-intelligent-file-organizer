"""Classify by the last filename extension without reading file contents."""

from pathlib import Path

CATEGORIES: dict[str, tuple[str, ...]] = {
    "Documents": (
        "pdf",
        "txt",
        "md",
        "doc",
        "docx",
        "xls",
        "xlsx",
        "csv",
        "ppt",
        "pptx",
    ),
    "Images": ("jpg", "jpeg", "png", "gif", "webp", "svg"),
    "Audio": ("mp3", "wav", "m4a", "flac"),
    "Videos": ("mp4", "mov", "mkv", "avi"),
    "Archives": ("zip", "tar", "gz", "7z"),
    "Code": ("py", "js", "ts", "html", "css", "json"),
    "Other": (),
}

EXTENSION_CATEGORIES = {
    extension: category
    for category, extensions in CATEGORIES.items()
    for extension in extensions
}


def classify(filename: str | Path) -> str:
    """Return a fixed category; unknown or absent extensions become Other."""
    extension = Path(filename).suffix.removeprefix(".").casefold()
    return EXTENSION_CATEGORIES.get(extension, "Other")
