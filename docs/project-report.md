# Project 002/100 — Intelligent File Organizer

Verification date: 2026-11-30 (America/New_York).

## Release state

Initial release preparation: local implementation and 64 tests passed. Publication,
GitHub Actions, portfolio deployment and master-index synchronization are pending
at the time of this initial commit. This report will be updated with exact remote
evidence after those checks. Personal learning remains pending.

## Scope and safety

An installable Python 3.12 CLI separates a deterministic read-only `plan` from
`apply --yes`. It categorizes visible direct regular files into seven fixed
categories using their final case-insensitive extension. It skips hidden files,
directories, symlinks and special files; rejects unsafe roots and destinations;
checks case-insensitive collisions; and never overwrites an existing destination.
Exclusive hard-link creation is followed by source/destination identity checking
and removal of the original entry. Failure after linking retains data and is
reported as a partial operation. No overwriting fallback or directory deletion is
implemented.

Local verification: 64 tests passed, no skips; 225/230 statements (97.83%),
69/72 branches (95.83%), combined 97.35%. Ruff lint/format checks passed. Source distribution and wheel builds passed;
a clean wheel environment verified console/module entry points and the synthetic
demonstration. Seven files moved with all hashes preserved; repeat apply moved zero.
See [verification.md](verification.md) and [demo.txt](demo.txt).

## Learning and independent practice

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The reserved independent feature is `--min-size BYTES` on plan and apply. It is
not implemented. Documentation review, personal walkthrough and independent
change are all pending; no completion flags are claimed.

## Known limits

Single-operator, same-filesystem hard-link MVP. Unsupported links fail safely;
no transactional rollback, crash recovery, recursive scan or adversarial race
protection. Directory enumeration may cause operating-system access-time updates.
Partial links require manual review and are never automatically deleted.
