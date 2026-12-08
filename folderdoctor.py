"""Read-only folder inventory, duplicate detection and organisation preview."""
import argparse
import hashlib
import json
import os
import stat
from collections import defaultdict
from pathlib import Path

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".svg", ".tiff"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt"},
    "Spreadsheets": {".xls", ".xlsx", ".csv", ".ods"},
    "Videos": {".mp4", ".mov", ".mkv", ".avi", ".webm"},
    "Audio": {".mp3", ".wav", ".m4a", ".flac", ".ogg"},
    "Archives": {".zip", ".rar", ".7z", ".gz", ".tar"},
    "Installers": {".dmg", ".pkg", ".msi", ".exe", ".deb"},
}


def category(path):
    return next((k for k, v in CATEGORIES.items() if path.suffix.lower() in v), "Other")


def is_link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def walk(root, recursive, errors, max_files):
    todo = [root]
    records = []
    visited = set()
    while todo:
        directory = todo.pop()
        try:
            if is_link(directory):
                continue
            ds = directory.stat()
            identity = (ds.st_dev, ds.st_ino)
            if ds.st_ino and identity in visited:
                continue
            if ds.st_ino:
                visited.add(identity)
            for path in directory.iterdir():
                if path.name.startswith(".") or is_link(path):
                    continue
                if directory == root and path.name.casefold() == "organised":
                    continue
                try:
                    st = path.lstat()
                    if stat.S_ISDIR(st.st_mode):
                        if recursive:
                            todo.append(path)
                    elif stat.S_ISREG(st.st_mode):
                        records.append((path, st))
                        if len(records) > max_files:
                            raise ValueError("File limit exceeded; choose a smaller folder or increase --max-files")
                except OSError:
                    errors.append(str(path.relative_to(root)))
        except OSError:
            errors.append(str(directory.relative_to(root)))
    return sorted(records, key=lambda x: str(x[0].relative_to(root)).casefold())


def fingerprint(path, original):
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if is_link(path):
        raise OSError("Link")
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as file:
        before = os.fstat(file.fileno())
        def signature(s):
            return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if not stat.S_ISREG(before.st_mode) or signature(before) != signature(original):
            raise OSError("File changed before scan")
        digest = hashlib.sha256()
        remaining = before.st_size
        while remaining:
            block = file.read(min(1024 * 1024, remaining))
            if not block:
                raise OSError("File changed during scan")
            digest.update(block)
            remaining -= len(block)
        if file.read(1) or signature(os.fstat(file.fileno())) != signature(before):
            raise OSError("File changed during scan")
        return digest.hexdigest()


def scan(root, recursive=False, large_bytes=100_000_000,
         hash_limit=512_000_000, max_files=10000):
    root = Path(root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose a directory")
    if min(large_bytes, hash_limit, max_files) < 1:
        raise ValueError("Limits must be positive")
    errors = []
    records = walk(root, recursive, errors, max_files)
    by_size = defaultdict(list)
    groups = defaultdict(list)
    totals = defaultdict(lambda: {"files": 0, "bytes": 0})
    large, plan = [], []
    occupied = set()
    skipped_hashes = 0
    for path, st in records:
        relative = str(path.relative_to(root))
        kind = category(path)
        totals[kind]["files"] += 1
        totals[kind]["bytes"] += st.st_size
        if st.st_size >= large_bytes:
            large.append({"path": relative, "bytes": st.st_size})
        if st.st_size:
            by_size[st.st_size].append((path, st))
        if path.parent == root and kind != "Other":
            dest = Path("Organised") / kind / path.name
            # Case-insensitive collision checks for portable previews.
            n = 1
            while (str(dest).casefold() in occupied or
                   os.path.lexists(root / dest)):
                dest = Path("Organised") / kind / (path.stem + f" ({n})" + path.suffix)
                n += 1
            occupied.add(str(dest).casefold())
            plan.append({"source": relative, "proposed_destination": str(dest)})
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        if size > hash_limit:
            skipped_hashes += len(candidates)
            continue
        seen = set()
        for path, st in candidates:
            identity = (st.st_dev, st.st_ino)
            if st.st_ino and identity in seen:
                continue
            try:
                digest = fingerprint(path, st)
            except OSError:
                errors.append(str(path.relative_to(root)))
                continue
            seen.add(identity)
            groups[(size, digest)].append(str(path.relative_to(root)))
    duplicates = [{"bytes_per_file": size, "paths": paths}
                  for (size, digest), paths in groups.items() if len(paths) > 1]
    return {"schema_version": 1, "files": len(records),
            "total_bytes": sum(s.st_size for _, s in records),
            "categories": dict(totals), "large_files": sorted(large, key=lambda r: -r["bytes"]),
            "duplicate_groups": duplicates, "organisation_preview": plan,
            "skipped_large_duplicate_candidates": skipped_hashes,
            "unreadable_or_changed_paths": errors}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default=".")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--large-mb", type=int, default=100)
    parser.add_argument("--hash-limit-mb", type=int, default=512)
    parser.add_argument("--max-files", type=int, default=10000)
    args = parser.parse_args(argv)
    try:
        report = scan(args.directory, args.recursive, args.large_mb * 1_000_000,
                      args.hash_limit_mb * 1_000_000, args.max_files)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Scan failed: {exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
