# FolderDoctor

**Know what is taking up space before you change anything.** A read-only Python command-line utility for inspecting cluttered folders, identifying duplicate file candidates and previewing a more organised layout.

[![Tests](https://github.com/VaibhavDureja/FolderDoctor/actions/workflows/tests.yml/badge.svg)](https://github.com/VaibhavDureja/FolderDoctor/actions/workflows/tests.yml)

## Quick start

Requires Python 3.10 or newer. No runtime dependencies.

```sh
git clone https://github.com/VaibhavDureja/FolderDoctor.git
cd FolderDoctor
python folderdoctor.py "/path/to/Downloads"
```

For example, use your Downloads directory on macOS, Linux or Windows. You can also install from the source folder with `python -m pip install .` and run `folderdoctor "/path/to/Downloads"`.

## Options

| Option | Description |
| --- | --- |
| --recursive | Include non-hidden subdirectories |
| --large-mb N | Report files of at least N decimal MB (default 100) |
| --hash-limit-mb N | Skip duplicate hashing of files larger than N MB (default 512) |
| --max-files N | Maximum number of files to inventory (default 10,000) |

The output is JSON; redirect it to a file outside the scanned folder if you want to retain it.

## How it works

- Inventories file counts and byte totals by category.
- Lists large files.
- Groups same-sized nonempty files by SHA-256; hard-linked copies of one inode are not counted as separate duplicate candidates within a group.
- Previews category-based destinations under Organised/ for top-level recognised files, avoiding detected name collisions.
- Skips hidden dot-prefixed entries, symlinks, detectable junctions and the top-level Organised folder.

## Safety

Version 0.1.0 is intentionally read-only. It never moves, renames or deletes files. Proposed destinations are illustrative and must be reviewed. It does not calculate guaranteed reclaimable disk space, and a hash match is not a recommendation to delete either file.

The report includes relative filenames. Do not share it without checking for personal details. Use trusted, stable directories. Files that cannot be read, change during hashing or exceed hashing limits may be omitted from duplicate results. Zero-byte files are not grouped. See [SECURITY.md](SECURITY.md).

## Tests and roadmap

Run `python -m unittest discover -s tests -v`. Eight test cases cover classification, duplicates, previews, link handling, scan limits and JSON output. GitHub Actions is configured for Windows, macOS and Linux; consult the workflow for actual results and any platform-specific skips.

Planned: a graphical report viewer, optional explicitly approved file moves, collision-safe undo journalling, and more extensive real-filesystem testing. No move or undo feature is implemented yet.

[Contributing](CONTRIBUTING.md) · [Privacy](SECURITY.md)

MIT licensed · Maintained by Vaibhav Dureja · v0.1.0 source release.
