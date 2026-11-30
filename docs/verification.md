# Verification evidence

Verified on 2026-11-30. This document reports executed checks, not learning completion.

## Local checks

Environment: macOS arm64, Python 3.12.2 in the project-local `.venv`, pytest 9.2.0,
pytest-cov 7.1.0, coverage 7.18.0, Ruff 0.17.6, build 1.6.1.
Exact development versions are recorded in `requirements-dev.txt`.

| Check | Measured result |
| --- | --- |
| `.venv/bin/ruff check .` | Passed |
| `.venv/bin/ruff format --check .` | Passed; 12 Python files already formatted |
| `.venv/bin/python -m pytest --cov=file_organizer --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml` | 64 passed, zero skips |
| Statement coverage | 225 / 230 = 97.83% |
| Branch coverage | 69 / 72 = 95.83% |
| Combined coverage | 294 / 302 = 97.35% |

The module entry point is exercised in a separate installed-command subprocess.
Its two statements are not captured by this in-process coverage run. Remaining
uncovered paths include a post-link `FileExistsError` and defensive category
checks. Coverage is a measurement, not proof against every filesystem race.

Tests use isolated synthetic temporary files. Permission, link, listing and
unlink failures are injected with mocks. Tests verify source and destination
preservation, stale plans, root replacement, symlinks, special files, casefold
collisions, escaped filenames, CLI errors, and idempotency. No personal files
were organized.

## Distribution and installed command

The required verification commands are:

```sh
.venv/bin/python -m build
.venv/bin/python scripts/verify_wheel.py
.venv/bin/python scripts/demo.py .venv/bin/file-organizer
```

Both source distribution and wheel builds passed. The wheel was built from the
source distribution, which includes the development lock and documentation.
Clean installed-wheel verification passed, including the synthetic demonstration.
There are no runtime dependencies in the wheel metadata. Publication evidence
is finalized in [project-report.md](project-report.md).
The wheel verifier creates a new virtual environment, installs only the wheel
with `--no-deps`, checks the imported package location, and exercises console and
module entry points from outside the source directory. The demonstration uses
fresh generated inputs and checks all seven moved content hashes, refusal without
`--yes`, preserved collisions/hidden/nested files, and a zero-move second apply.

The sanitized actual transcript is in [demo.txt](demo.txt). Absolute temporary
paths are replaced by `<synthetic-demo>`; command output is otherwise retained.

## Scope of the read-only guarantee

Planning performs no write, mkdir, link, unlink, rename, content read or explicit
timestamp update. Tests verify unchanged file metadata and directory modification time.
An operating system can update directory access time on enumeration; an absolute
cross-filesystem promise of unchanged access metadata would be inaccurate.

## CI

[GitHub Actions run 46448884261](https://github.com/davidkairu1999/002-intelligent-file-organizer/actions/runs/46448884261)
succeeded for published implementation commit
`73ed4219bdeed116cca2f89b95b65abd47b59498`. Ubuntu with Python 3.12.16
passed all 64 tests with the same measured coverage (97.35% combined). Lint,
formatting, source/wheel builds, and clean installed-wheel verification also
passed. The public repository default branch is `main`; its owner and exact
remote commit were independently verified using GitHub CLI/API reads.

The workflow retains distribution and coverage artifacts. Ecosystem publication
evidence and final report provenance are recorded in
[project-report.md](project-report.md).
