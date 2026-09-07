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
                 hud=False, clock=None, yield_to_input=False, carry_stops=(), prose_as_items=False,
                 title_level=False, stop_box=None, cell_rows=False, relabel=None,
                 counts=True, locked_art=False, cell_values=False,
                 walker=None, on_side=None, on_sort=None, page_level=False, tooltip_kind=None,
                 walkers=None, on_edge=None):
        self.prefer_selected = prefer_selected
        # Slice 4, the tunnel (ledger L13, L15): a walk class per screen name
        # where one family declares screens of different shapes (the story
        # family's tunnel picture beside the nvl screen), consulted before
        # `walker`; and the family's own line for an arrow with no move on
        # a node it owns ("No passage north."), in place of the list words.
        self.walkers = walkers or {}               # screen name -> Walk subclass
        self.on_edge = on_edge                     # callable(node, direction) -> the line to speak, or None
        # The kind of control this family's tooltips belong to, for the
        # player's tooltips setting (config.tooltips: appended or invoked;
        # ruled 2026-09-06). None means the general text-button kind.
        self.tooltip_kind = tooltip_kind
        # The save and load tabs (ruled 2026-09-06, chunk A, amended): the
        # page is a level over the slot grid ("Page 1", or the automatic and
        # quick pages' own words, from the page row's selected button) and
        # the landing is the first slot, so entry composes "Save, Page 1,
        # empty slot, 1 of 6"; the page-name line stays a control above the
        # grid with its own text.
        self.page_level = page_level
        # Slice 3, the map (F3-2 to F3-4): a family's own walk class in place
        # of the generic one; Left and Right on a node with no row neighbour
        # (the road view's re-root); Ctrl+Left and Ctrl+Right (the table's
        # sort).
        self.walker = walker                       # Walk subclass, or None for walker.Walk
        self.on_side = on_side                     # callable(node, direction) -> True when handled (rerender follows)
        self.on_sort = on_sort                     # callable(delta) -> the spoken sort line, or None
        self.cell_values = cell_values             # a fixed box of one button and texts: the texts are its value (the inventory)
        self.counts = counts                       # False: no "n of m" anywhere on the screen (the character sheet)
        self.locked_art = locked_art               # an image button drawing a "locked" file is not owned (the inventory)
        # Slice 3, the game-menu tabs (ledger entries 1, 4, 5, 6):
        self.title_level = title_level             # the screen's rendered title label is the level, not an item
        self.stop_box = stop_box                   # callable(buttons) -> stop key for a box that is its own Tab stop
        self.cell_rows = cell_rows                 # a grid cell's controls are one row; the first counts among cells
        self.relabel = relabel or {}               # rendered label -> spoken word, or callable(sd) -> that dict (the page row's symbols)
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
        self.frames = []         # the tooltip frames' rendered texts (F3-2)
        self.by_widget = {}
        self.tune = GENERIC
        # True when the family names a landing predicate and no control met
        # it (a story screen with no rows yet): the cursor is placed silently
        # and nothing is announced until the player moves (launch 17).
        self.no_landing = False

    def node_for(self, widget):
        """The node backed by exactly this widget object, or None. The map is
        keyed by id(), and CPython recycles the id of a freed widget, so a
        stale focus after a rebuild could hash onto a live node and reopen
        the seat-versus-restart alternation (the slice 3 storm reading,
        2026-09-06); the identity test closes that."""
        if widget is None:
            return None
        node = self.by_widget.get(id(widget))
        if node is None or node.widget is not widget:
            return None
        return node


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
        from vigil.families import title, play, menu, map as mapfam, popups
        _families = (title, play, menu, mapfam, popups)
    return _families


def eligible(interaction):
    """(family key, [screen names], Tune) or None when nothing is up."""
    entries = shown_screens()
    if not entries:
        return None
    shown = shown_map(entries)
    title, play, menu, mapfam, popups = _registry()

    # 1. The newest modal screen alone (highest zorder, latest shown).
    modals = [(z, i, n) for i, (n, d, z) in enumerate(entries)
              if n not in SKIP and getattr(d, "modal", False) and not callable(getattr(d, "modal", None))]
    if modals:
        modals.sort()
        name = modals[-1][2]
        fam = title.tune_for(name, shown)
        if fam is not None:
            return fam
        # The map (slice 3): the two map screens, modal, in play.
        fam = mapfam.tune_for(name, shown)
        if fam is not None:
            return fam
        # The popups (slice 3): wait, rest, shop, job, narration.
        fam = popups.tune_for(name, shown)
        if fam is not None:
            return fam
        return ("modal:" + name, [name], GENERIC)

    # 2. Text entry.
    fam = play.input_family(shown, interaction)
    if fam is not None:
        return fam

    # 2b. A game-menu tab in play (slice 3): its own context, no story
    # screen beside it; before the title flow, which would otherwise take
    # the preferences screen.
    fam = menu.eligible(shown)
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
    walks = []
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
        W = tune.walkers.get(n) or tune.walker or walker.Walk
        w = W(b, n, sd, tune)
        # Only the first screen's walk may place the landing: a further stop
        # whose buttons also meet the landing predicate (the selling
        # overlay's Jump buttons beside a story menu, launch 45) must not
        # move it off the story's first row.
        w.primary = (n == names[0])
        w.run()
        out.nodes.extend(w.nodes)
        out.texts.extend(w.texts)
        out.entry.extend(w.entry)
        out.frames.extend(getattr(w, "frames", []))
        walks.append(w)
        if n == names[0] and tune.start_pred is not None and not w.started:
            out.no_landing = True
    try:
        out.render = b.build()
        if out.render is not None:
            out.render.prefer_selected = tune.prefer_selected
            for w in walks:
                w.restamp_cells()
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
