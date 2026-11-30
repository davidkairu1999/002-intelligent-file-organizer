# Learning guide — Project 002

This guide supports a personal review of the implemented organizer. Reading an
agent-generated implementation or receiving a passing test report does not
complete the learning work. Keep these activities pending until you perform and
can explain them:

- [ ] Review the README, architecture, safety limits, and verification evidence.
- [ ] Walk through the code personally, tracing a file from argument to outcome.
- [ ] Implement and test the independent `--min-size BYTES` change yourself.

Use only temporary synthetic fixtures for all exercises. Never use personal
Downloads, Desktop, Documents, school files, or the home directory as test data.
Leave Project 001 and other repositories untouched.

## 1. Paths and `pathlib`

An absolute path identifies a location starting from a filesystem root. A
relative path is interpreted from the process's current working directory.
`Path("demo-folder")` therefore changes meaning if you launch the command from a
different directory. Construct paths with `/`, such as `root / "Images" / name`,
instead of manually joining separator characters.

`Path` represents a path; constructing one does not create a file. Operations
such as `mkdir`, `write_text`, `unlink`, and `rename` mutate the filesystem.
`exists`, `stat`, `lstat`, and `iterdir` inspect it, though reads may trigger
filesystem-managed access-time updates. Resolving a path can follow symbolic
links, so validating the spelling supplied by the caller and checking for links
must not be confused with merely producing a canonical path.

**Prediction:** From a directory named `work`, what does `Path("fixtures")`
refer to? What changes after the process starts from `work/subfolder`? Which
of `Path("new")`, `Path("new").mkdir()`, and `Path("new").exists()` creates a
directory?

**Code walkthrough:** Locate root validation. Explain why the tool requires a
path and rejects the filesystem root and home directory even though both are
valid directories.

## 2. Extensions and dictionaries

`Path("photo.JPG").suffix` returns `.JPG`. Normalizing case lets a dictionary
lookup classify it the same way as `.jpg`. A mapping separates the data that
defines categories from the control flow that processes files. An unknown key
can use the `Other` default.

The last suffix determines the category. `archive.tar.gz` ends in `.gz`; `notes`
has no suffix. Extension classification does not inspect contents: a text file
named `photo.jpg` is still classified as an image.

**Prediction:** Classify `report.PDF`, `theme.css`, `movie.mkv`, `backup.tar.gz`,
`notes`, and `mystery.xyz`. Then inspect the classifier to check your answers.

**Debugging exercise:** Suppose uppercase extensions suddenly go to `Other`.
Identify the smallest layer where normalization belongs and write one failing
test before suggesting a fix. Do not alter filesystem execution to repair
classification.

## 3. Metadata, regular files, and links

Metadata includes size, mode, device identity, file identity, and timestamps.
`stat()` normally follows symbolic links; `lstat()` inspects the link entry
itself. A broken symbolic link can have `exists() == False` while `lstat()` still
finds the link. That is why an existence check alone cannot identify safe paths.

A regular file stores bytes. Directories, symbolic links, FIFOs, sockets, and
device files have different semantics. The organizer accepts only regular files
and never follows directory links. “Hidden” here means a name beginning with a
dot, not every platform-specific hidden attribute.

A hard link is another name for the same file object. It is not a byte-for-byte
copy. Compare this with a symbolic link, which stores a reference to a path and
can point outside the selected directory or become broken.

**Prediction:** Which entries are considered for movement: `notes.txt`,
`.secrets.txt`, a `photos` directory, a link to `notes.txt`, and a broken link?
Explain the skipped outcomes without opening any personal files.

**Debugging exercise:** A failed source removal leaves two names with the same
file identity. Explain why editing one can change what you see through the
other, and why deleting an arbitrary “duplicate” automatically would be unsafe.

## 4. Traversal and deterministic planning

`iterdir()` visits immediate children. It does not promise the order a user
expects. Sorting by a consistent key makes reports stable and allows tests to
compare complete plans. Recursive traversal increases scope and introduces more
link, permission, nesting, and destination questions, so it is outside this MVP.

A planner describes actions as data. It reports skipped entries as well as
moves. This preserves context: zero moves might mean an empty directory, only
nested files, or a collection of conflicts.

**Prediction:** Create synthetic files in reverse alphabetical order. Should
the plan follow creation order? What happens to a regular file inside an
existing subdirectory?

**Code walkthrough:** Find the sorting key and the typed move/skip records.
Explain why a separate skip result is more useful than silently continuing.

## 5. Dry runs and confirmation

A useful dry run does not create destinations as a side effect. It predicts
operations from current metadata and leaves mutations to a separate path.
`apply --yes` requires a deliberate command and makes a fresh plan because the
previous preview can become stale.

**Prediction:** Preview a temporary fixture, then add an already occupied
destination before applying. Should apply obey the old preview or the new state?
Explain how this affects collision safety.

**Debugging exercise:** Imagine a category directory appears after running
`plan`. Trace where a mutating call crossed the planning boundary. Add a test
that snapshots directory entries and asserts the preview adds nothing. Consider
which file timestamps should remain unchanged and which directory access times
may be controlled by the filesystem rather than application code.

