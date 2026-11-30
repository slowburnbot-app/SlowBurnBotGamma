#!/usr/bin/env python3
"""CRLF-safe exact-text replacement for the repo files that use CRLF line endings
(app/routers/*.py, bot-client/*.py, some frontend files).

A text-mode rewrite changes every line ending, and a multi-line string with "\\n" does not
match a CRLF file. This helper reads the file untouched, matches on LF text, replaces, and
writes the original ending back. It refuses a file with mixed endings.

Command line (old and new text from files, so no shell quoting problems):
    python3 scripts/crlfedit.py FILE --old-file OLD.txt --new-file NEW.txt [--count N]
    python3 scripts/crlfedit.py FILE --old 'one line' --new 'other line'
    python3 scripts/crlfedit.py FILE --check          # print the line ending style only

From Python:
    sys.path.insert(0, "scripts"); from crlfedit import edit
    edit("bot-client/burnBot_seeds.py", old_text, new_text)

The old text must match exactly COUNT times (default 1), else nothing is written.
"""
import argparse
import sys


def line_endings(raw):
    """(crlf_count, bare_lf_count) of a file text."""
    crlf = raw.count("\r\n")
    return crlf, raw.count("\n") - crlf


def edit(path, old, new, count=1):
    with open(path, newline="") as f:
        raw = f.read()
    crlf, bare = line_endings(raw)
    if crlf and bare:
        raise ValueError(f"{path}: mixed line endings ({crlf} CRLF, {bare} LF) - edit it by hand")
    text = raw.replace("\r\n", "\n")
    found = text.count(old)
    if found != count:
        raise ValueError(f"{path}: expected {count} match(es), found {found} for: {old[:60]!r}")
    text = text.replace(old, new)
    if crlf:
        text = text.replace("\n", "\r\n")
    with open(path, "w", newline="") as f:
        f.write(text)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--old")
    ap.add_argument("--new")
    ap.add_argument("--old-file")
    ap.add_argument("--new-file")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--check", action="store_true", help="print the line ending style and stop")
    a = ap.parse_args()

    if a.check:
        with open(a.file, newline="") as f:
            crlf, bare = line_endings(f.read())
        print(f"{a.file}: {crlf} CRLF, {bare} LF")
        return 0

    def text(inline, path):
        if path:
            with open(path, newline="") as f:
                return f.read().replace("\r\n", "\n")
        return inline

    old, new = text(a.old, a.old_file), text(a.new, a.new_file)
    if old is None or new is None:
        ap.error("give --old/--new or --old-file/--new-file")
    try:
        n = edit(a.file, old, new, a.count)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{a.file}: replaced {n} match(es)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
