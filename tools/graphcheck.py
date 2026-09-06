# -*- coding: utf-8 -*-
# Self-check of the key-graph port, run under the game's own interpreter from
# the repo root (no engine, nothing written):
#
#   & "C:\Program Files (x86)\Steam\steamapps\common\Roadwarden\lib\py2-windows-x86_64\python.exe" -B tools\graphcheck.py
#
# A dev instrument, not a test suite (the slice's green is ruling S1-6). It
# exercises the behaviours the title flow leans on: menu wiring, stops, the
# down-right order, tier-1 recovery by backing key when a row vanishes, the
# closest-survivor fallback, selected landing, and the announcer's levels.

from __future__ import print_function
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil.graph import (ControlId, Builder, KeyGraph, Part, Vtable, ControlType, State,
                         UP, DOWN, LEFT, RIGHT, KIND_LABEL, KIND_SELECTED, KIND_POSITION, announcer)

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print("FAIL", what)


def item(label, ref=None, key=None, selected=False):
    parts = [Part.static(label, KIND_LABEL)]
    if selected:
        parts.append(Part.static(u"selected", KIND_SELECTED))
    return ControlId.referenced(ref, key if key is not None else ("k", label)), Vtable(parts)


def render_menu(rows, ctx=None, second_stop=None):
    b = Builder()
    b.begin_stop("main")
    if ctx:
        b.push_context(ctx)
    for r in rows:
        if isinstance(r, list):
            b.start_row("row")
            for (label, ref, sel) in r:
                b.add_item(*item(label, ref, selected=sel))
            b.end_row()
        else:
            label, ref, sel = r
            b.add_item(*item(label, ref, selected=sel))
    if ctx:
        b.pop_context()
    if second_stop:
        b.begin_stop("side")
        for (label, ref, sel) in second_stop:
            b.add_item(*item(label, ref, selected=sel))
    return b.build()


# 1. A plain vertical menu: down, down, up; edges stop.
rows = [(u"Continue", ("nav", "continue"), False), (u"Load", ("nav", "load"), False),
        (u"New Game", ("nav", "new"), False)]
state = State()
g = KeyGraph(lambda: render_menu(rows), state)
check(g.rerender(), "1 rerender")
check(g.current_node.id.reference == ("nav", "continue"), "1 first landing is the first row")
r = g.move(DOWN)
check(r.moved and r.to_node.id.reference == ("nav", "load"), "1 down lands on Load")
r = g.move(DOWN)
check(r.moved and r.to_node.id.reference == ("nav", "new"), "1 down lands on New Game")
r = g.move(DOWN)
check(not r.moved and r.to_node is r.from_node, "1 down at the bottom stays")
r = g.move_to_edge(UP)
check(r.moved and r.to_node.id.reference == ("nav", "continue"), "1 edge up returns to the top")
check(g.current_node.position_index == 1 and g.current_node.position_count == 3, "1 positions stamped 1 of 3")

# 2. Tier 1: the focused row keeps focus by backing key when the row above vanishes.
state = State()
g = KeyGraph(lambda: render_menu(rows), state)
g.rerender(); g.move(DOWN)   # on Load, structural key ("k", "Load")
rows2 = [(u"Load", ("nav", "load"), False), (u"New Game", ("nav", "new"), False)]
g = KeyGraph(lambda: render_menu(rows2), state)
check(g.rerender() and g.current_node.id.reference == ("nav", "load"), "2 focus follows the backing key")

# 3. Closest survivor: the focused row vanishes; land on the nearest earlier survivor.
state = State()
g = KeyGraph(lambda: render_menu(rows), state)
g.rerender(); g.move(DOWN); g.move(DOWN)   # on New Game
rows3 = [(u"Continue", ("nav", "continue"), False), (u"Load", ("nav", "load"), False)]
g = KeyGraph(lambda: render_menu(rows3), state)
check(g.rerender() and g.current_node.id.reference == ("nav", "load"), "3 nearest survivor is Load")