## 6. Exceptions, collisions, and partial failure

A valid plan does not ensure a successful operation. Files can disappear,
permissions can change, storage can fill, hard links may be unsupported, or a
category can be on another filesystem. Catch expected filesystem exceptions at
a boundary that can report the affected path and preserve useful context.
Do not catch every exception merely to print success.

Collision protection has two parts: planning checks for names that would
conflict, while exclusive link creation makes an occupied exact destination
fail at the filesystem operation itself. Case-insensitive comparison also
avoids common cross-platform surprises such as `Report.txt` and `report.TXT`.
It is still not a complete emulation of every filesystem's name rules.

**Prediction:** If `Documents/report.pdf` already exists, what should happen to
the top-level `report.pdf`? What if the existing name is `REPORT.PDF`? What if
`Documents` is a symbolic link?

**Debugging exercise:** Read the test that simulates `os.link` failure and the
test that simulates source-unlink failure. Draw the directory entries after
each failure. Why must the second case be reported as partial? Why is an
ordinary overwriting move an unacceptable fallback?

## 7. Idempotency and state

An operation is idempotent when repeating it produces no additional effect
once its intended state has been reached. After successful organization, moved
files live inside category directories, which shallow traversal skips. The
next apply therefore has no same top-level files to move.

Idempotency is not transactional rollback. A failure halfway through a run can
leave earlier moves completed. A partial link/unlink operation can leave both
names. Rerunning the tool reports the existing conflict; it does not infer which
entry to remove or restore.

**Prediction:** Compare a second run after complete success with a second run
after source-unlink failure. Which outcomes can you promise in each case?

## 8. Isolated tests and useful evidence

pytest's `tmp_path` fixture gives each test a temporary directory. Create only
the synthetic entries needed for that behavior. Use mocks to simulate permission
and filesystem errors rather than changing permissions on real user data.
Inspect both the returned result and the resulting filesystem; a success string
alone does not establish content preservation.

Coverage records which statements and decision branches tests executed. A high
percentage does not prove race freedom, platform support, or a correct safety
model. Prefer tests for distinct behavior and failure boundaries over many
nearly identical tests created to increase a count.

**Exercise:** Before running the suite, identify the test that best supports each
claim: “plan creates no directories,” “an existing destination is preserved,”
“a partial operation keeps the data,” and “the installed command works.” Then
compare the actual test result with [verification.md](verification.md).

## 9. Independent coding challenge — still pending

Add an optional `--min-size BYTES` filter to both `plan` and `apply`. This feature
is intentionally absent from the initial implementation. Implement it yourself
once you can explain the existing planning and execution boundaries.

Acceptance criteria:

1. Accept a nonnegative integer byte threshold. Reject negatives, fractions,
   and nonnumeric input with a clear CLI error.
2. Include regular files with size greater than or equal to the threshold.
3. Skip smaller files with a clear reason that explains the size decision.
4. Preserve existing behavior when the option is omitted.
5. Preserve explicit root validation, confirmation, hidden/link/special-file
   exclusions, collision checks, and no-clobber execution.
6. Have apply recompute the filtered plan from the current filesystem state.
7. Add focused planning and CLI tests, and classifier tests only if the
   classification contract changes. Run the existing suite as well.

Start with a prediction table for empty, below-threshold, exact-threshold, and
above-threshold synthetic files. Decide where size belongs in the data flow and
explain why filtering by size should not change extension classification.
Write the smallest failing test, implement the behavior, and explain the trade-off
if a file's size changes between planning and execution. Do not bypass existing
source-identity checks to make the new feature pass.

Keep your implementation and explanation as evidence for review. Only after
actual review, a personal walkthrough, and the independently implemented change
are verified should the Project 100 learning record move from **Implemented**
to **Completed**. Passing tests generated during the initial mission do not
satisfy these personal-learning requirements.

## 10. Interview and design questions

1. Why use `lstat()` instead of only `exists()` or `is_file()` when handling links?
2. What can an extension classifier know, and what can it not know?
3. Why does apply recompute a plan instead of trusting the previous preview?
4. What does exclusive link creation guarantee that a preceding existence check
   alone cannot guarantee?
5. How does a hard link differ from a copy and from a symbolic link?
6. What happens if unlink fails after link succeeds, and how should the CLI report it?
7. Which race conditions remain despite repeated validation?
8. What makes this operation idempotent after success? What does that not imply?
9. Why should the application avoid deleting “duplicates” or empty directories?
10. How would you test a cross-filesystem failure without relying on a particular
    developer machine's mount layout?
11. What new safety questions would recursion introduce?
12. Why are line coverage, branch coverage, and installed-wheel verification
    different kinds of evidence?
13. Where would you put a size filter, and which existing guarantees must it preserve?
14. What changes would a transactional recovery design require beyond this MVP?

Answer in your own words and point to the relevant source and test when possible.
Treat questions you cannot yet explain as pending learning, not a reason to
invent a completion claim.
