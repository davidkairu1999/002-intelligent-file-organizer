"""Exercise only freshly created synthetic data using an installed command."""

import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


def tree(root: Path) -> list[str]:
    return sorted(
        str(path.relative_to(root)) + ("/" if path.is_dir() else "")
        for path in root.rglob("*")
    )


def demonstrate(command: Path, scratch: Path) -> None:
    with tempfile.TemporaryDirectory(
        prefix="synthetic-demo-", dir=scratch
    ) as temporary:
        root = Path(temporary).resolve()
        contents = {
            "report.pdf": b"Synthetic document\n",
            "photo.JPG": b"Synthetic image\x00\xff",
            "music.mp3": b"Synthetic audio\n",
            "clip.mp4": b"Synthetic video\n",
            "backup.zip": b"Synthetic archive\n",
            "script.py": b"print('synthetic')\n",
            "README": b"Synthetic extensionless file\n",
        }
        expected = {
            "report.pdf": "Documents",
            "photo.JPG": "Images",
            "music.mp3": "Audio",
            "clip.mp4": "Videos",
            "backup.zip": "Archives",
            "script.py": "Code",
            "README": "Other",
        }
        for name, content in contents.items():
            (root / name).write_bytes(content)
        (root / "Documents").mkdir()
        (root / "Documents" / "CONFLICT.TXT").write_text("Existing synthetic data\n")
        (root / "conflict.txt").write_text("Keep this conflicting source\n")
        (root / ".hidden").write_text("Hidden synthetic data\n")
        (root / "nested").mkdir()
        (root / "nested" / "keep.txt").write_text("Do not recurse\n")
        before = tree(root)
        print("Synthetic demonstration; every input was generated for this run.")
        print("BEFORE\n" + "\n".join(before))
        for arguments in [
            ("plan",),
            ("apply",),
            ("apply", "--yes"),
            ("apply", "--yes"),
        ]:
            mode, *flags = arguments
            print(
                "\n$ file-organizer "
                + mode
                + " <synthetic-demo>"
                + (" " + " ".join(flags) if flags else "")
            )
            clean_environment = os.environ.copy()
            clean_environment.pop("PYTHONPATH", None)
            clean_environment.pop("PYTHONHOME", None)
            result = subprocess.run(
                [str(command), mode, str(root), *flags],
                cwd=root,
                env=clean_environment,
                text=True,
                capture_output=True,
                check=False,
            )
            print(
                (result.stdout + result.stderr).replace(str(root), "<synthetic-demo>"),
                end="",
            )
            print(f"Exit code: {result.returncode}")
            assert result.returncode == (2 if arguments == ("apply",) else 0)
            if arguments in [("plan",), ("apply",)]:
                assert tree(root) == before
                for name, content in contents.items():
                    assert (root / name).read_bytes() == content
        print("\nAFTER\n" + "\n".join(tree(root)))
        for name, category in expected.items():
            actual = (root / category / name).read_bytes()
            assert (
                hashlib.sha256(actual).digest()
                == hashlib.sha256(contents[name]).digest()
            )
            assert not (root / name).exists()
        assert (root / "conflict.txt").read_text() == "Keep this conflicting source\n"
        assert (
            root / "Documents" / "CONFLICT.TXT"
        ).read_text() == "Existing synthetic data\n"
        assert (root / "nested" / "keep.txt").read_text() == "Do not recurse\n"
        assert (root / ".hidden").read_text() == "Hidden synthetic data\n"
        print(
            "\nPASS: seven content hashes preserved; "
            "collision, hidden file and nested data unchanged."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", type=Path, help="Installed file-organizer executable"
    )
    args = parser.parse_args()
    scratch = Path(__file__).resolve().parents[1] / ".qa"
    scratch.mkdir(exist_ok=True)
    demonstrate(args.command.resolve(), scratch)
