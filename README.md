# Intelligent File Organizer

Project 002 of Project 100: a Python command-line tool that sorts visible files
in one explicitly selected directory into fixed categories. It separates a
read-only preview from confirmed execution and refuses to overwrite existing
files. Classification uses extensions; the project name does not imply AI.

## What it does

- `plan` lists proposed moves and skipped entries in a deterministic order.
- `apply --yes` recomputes the plan, checks paths again, and performs exclusive
  moves on filesystems that support hard links.
- Original filenames and file contents are preserved.
- Existing names, including case-insensitive collisions, remain untouched.
- Hidden entries, directories, symbolic links, and special files are skipped.
- Python's standard library supplies every runtime dependency.

| Category | Extensions, ignoring case |
| --- | --- |
| Documents | pdf, txt, md, doc, docx, xls, xlsx, csv, ppt, pptx |
| Images | jpg, jpeg, png, gif, webp, svg |
| Audio | mp3, wav, m4a, flac |
| Videos | mp4, mov, mkv, avi |
| Archives | zip, tar, gz, 7z |
| Code | py, js, ts, html, css, json |
| Other | Unknown extensions or no extension |

Only the final suffix is classified: `backup.tar.gz` uses `gz`. A filename's
contents are not inspected, so a misleading extension produces a misleading
category.

## Install

Use Python 3.12. Clone this repository, then create an isolated environment:

```sh
git clone https://github.com/davidkairu1999/002-intelligent-file-organizer.git
cd 002-intelligent-file-organizer
python3.12 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/file-organizer --version
.venv/bin/file-organizer --help
```

These shell examples use macOS/Linux virtual-environment paths. On Windows,
Python environments normally put executables in `.venv\Scripts`; hard-link
support and permissions must still be available on the selected filesystem.
No global package installation is required.

For development, install the locked test and quality-check tools in the same
environment:

```sh
.venv/bin/python -m pip install -c requirements-dev.txt -e '.[dev]'
```

## Use

Pass an existing directory every time. Activate the virtual environment to use
the short command name, or keep the `.venv/bin/` prefix:

```sh
source .venv/bin/activate
file-organizer plan ./demo-folder
file-organizer apply ./demo-folder --yes
python -m file_organizer --help
```

`plan` does not create directories, open file contents, move files, or explicitly
write file metadata. It reports each proposed destination and category, skipped
entries with reasons, and totals. Filesystem-managed access-time updates caused
by directory reads depend on the operating system and mount settings.

`apply` refuses to run without `--yes`. It creates a fresh plan rather than
trusting an earlier preview: files may have changed since that preview.
Inspect the output, including skipped and failed entries, after each run.

| Exit code | Meaning |
| --- | --- |
| `0` | Plan or apply finished without operation failures; safety skips may still be present |
| `1` | An I/O failure or partial operation occurred |
| `2` | Invalid arguments or invalid root, including missing `--yes` on apply |

Help and version requests also return `0`.

## Synthetic demonstration

Use only disposable, synthetic fixtures while learning or testing. Do not use
your Downloads, Desktop, Documents, home directory, school files, or other
personal data as a practice fixture.

The supplied demo creates temporary invented files and checks their contents:

```sh
.venv/bin/python scripts/demo.py .venv/bin/file-organizer
```

For a manual exercise, create a temporary directory and populate it with invented
data:

```sh
python - <<'PY'
from pathlib import Path
from tempfile import mkdtemp

root = Path(mkdtemp(prefix="file-organizer-demo-")).resolve()
for name in ("report.pdf", "photo.JPG", "music.mp3", "backup.zip", "notes"):
    (root / name).write_text(f"Synthetic example: {name}\n", encoding="utf-8")
print(root)
PY
```

Copy the printed path into the explicit directory argument for `plan`, inspect
the proposed moves, and then use `apply ... --yes`. The intended arrangement is:

```text
Before                         After a successful apply
backup.zip                     Archives/backup.zip
music.mp3                      Audio/music.mp3
notes                          Other/notes
photo.JPG                      Images/photo.JPG
report.pdf                     Documents/report.pdf
```

This tree explains the behavior; the recorded execution output and checks are
in [the synthetic demonstration](docs/demo.txt) and
[verification evidence](docs/verification.md). A second successful apply has no
remaining top-level files to move. Category directories are skipped.

## Filesystem safety and failure behavior

The selected root must be an explicit existing directory. Filesystem root,
the current user's home, and roots with symbolic-link path components are
rejected. Organization is shallow: there is no recursion and no
directory-symlink traversal.

Category names come from the fixed mapping. The planner rejects destinations
that escape the selected root, category paths that are files or symbolic links,
and existing destination names. Name comparisons use `casefold()` so a conflict
is also detected when only letter case differs, even on case-sensitive storage.
Conflicts are reported and skipped; files are never renamed to guess an
alternative or deleted as duplicates.

Before each move, the executor checks the source and destination again. It
uses exclusive hard-link creation for the destination, verifies file identity,
then removes the original directory entry. Creating an occupied destination
fails instead of overwriting it. There is no fallback to an overwriting rename
or move.

If link creation succeeds but removing the source fails, both names may remain
as hard links to the same data. The operation is reported as partial, returns a
failure status, and preserves data. Do not treat the two names as independent
copies: writing through either name changes the same underlying file. Inspect
the reported paths and resolve the situation manually. Retrying does not
automatically delete the original. Empty category directories can remain after
failed moves; the tool never deletes directories.

This is a single-operator utility, not a transactional filesystem service.
Keep other programs from modifying the selected directory while it runs.
Revalidation reduces ordinary races but cannot eliminate every check/use race
or defend against adversarial concurrent path replacement. There is no
transactional rollback, journal, or power-loss recovery guarantee. Filesystem
permissions, hard-link support, mount boundaries, and device restrictions can
prevent a move. File bytes are preserved; all metadata timestamps are not
promised to remain unchanged during execution.

## Architecture

```text
CLI arguments → classification + read-only planning → reported preview
                                                 ↘ confirmed execution → result
```

`cli.py` handles arguments and output; `classifier.py` maps suffixes;
`planner.py` produces typed move and skip records without mutating files;
`executor.py` owns filesystem mutations and their results. See
[architecture and trade-offs](docs/architecture.md) for the operation sequence.

## Test and package

From the repository root, after installing `.[dev]`:

```sh
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest --cov=file_organizer --cov-branch --cov-report=term-missing
.venv/bin/python -m build
.venv/bin/python scripts/verify_wheel.py
```

Tests use temporary synthetic directories and mock failures. Coverage measures
executed statements and branches; it is evidence of exercised paths, not proof
that all filesystem races are safe. CI checks lint, formatting, tests, coverage,
packaging, and the installed command. Consult [verification](docs/verification.md)
for actual counts, measured coverage, clean-wheel checks, and limitations.

## Learning status

Implementation and publication do not establish personal mastery. Documentation
review, a personal code walkthrough, and an independently implemented change
remain pending until actually completed and verified.

The reserved exercise is an optional `--min-size BYTES` filter for both `plan`
and `apply`. **It is intentionally not implemented in this version.**
[The learning guide](docs/learning-guide.md) provides acceptance criteria,
prediction and debugging exercises, and interview questions.

Project evidence suitable for a Google Docs update and résumé review is in
[the project report](docs/project-report.md). This repository does not implement
recursive organization, monitoring, scheduling, AI classification, or duplicate
content deletion.