# 4. A horizontal row inside the menu, and the down-right order.
rows4 = [(u"Window", ("pref", "window"), True),
         [(u"Slow", ("cps", 130), False), (u"Fast", ("cps", 220), True), (u"Instant", ("cps", 0), False)],
         (u"Mute All", ("mute",), False)]
state = State()
g = KeyGraph(lambda: render_menu(rows4), state)
check(g.rerender(), "4 rerender")
g.move(DOWN)
check(g.current_node.id.reference == ("cps", 130), "4 down enters the row at its first item")
r = g.move(RIGHT)
check(r.moved and r.to_node.id.reference == ("cps", 220), "4 right within the row")
check(g.current_node.position_index == 2 and g.current_node.position_count == 3, "4 row positions 2 of 3")
r = g.move(DOWN)
check(r.moved and r.to_node.id.reference == ("mute",), "4 down leaves the row")
order = [k.reference for k in state.key_order]
check(order == [("pref", "window"), ("cps", 130), ("cps", 220), ("cps", 0), ("mute",)], "4 down-right order %r" % (order,))

# 5. Stops: Tab cycles; arrows never cross; the remembered position returns.
side = [(u"Settings", ("nav", "settings"), False), (u"Quit", ("nav", "quit"), False)]
state = State()
g = KeyGraph(lambda: render_menu(rows, second_stop=side), state)
g.rerender(); g.move(DOWN)               # Load
r = g.move_stop(1, True)
check(r.moved and r.to_node.id.reference == ("nav", "settings"), "5 Tab enters the side stop")
g.move(DOWN)                              # Quit
r = g.move(DOWN)
check(not r.moved, "5 arrows do not cross stops")
r = g.move_stop(1, True)
check(r.moved and r.to_node.id.reference == ("nav", "load"), "5 Tab wraps and returns to the remembered row")
r = g.move_stop(-1, True)
check(r.moved and r.to_node.id.reference == ("nav", "quit"), "5 Shift+Tab returns to the remembered side row")

# 6. Selected landing: first landing prefers the selected member of the stop.
state = State()
g = KeyGraph(lambda: render_menu(rows4), state)
g.rerender()
check(g.current_node.id.reference == ("pref", "window"), "6 selected member wins the first landing")

# 7. The announcer: levels on entering a context, sibling moves, and positions.
state = State()
g = KeyGraph(lambda: render_menu(rows, ctx=u"Display"), state)
g.rerender()
levels = announcer.compose(None, g.current_node)
check(levels is not None and len(levels) == 2, "7 entering from nothing yields two levels %r" % (levels,))
check(levels[0][0] == (KIND_LABEL, u"Display"), "7 context level first")
check(levels[1][0] == (KIND_LABEL, u"Continue") and levels[1][-1] == (KIND_POSITION, (1, 3)), "7 leaf then position %r" % (levels[1],))
frm = g.current_node
r = g.move(DOWN)
levels = announcer.compose(frm, r.to_node)
check(levels is not None and len(levels) == 1 and levels[0][0] == (KIND_LABEL, u"Load"), "7 sibling move reads the control only %r" % (levels,))

# 8. Control type: the role word merges in and the order applies.
slider = ControlType("slider", order=(KIND_LABEL, "role", "value"), common=lambda: [Part.static(u"slider", "role")])
b = Builder()
node = b.add_item(ControlId.structural(("bar", "music")),
                  Vtable([Part.static(u"70 percent", "value"), Part.static(u"Music Volume", KIND_LABEL)], control_type=slider))
rend = b.build()
parts = announcer.leaf_parts(rend.order[0])
check([p[1] for p in parts] == [u"Music Volume", u"slider", u"70 percent"], "8 type order label, role, value %r" % (parts,))

print("graphcheck: %d failures, python %s" % (len(fails), sys.version.split()[0]))
sys.exit(1 if fails else 0)
