# -*- coding: utf-8 -*-
# Compile check for Vigil's sources under the game's own interpreter (ruling
# S1-6, the slice's green, part 1). Run from the repo root, never from inside
# the game tree, with -B so no bytecode is written:
#
#   & "C:\Program Files (x86)\Steam\steamapps\common\Roadwarden\lib\py2-windows-x86_64\python.exe" -B tools\pycheck.py
#
# Each .py under src/ (and bridge/src/) is compiled in memory the way the
# engine's importer compiles it (renpy/loader.py 977 to 1008: utf-8 decode, a
# BOM stripped, raw_unicode_escape re-encode, CR stripped, the two old future
# flags, dont_inherit); nothing is imported and nothing is written. Exit code 1
# on any failure.
#
# The scan before the compile exists because of launch 13 (2026-09-05): the
# raw_unicode_escape step leaves U+0080 to U+00FF as raw bytes, which are
# invalid UTF-8 inside a unicode literal, and Python 2.7's compile() then
# crashes the process rather than raising. Such a character is reported by
# file and line and counts as a failure; write it as a \u escape instead.

from __future__ import print_function
import __future__
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = [os.path.join(ROOT, "src"), os.path.join(ROOT, "bridge", "src")]
ENGINE_FLAGS = __future__.nested_scopes.compiler_flag | __future__.with_statement.compiler_flag


def latin1_range(text):
    """(line number, character) for every U+0080..U+00FF character in text."""
    hits = []
    for i, line in enumerate(text.split(u"\n")):
        for ch in line:
            if u"\x80" <= ch <= u"\xff":
                hits.append((i + 1, ch))
    return hits


def main():
    bad = 0
    n = 0
    for d in DIRS:
        for dirpath, dirnames, filenames in os.walk(d):
            for fn in sorted(filenames):
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                rel = os.path.relpath(path, ROOT)
                n += 1
                try:
                    f = open(path, "rb")
                    try:
                        raw = f.read()
                    finally:
                        f.close()
                    text = raw.decode("utf-8")
                    if text and text[0] == u"﻿":
                        text = text[1:]
                    hits = latin1_range(text)
                    if hits:
                        bad += 1
                        for ln, ch in hits:
                            print("FAIL %s:%d: U+%04X written literally; the engine's importer would crash on it, use a \\u escape"
                                  % (rel, ln, ord(ch)))
                        continue
                    src = text.encode("raw_unicode_escape").replace(b"\r", b"")
                    compile(src, path, "exec", ENGINE_FLAGS, 1)
                except Exception as e:
                    bad += 1
                    print("FAIL %s: %s" % (rel, e))
    print("pycheck: %d files, %d failed, python %s (engine compile path)" % (n, bad, sys.version.split()[0]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
