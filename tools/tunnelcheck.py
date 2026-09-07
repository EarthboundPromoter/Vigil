# -*- coding: utf-8 -*-
# Self-check of the old tunnel's table (slice 4, 2026-09-07; the gate ledger
# L11 and L12), run under the game's own interpreter from the repo root, no
# engine, nothing written:
#
#   & "C:\Program Files (x86)\Steam\steamapps\common\Roadwarden\lib\py2-windows-x86_64\python.exe" -B tools\tunnelcheck.py
#
# Asserts that the table is a picture that can be walked: every join runs
# both ways with opposite headings; every section with a noun is joined to
# the rest; every noun has a lexicon entry; and, under the component rule,
# every join of every section answers to exactly one arrow with no arrow
# claimed twice, so a single arrow press is never ambiguous.

from __future__ import print_function
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil.families import tunneltable as T
from vigil import lexicon

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print("FAIL", what)


# 1. Symmetry and headings.
for n, joins in T.JOINS.items():
    check(n in T.NOUNS, "join from section %d, which has no noun" % n)
    for h, m in joins.items():
        check(h in T.HEADINGS, "section %d: unknown heading %r" % (n, h))
        check(m in T.NOUNS, "section %d -> %d: target has no noun" % (n, m))
        back = T.JOINS.get(m, {})
        check(back.get(T.OPPOSITE.get(h)) == n,
              "section %d -> %d %s has no %s join back" % (n, m, h, T.OPPOSITE.get(h)))
    seen = {}
    for h, m in joins.items():
        check(m not in seen, "section %d joins %d twice (%s and %s)" % (n, m, seen.get(m), h))
        seen[m] = h

# 2. Every section is joined (the fold aside).
for n in T.SECTIONS:
    check(n in T.JOINS and T.JOINS[n], "section %d has no joins" % n)
for f, to in T.FOLD.items():
    check(f not in T.NOUNS and to in T.NOUNS, "fold %d -> %d is not a section-less piece onto a section" % (f, to))

# 3. Connected.
seen = set()
todo = [T.SECTIONS[0]]
while todo:
    n = todo.pop()
    if n in seen:
        continue
    seen.add(n)
    todo.extend(T.JOINS.get(n, {}).values())
check(seen == set(T.SECTIONS), "sections unreachable from %d: %r" % (T.SECTIONS[0], sorted(set(T.SECTIONS) - seen)))

# 4. The component rule leaves nothing over and claims no arrow twice.
for n in T.SECTIONS:
    arrows = T.arrows(n)
    targets = sorted(arrows.values())
    check(len(targets) == len(set(targets)), "section %d: an arrow answers two joins %r" % (n, arrows))
    check(set(targets) == set(T.JOINS[n].values()),
          "section %d: a join answers to no arrow (%r vs %r)" % (n, arrows, T.JOINS[n]))
    for a in arrows:
        check(a in (T.UP, T.DOWN, T.LEFT, T.RIGHT), "section %d: bad arrow %r" % (n, a))

# 5. Words.
for n, key in T.NOUNS.items():
    check(bool(lexicon.get(key)), "section %d: no lexicon entry for %r" % (n, key))
for key in (u"tunnel.stop", u"tunnel.exits", u"tunnel.exit", u"tunnel.edge", u"tunnel.opened", u"map.here"):
    check(key in lexicon._TABLE, "no lexicon entry for %r" % key)
for h in T.HEADINGS:
    check(bool(lexicon.get(u"map.dir." + h)), "no heading word for %r" % h)

# 6. A sample utterance per section, for the ear (nothing asserted).
for n in T.SECTIONS:
    noun = lexicon.get(T.NOUNS[n])
    ex = lexicon.SEP.join(lexicon.get(u"tunnel.exit", noun=lexicon.get(T.NOUNS[m]), dir=lexicon.get(u"map.dir." + h))
                          for h, m in T.exits(n))
    keys = " ".join("%s=%d" % (a, m) for a, m in sorted(T.arrows(n).items()))
    print("%2d  %s, %s   [%s]" % (n, noun, lexicon.get(u"tunnel.exits", list=ex), keys))

print("tunnelcheck:", "OK" if not fails else "%d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
