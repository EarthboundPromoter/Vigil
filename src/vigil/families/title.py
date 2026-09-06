# -*- coding: utf-8 -*-
# The title flow (slice 1, ruling R11): the main menu's navigation column and
# quote frame, the start box, the difficulty pick, and preferences with the two
# volume bars. All menu mode.
#
# Eligibility is read from the scene lists (renpy/game.py context().scene_lists
# .layers, the bridge's screens endpoint) and honours the engine's own rule
# that the newest modal screen alone may hold focus (focus.py 325 to 327, 381,
# 438): confirm (modal, zorder 500) outranks everything; then the screens the
# game stacks over the menu (difficultypick and startbox hide the navigation
# column through hidemainmenu, screens.rpy 663 and 689); then preferences,
# which carries the navigation column inside its game_menu frame; then the
# main menu itself. Load, help, and about are reachable from here and belong
# to slice 4; they are reported once and left silent.

from vigil import log
from vigil import walker
from vigil.graph import Builder

# Priority order; the first shown wins. (family key, screens to declare)
_PRIORITY = [
    ("confirm", ["confirm"]),
    ("difficultypick", ["difficultypick"]),
    ("startbox", ["startbox"]),
    ("preferences", ["preferences"]),
    ("main_menu", ["main_menu"]),
]

_LATER = ("load", "save", "help", "about", "history", "journal", "inventory", "charactersheet")
# Log-once state, not a speech cache: exempt from host.reset (the invariant as
# amended 2026-09-05).
_reported = set()


def shown_screens():
    """{name: ScreenDisplayable} for every screen on the screens layer that is
    not on its way out: a screen in phase HIDE or OLD (renpy/display/screen.py
    287 to 288) is excluded from focus by the engine's own find_focusable
    (468 to 478), so it is not declared either (slice 1 review, 2026-09-05)."""
    out = {}
    try:
        import renpy
        import renpy.display.screen as SC
        hiding = (getattr(SC, "HIDE", 3), getattr(SC, "OLD", 4))
        sls = renpy.game.context().scene_lists
        for sle in sls.layers.get("screens", []):
            d = sle.displayable
            name = getattr(d, "screen_name", None)
            if name and getattr(d, "phase", None) not in hiding:
                out[name[0]] = d
    except Exception:
        log.exc(u"title.shown_screens")
    return out


def eligible():
    """(family key, [screen names]) or None when no title-flow family is up."""
    shown = shown_screens()
    for key, names in _PRIORITY:
        if all(n in shown for n in names):
            return key, names
    for n in _LATER:
        if n in shown and n not in _reported:
            _reported.add(n)
            log.note(u"title: screen %r is up and not covered in this slice" % (n,))
    return None


class Declared(object):
    """The result of one declaration: the render plus what the host needs."""

    def __init__(self):
        self.render = None
        self.nodes = []
        self.texts = []
        self.entry = []          # prose before the first control, spoken once on entry
        self.by_widget = {}


def declare(names):
    """Declare the named screens' controls; one Tab-stop per screen."""
    shown = shown_screens()
    b = Builder()
    out = Declared()
    for n in names:
        sd = shown.get(n)
        if sd is None:
            continue
        if sd.child is None:
            try:
                sd.update()
            except Exception:
                log.exc(u"title.declare update %s" % n)
        b.begin_stop(n)
        w = walker.Walk(b, n, sd)
        w.run()
        out.nodes.extend(w.nodes)
        out.texts.extend(w.texts)
        out.entry.extend(w.entry)
    try:
        out.render = b.build()
        if out.render is not None:
            # Land on the first control of a title screen, not on the first
            # checked radio of the whole screen (a taste call for the ledger).
            out.render.prefer_selected = False
    except Exception:
        log.exc(u"title.declare build")
        out.render = None
    for node in out.nodes:
        out.by_widget[id(node.widget)] = node
    return out
