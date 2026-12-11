#!/usr/bin/env python3
"""Fail when a PyInstaller build needs a newer glibc than the runtime image has.

Usage:  python scripts/check_glibc.py <binary or folder> --max <X.Y>
        (a onefile binary needs PyInstaller: the release job installs it;
        a onedir folder needs no PyInstaller)

Why: PyInstaller binds the bundled libraries to the glibc of the build host. v1.220 was
built on a runner with glibc 2.42, the runtime image has 2.41, and the container stopped at
start with "GLIBC_2.42 not found" while the release run was green (2026-11-20).

How: the onefile bundle is compressed, so a text scan of the binary finds only the
bootloader (GLIBC_2.14). Each bundled library is read from the archive instead, and the
highest "GLIBC_X.Y" symbol version in it is taken. For a onedir folder, each ELF file in the
folder (the libraries, the bootloader, and other programs) is read as it is.

Exit 0: every library needs <= --max. Exit 1: a library needs more (each one is listed).
Exit 2: the binary, the archive, or the folder cannot be read, or it holds no library (a
green result with nothing checked would be worse than a failure).
"""
import argparse
import os
import re
import sys

GLIBC_RE = re.compile(rb"GLIBC_(\d+)\.(\d+)(?:\.(\d+))?")


def highest(data):
    """Highest GLIBC_X.Y[.Z] version in `data` as a tuple, or None."""
    found = [tuple(int(g) for g in m.groups() if g is not None) for m in GLIBC_RE.finditer(data)]
    return max(found) if found else None


def fmt(version):
    return ".".join(str(n) for n in version)


def parse_version(text):
    try:
        return tuple(int(p) for p in text.split("."))
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a version: {text!r}")


def libraries(binary):
    """Yield (name, bytes) of every bundled shared library, then the bootloader itself."""
    from PyInstaller.archive.readers import CArchiveReader

    reader = CArchiveReader(binary)
    names = [n for n in reader.toc if re.search(r"\.so(\.|$)", n)]
    if not names:
        raise ValueError("no shared library in the archive")
    for name in names:
        yield name, reader.extract(name)
    with open(binary, "rb") as fh:
        yield "(bootloader)", fh.read(2_000_000)   # the ELF part in front of the archive


def folder_libraries(folder):
    """Yield (path, bytes) of every ELF file in a onedir build folder. Links are skipped
    (their targets are read once), and so is each file that is not ELF."""
    found_library = False
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for fname in sorted(files):
            path = os.path.join(root, fname)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            with open(path, "rb") as fh:
                data = fh.read()
            if not data.startswith(b"\x7fELF"):
                continue
            if re.search(r"\.so(\.|$)", fname):
                found_library = True
            yield os.path.relpath(path, folder), data
    if not found_library:
        raise ValueError("no shared library in the folder")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("binary", help="a onefile binary, or the folder of a onedir build")
    ap.add_argument("--max", required=True, type=parse_version, help="glibc of the runtime image, e.g. 2.41")
    args = ap.parse_args(argv)

    source = folder_libraries if os.path.isdir(args.binary) else libraries
    try:
        results = [(name, highest(data)) for name, data in source(args.binary)]
    except Exception as exc:   # unreadable file, wrong PyInstaller version, empty archive
        print(f"check_glibc: cannot read {args.binary}: {exc}", file=sys.stderr)
        return 2

    versions = [(n, v) for n, v in results if v]
    top = max(versions, key=lambda nv: nv[1]) if versions else None
    bad = sorted((n, v) for n, v in versions if v > args.max)
    print(f"check_glibc: {len(results)} libraries read; "
          f"highest need: {fmt(top[1]) if top else 'none'}{f' ({top[0]})' if top else ''}; "
          f"runtime glibc: {fmt(args.max)}")
    if bad:
        for name, v in bad:
            print(f"  TOO NEW: {name} needs GLIBC_{fmt(v)}", file=sys.stderr)
        print(f"check_glibc: FAIL - {len(bad)} librar{'y' if len(bad) == 1 else 'ies'} need more than glibc {fmt(args.max)}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
