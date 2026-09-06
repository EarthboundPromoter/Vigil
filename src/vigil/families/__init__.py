# -*- coding: utf-8 -*-
# Screen families: which shown screens are declared at a boundary and how each
# is tuned. The declaration itself is generic (walker.py reads the rendered
# tree); a family contributes eligibility and a Tune. Ruled 2026-09-05 (slice
# 2, "rough screens are fine"): a screen no family tunes is declared
# generically, so a popup, a modal, or a tab that opens mid-story is spoken as
# a plain list rather than lost; the slices that own those screens tune them.
#
# Eligibility honours the engine's own rule that the newest modal screen alone
# may hold focus (focus.py 325 to 327, 381, 438): a shown modal screen is
# declared alone; then text entry; then the story screen with the HUD and the
# quick menu as further stops; then the title flow; then anything else shown.

from vigil import log
from vigil import walker
from vigil.graph import Builder

# Never declared: the mod's own screen, the engine's internals, and the
# transient boxes that speak through their joins (notify) or carry nothing.
SKIP = frozenset(["_vigil_keys", "notify", "notifyimage", "skip_indicator", "say", "choice",
                  "splashscreenbug", "_developer", "_console", "_trace_screen", "_exception"])


class Tune(object):
    """How one family shapes the generic declaration."""

    def __init__(self, prefer_selected=True, exclude_ids=(), passage_id=None, start_pred=None,
                 hud=False, clock=None, yield_to_input=False, carry_stops=(), prose_as_items=False):
        self.prefer_selected = prefer_selected
        # A screen no family tunes: every rendered text is a read-only item
        # in walk order rather than entry prose, so a tab that lists forty
        # archive entries is walked one by one instead of dumped (the no
        # string dumps rule), and a popup's paragraph is the first item.
        self.prose_as_items = prose_as_items
        self.exclude_ids = tuple(exclude_ids)      # widget ids never walked (the dialogue texts)
        self.passage_id = passage_id               # widget id declared as the read-only passage node
        self.start_pred = start_pred               # callable(widget) -> True for the landing node
        self.hud = hud                             # mark HUD nodes for the status summary
        self.clock = clock                         # callable(widget) -> clock text for the clock button
        self.yield_to_input = yield_to_input       # no seat, no landing while a field is editable
        self.carry_stops = tuple(carry_stops)      # stop keys whose Tab memory survives a fresh state


# hud=True so a generic screen with the HUD up (map_display, doubleimage)
# still speaks the clock's time and answers Ctrl+S (the slice 2 board).
GENERIC = Tune(prose_as_items=True, hud=True)


class Declared(object):
    """The result of one declaration: the render plus what the host needs."""

    def __init__(self):
        self.render = None
        self.nodes = []
        self.texts = []
        self.entry = []          # prose before the first control, spoken once on entry
        self.by_widget = {}
        self.tune = GENERIC
        # True when the family names a landing predicate and no control met
        # it (a story screen with no rows yet): the cursor is placed silently
        # and nothing is announced until the player moves (launch 17).
        self.no_landing = False


def shown_screens():
    """[(name, ScreenDisplayable, zorder)] for every screen on the screens layer
    of the current context that is not on its way out (phase HIDE or OLD,
    renpy/display/screen.py 287 to 288, excluded from focus by find_focusable,
    468 to 478), in scene-list order."""
    out = []
    try:
        import renpy
        import renpy.display.screen as SC
        hiding = (getattr(SC, "HIDE", 3), getattr(SC, "OLD", 4))
        sls = renpy.game.context().scene_lists
        for sle in sls.layers.get("screens", []):
            d = sle.displayable
            name = getattr(d, "screen_name", None)
            if name and getattr(d, "phase", None) not in hiding:
                out.append((name[0], d, getattr(sle, "zorder", 0)))
    except Exception:
        log.exc(u"families.shown_screens")
    return out


def shown_map(entries):
    return dict((n, d) for (n, d, _z) in entries)


_families = None


def _registry():
    global _families
    if _families is None:
        from vigil.families import title, play
        _families = (title, play)
    return _families


def eligible(interaction):
    """(family key, [screen names], Tune) or None when nothing is up."""
    entries = shown_screens()
    if not entries:
        return None
    shown = shown_map(entries)
    title, play = _registry()

    # 1. The newest modal screen alone (highest zorder, latest shown).
    modals = [(z, i, n) for i, (n, d, z) in enumerate(entries)
              if n not in SKIP and getattr(d, "modal", False) and not callable(getattr(d, "modal", None))]
    if modals:
        modals.sort()
        name = modals[-1][2]
        fam = title.tune_for(name, shown)
        if fam is not None:
            return fam
        return ("modal:" + name, [name], GENERIC)

    # 2. Text entry.
    fam = play.input_family(shown, interaction)
    if fam is not None:
        return fam

    # 3. The story screen with the HUD and quick menu.
    fam = play.story_family(shown, interaction)
    if fam is not None:
        return fam

    # 4. The title flow.
    fam = title.eligible(shown)
    if fam is not None:
        return fam

    # 5. Anything else shown, generically: the latest-shown, highest-zorder
    # screen first, with the HUD screens as extra stops when they are up.
    rest = [(z, i, n) for i, (n, d, z) in enumerate(entries)
            if n not in SKIP and n not in play.HUD_SCREENS]
    hud = [s for s in play.HUD_SCREENS if s in shown]
    if not rest:
        if not hud:
            return None
        # Only HUD screens are up (the prologue before its first story
        # screen): they are the stops, so the HUD is never unreachable.
        return ("generic:hud", hud, GENERIC)
    rest.sort()
    name = rest[-1][2]
    names = [name] + hud
    return ("generic:" + name, names, GENERIC)


def declare(names, tune):
    """Declare the named screens' controls; one Tab-stop per screen."""
    entries = shown_screens()
    shown = shown_map(entries)
    b = Builder()
    out = Declared()
    out.tune = tune
    for n in names:
        sd = shown.get(n)
        if sd is None:
            continue
        if sd.child is None:
            try:
                sd.update()
            except Exception:
                log.exc(u"families.declare update %s" % n)
        b.begin_stop(n)
        w = walker.Walk(b, n, sd, tune)
        w.run()
        out.nodes.extend(w.nodes)
        out.texts.extend(w.texts)
        out.entry.extend(w.entry)
        if n == names[0] and tune.start_pred is not None and not w.started:
            out.no_landing = True
    try:
        out.render = b.build()
        if out.render is not None:
            out.render.prefer_selected = tune.prefer_selected
    except Exception:
        log.exc(u"families.declare build")
        out.render = None
    # Widget to node, for the mirror's lookups (the engine's focus moved:
    # which of Vigil's items is that?). Only a widget that backs exactly one
    # node is listed: every prose item of a viewport, and the passage, stamp
    # the viewport itself as their widget, and a map keyed by widget kept
    # the last of them, so the entry landing on the Archive tab was moved
    # to the last entry one boundary later (the slice 2 board, blocker 1).
    counts = {}
    for node in out.nodes:
        counts[id(node.widget)] = counts.get(id(node.widget), 0) + 1
    for node in out.nodes:
        if counts.get(id(node.widget), 0) == 1:
            out.by_widget[id(node.widget)] = node
    return out
