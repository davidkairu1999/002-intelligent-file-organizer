"""Install the built wheel in a clean environment and exercise its public CLI."""

import os
import subprocess
import tempfile
import venv
from pathlib import Path

from demo import demonstrate


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    wheels = list((project / "dist").glob("*.whl"))
    assert len(wheels) == 1, "Build exactly one release wheel first"
    scratch = project / ".qa"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wheel-check-", dir=scratch) as temporary:
        root = Path(temporary).resolve()
        environment = root / "env"
        venv.EnvBuilder(with_pip=True).create(environment)
        bin_dir = environment / ("Scripts" if os.name == "nt" else "bin")
        python = bin_dir / ("python.exe" if os.name == "nt" else "python")
        command = bin_dir / (
            "file-organizer.exe" if os.name == "nt" else "file-organizer"
        )
        subprocess.run(
            [str(python), "-m", "pip", "install", "--no-deps", str(wheels[0])],
            check=True,
            cwd=root,
            stdout=subprocess.PIPE,
        )
        clean_environment = os.environ.copy()
        clean_environment.pop("PYTHONPATH", None)
        clean_environment.pop("PYTHONHOME", None)
        for arguments in [
            [str(command), "--help"],
            [str(command), "--version"],
            [str(python), "-I", "-m", "file_organizer", "--version"],
        ]:
            result = subprocess.run(
                arguments,
                cwd=root,
                env=clean_environment,
                text=True,
                capture_output=True,
                check=True,
            )
            assert "file-organizer" in result.stdout
        result = subprocess.run(
            [
                str(python),
                "-I",
                "-c",
                "import file_organizer; print(file_organizer.__file__)",
            ],
            cwd=root,
            text=True,
            capture_output=True,
            check=True,
        )
        assert str(environment) in result.stdout
        print(
            "PASS: clean installed wheel, console/module entry points, "
            "help and version."
        )
        demonstrate(command, root)


if __name__ == "__main__":
    main()
