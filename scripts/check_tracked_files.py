#!/usr/bin/env python3
"""Fail when Git tracks a file that may contain private financial data.

Only file names are checked. The file contents are never read or printed.
"""

import re
import subprocess
import sys

# Keep these lists in step with .gitignore; a backend test compares the two.
BLOCKED_EXTENSIONS = (
    # Bank statements
    "camt", "csv", "mt940", "mt942", "sta", "ofx", "qif", "qfx", "pdf", "tsv", "xml",
    # Archives
    "7z", "bz2", "gz", "rar", "tar", "tgz", "xz", "zip", "zst",
    # Spreadsheets
    "ods", "xls", "xlsb", "xlsm", "xlsx",
    # Databases
    "db", "db-journal", "db-shm", "db-wal",
    "sqlite", "sqlite-journal", "sqlite-shm", "sqlite-wal",
    "sqlite3", "sqlite3-journal", "sqlite3-shm", "sqlite3-wal",
)  # fmt: skip
BACKUP_SUFFIXES = ("bak", "old", "orig")
# The only place where such files may be tracked. Invented data only.
FIXTURE_DIRECTORY = "backend/tests/fixtures/"

BLOCKED_NAME = re.compile(
    rf"\.({'|'.join(map(re.escape, BLOCKED_EXTENSIONS))})"
    rf"(\.({'|'.join(BACKUP_SUFFIXES)})|~)?\Z",
    re.IGNORECASE,
)


def tracked_files() -> list[str]:
    output = subprocess.run(
        ["git", "ls-files", "-z", "--full-name", "--", ":/"],
        check=True,
        capture_output=True,
    ).stdout
    return [name.decode(errors="replace") for name in output.split(b"\0") if name]


def main() -> int:
    blocked = [
        name
        for name in tracked_files()
        if BLOCKED_NAME.search(name) and not name.startswith(FIXTURE_DIRECTORY)
    ]
    if not blocked:
        print("Privacy guard: no forbidden files are tracked.")
        return 0

    print(
        "Privacy guard: these tracked files may contain private data:",
        *(f"  {name}" for name in blocked),
        f"Only invented fixtures in {FIXTURE_DIRECTORY} are allowed.",
        "Remove them with 'git rm --cached <file>'. If a commit with real data",
        "was already pushed, the history must be cleaned as well.",
        sep="\n",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
