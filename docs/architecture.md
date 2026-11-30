# Architecture and engineering decisions

## Scope and boundaries

The organizer processes only visible regular files immediately inside one
explicit directory. Classification depends on the last extension, ignoring
case. Fixed category names keep destination construction predictable. No file
content needs to be read to plan or apply a move.

The package has four responsibilities:

| Module | Responsibility | Filesystem mutations |
| --- | --- | --- |
| `classifier.py` | Map a suffix to a fixed category | None |
| `planner.py` | Validate the root, inspect entries and destinations, build typed actions and skips | None |
| `executor.py` | Revalidate actions, create safe category directories, perform exclusive moves, collect outcomes | Yes |
| `cli.py` | Parse explicit arguments, enforce confirmation, format results and select exit status | Delegates to executor only for confirmed apply |

`__main__.py` exposes the same interface through `python -m file_organizer`.
The installed console entry point is `file-organizer`. Runtime behavior uses
the standard library; pytest, pytest-cov, Ruff, and the build frontend are
development tools.

## Why planning is separate

Planning answers, “What would happen to the directory as it is now?” It produces
data rather than executing actions while scanning. That makes the preview
inspectable, allows tests to assert exact decisions, and keeps destructive
operations out of the dry-run path. Typed records distinguish a proposed move
from a skipped entry and make the reporting contract explicit.

A preview is not a reservation. Another process could change the filesystem
between commands. `apply --yes` therefore builds a new plan and revalidates each
source and destination immediately before performing a move. The user confirms
the apply operation, not a saved plan file. There is no serialized-plan format.

Reading directory entries and metadata is read-only application behavior. The
application does not write metadata while planning, although filesystem-managed
access-time changes from reads are subject to mount and operating-system policy.

## Planning sequence

1. Validate the explicitly supplied path. Reject an absent path, a non-directory,
   filesystem root, the current user's home, and a root with symbolic-link path
   components.
2. Read the root's immediate entries in a deterministic order.
3. Exclude hidden entries, links including broken links, directories, and
   non-regular special files. Record why each entry is skipped.
4. Classify each eligible filename using the final suffix and fixed mapping.
5. Check that its category destination is within the selected root and is either
   absent or a safe directory. A file or symbolic link occupying the category
   name makes that destination unsafe.
6. Check both existing destination names and destinations reserved by this plan
   using case-insensitive name comparisons. Record conflicts as skips.
7. Return the move and skip records. Do not create category directories.

Stable ordering makes previews reproducible and gives predictable behavior if
two source names would conflict within one category. The precise winner is
less important than never overwriting data and consistently reporting the
conflict. Classification preserves the original name, including capitalization.

## Typed records

`FileIdentity` captures metadata used for revalidation. `PlannedMove` carries the
source, destination, category, and source identity. `SkippedFile` explains an
excluded entry. An immutable `Plan` groups these records for a validated root.

`OperationResult` keeps moved, skipped, and failed outcomes separate.
`FailedMove.partial` distinguishes an operation that may have created a
destination link from a failure that happened before link creation. The CLI
prints each outcome and totals rather than collapsing partial progress into a
single success message.

## Execution sequence

For an eligible action, the executor verifies that the source is still a
regular file and corresponds to the planned identity. It checks that the root,
category path, and destination still satisfy the safety rules. Required category
directories are created only during confirmed execution.

The move uses two operations:

```text
source name ──┐                  source name removed
              ├─ same file  →    destination name ── same file
destination ──┘
   1. Exclusive hard link          2. Remove original entry
```

Exclusive link creation fails if the exact destination already exists. This
avoids the overwrite behavior that ordinary rename or convenience move
functions can have. After creating the link, the executor verifies source and
destination identity before unlinking the source name. It never substitutes an
overwriting fallback if linking is unsupported.

An inode (or platform file identifier) describes the file object; a path is a
name referring to it. Hard links add another name for the same object without
copying its contents. Removing one name does not remove the data while another
link remains. This distinction explains why both names can safely remain after
a failed unlink, but editing either name can affect the other.

Device, inode, size, and modification time participate in source revalidation.
Change time is excluded because creating a hard link can itself change it.
These checks are useful evidence of identity;
they are not a lock against concurrent writes.

## Outcomes and partial operations

- A completed move has a destination name and no original source name.
- A skipped entry remains untouched and has an explanatory reason.
- An operation failure is reported and leads to a failure exit status.
- A partial operation can leave both names after successful link creation and
  failed validation or source removal. The report calls this out for manual
  inspection; the tool does not attempt automatic deletion or rollback.

The operation is not atomic as a whole. Earlier successful moves stay moved
when a later file fails. Category directories created before a failure can
remain empty. This preserves useful completed work while reporting an accurate
result instead of concealing partial progress.

A later run leaves category directories alone. After an entirely successful
apply, no same eligible top-level files remain, making subsequent execution
idempotent under the documented assumptions. After a partial operation, the
existing destination becomes a conflict; a retry is not a recovery algorithm.

## Compatibility and concurrency limits

The MVP requires regular files and same-filesystem hard links. A category
mounted on another filesystem, a filesystem without hard links, insufficient
permissions, platform restrictions, or storage errors can cause failure. Tested
platforms and exact commands belong in [verification.md](verification.md);
behavior on untested filesystems must not be inferred from a passing local run.

The application assumes one operator and a directory that is not being changed
by other software. Identity checks and repeated path validation narrow common
race windows; they do not eliminate all time-of-check/time-of-use races. An
adversary replacing paths during execution is outside the guarantee. The tool
is not a security boundary, transaction manager, locking service, backup system,
or crash-consistent journal.

`casefold()` catches common differences in letter case but is not a complete
model of every filesystem's Unicode normalization and case-equivalence rules.
Exclusive link creation still prevents replacing an existing exact destination
entry. Tests simulate errors, but cannot establish every filesystem's behavior.

Hard-link creation and unlinking may alter file link counts, change times and
directory timestamps. Preserving content and filename does not imply preserving
all metadata or directory history. File content is not copied or hashed during
normal execution.

## Deliberate trade-offs

| Choice | Benefit | Cost or boundary |
| --- | --- | --- |
| Fixed extension mapping | Easy to inspect, test and extend | Does not infer content type |
| Shallow traversal | Small and understandable mutation scope | Nested files are untouched |
| Separate plan and apply | Reviewable dry run and isolated tests | Preview can become stale |
| Exclusive hard link then unlink | Filesystem-enforced no-clobber creation | Requires hard links; two-step partial states are possible |
| Skip collisions | Avoids guessing which data to keep | Operator resolves naming conflicts |
| Standard-library runtime | Small installation and readable behavior | No cross-platform filesystem abstraction layer |
| No cleanup or rollback | Avoids extra deletion risks | Manual recovery can be necessary |

## Learning extension boundary

The optional `--min-size BYTES` filter remains reserved for independent work.
It must integrate with planning and be recomputed by apply without weakening
root validation, link handling, collision checks, or mutation confirmation.
Acceptance criteria and exercises are in [learning-guide.md](learning-guide.md).

## Standard-library references

- [Python 3.12 pathlib documentation](https://docs.python.org/3.12/library/pathlib.html)
- [Python 3.12 os.link documentation](https://docs.python.org/3.12/library/os.html#os.link)
- [Python 3.12 os.stat documentation](https://docs.python.org/3.12/library/os.html#os.stat)
