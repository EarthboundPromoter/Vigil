# -*- coding: utf-8 -*-
# The map (slice 3; forks F3-2 to F3-7 and the checkpoint rulings D1 to D5,
# 2026-09-06). The two map screens, `map_display` (travel) and
# `map_onlyview` (view only), are one modal imagemap of image buttons placed
# by absolute position over a drawn peninsula (game/map.rpy 81 and 4253),
# with a tooltip frame the game draws one interaction after a hover.
# Declared as three Tab stops:
#
#   the table   a header row (name, heading, travel time, state; Enter on a
#               header runs its ring: ascending, descending, then the
#               default sort, nearest first) over every drawn place and
#               unexplored road, one row each; a row is one node whose cells
#               are read one at a time with Left and Right; the landing is
#               the current place (F3-3), or the nearest row where the game
#               draws only the flag (F3-6);
#   the roads   the road view: rooted on the current place, its exits
#               nearest first (a drawn road to a neighbour; a drawn road to
#               no drawn place, "Road, unnamed" with its direction, F3-7; an
#               unexplored road by the direction its arrow points); Right
#               follows a road and re-roots the view there, Left steps back,
#               and either at a dead end says so (D5); Enter stays the
#               game's own (the neighbour's or the arrow's button); on a
#               waypoint with no place button, "No roads from here.";
#   the rest    the screen's other controls in walk order: the legend toggle
#               and its rows, the tutorial hint, the mud frames, the close.
#
# A place speaks once, at the boundary where the game draws its tooltip
# frame (F3-2), composed from the node (name, heading, travel time, "locked",
# the count) and the rendered frame (the icon words, the description, the
# state sentence): the host holds the announcement until the frame is in the
# declared frames (families.Declared.frames) or one boundary has passed.
#
# Render first: the name is the tooltip's first line as the button carries
# it (the image-button convention since slice 1); the travel time is the
# tooltip's own "Travel time:" line, computed by the screen for every place
# before its button, so fresh at declaration; the heading and the distance
# come from the buttons' placement (style.xpos and ypos, the engine's own
# layout input, equal to the focus list's rectangles at launch 38), or from
# the flag's placement when no button is current; locked and current come
# from the idle art; the roads come from the file names of the segment
# images the screen added this interaction, through the table in roads.py.
# The icon placeholders in a tooltip are never resolved from the store
# (stale before the hover; ledger 20).

import math
import re

from vigil import lexicon
from vigil import log
from vigil import transcode
from vigil import walker
from vigil.families import Tune
from vigil.families import roads
from vigil.graph import ControlId, Part, Vtable
from vigil.graph.types import KIND_LABEL, KIND_VALUE, KIND_SELECTED, LEFT, RIGHT

SCREENS = ("map_display", "map_onlyview")
try:
    _INTS = (int, long)
except NameError:           # the engine is Python 2.7; the checks run on 3
    _INTS = (int,)
STOP_TABLE = "map:table"
STOP_ROADS = "map:roads"
DEADEND = "deadend"          # on_side's answer at a dead end (D5)

# The eight compass words, clockwise from north; the arrow files' stems.
_DIRS = (u"north", u"northeast", u"east", u"southeast", u"south", u"southwest", u"west", u"northwest")
_ARROW_DIRS = {u"up": 0, u"upright": 1, u"right": 2, u"downright": 3, u"down": 4,
               u"downleft": 5, u"left": 6, u"upleft": 7, u"smallup": 0}

# The header row's columns, in order; the default sort (nearest) is no column.
COLS = (u"name", u"heading", u"time", u"state")
_STATE_ORDER = {u"here": 0, u"reachable": 1, u"unexplored": 2, u"locked": 3}

_TRAVEL_RE = re.compile(r"Travel time:\s*(\d+):(\d\d)")
_NO_TIME = 10 ** 6

# Family state (module level; the host keeps the graph state).
_sort = [None, True]     # the column sorted on (None = nearest), ascending
_serial = [0]
_last_sd = [None]
_root = [None]           # the road view's root slug, None for the current place
_path = []               # slugs walked forward in the road view (Left steps back)
_unknown_logged = set()
_noflag_logged = [False]

# Structural keys are stop-qualified so the rest stop's keys never shift with
# the road view's exit count (launch 40: a remembered key for the rest stop
# resolved to a legend row after a re-root changed the ordinals).
_REST_BASE = 1000


def slug_of(filename):
    """The stem of a place button's idle image: "map/dolmenmap01hover.png"
    is "dolmen", "map/watchtowerhoverLOCKED.png" is "watchtower"."""
    base = filename.split(u"/")[-1]
    return re.sub(r"(map)?0?\d?(hover)?(LOCKED)?\.png$", u"", base)


def tune_for(name, shown):
    """The map screens in play, alone (the newest modal). The key changes
    on every show (a new ScreenDisplayable), so the cursor is fresh (ledger
    26); the road view's root and path reset with it."""
    if name not in SCREENS:
        return None
    sd = shown.get(name)
    if sd is not _last_sd[0]:
        _last_sd[0] = sd
        _serial[0] += 1
        _root[0] = None
        del _path[:]
    return ("map:%s:%d" % (name, _serial[0]), [name], _TUNE)


def on_header(col):
    """Enter on a header (D3 as amended): ascending, then descending, then
    the default sort; another header starts its own ring. Returns the line
    to speak."""
    if _sort[0] != col:
        _sort[0], _sort[1] = col, True
    elif _sort[1]:
        _sort[1] = False
    else:
        _sort[0], _sort[1] = None, True
    return sort_line()


def sort_line():
    if _sort[0] is None:
        return lexicon.get(u"map.sort", col=lexicon.get(u"map.sort.nearest"))
    return lexicon.get(u"map.sort.dir", col=lexicon.get(u"map.sort." + _sort[0]),
                       dir=lexicon.get(u"map.sort.asc" if _sort[1] else u"map.sort.desc"))


def on_side(node, direction):
    """Right on a road exit follows it (the view re-roots on the neighbour);
    Left steps back along the path; either at a dead end answers DEADEND
    (D5). Returns the id to land on (the new root's first exit, whose
    structural key is fixed), DEADEND, or None when not handled."""
    if getattr(node, "stop_key", None) != STOP_ROADS:
        return None
    screen = node.id.key[0]
    if direction == RIGHT:
        to = getattr(node, "road_to", None)
        if not to:
            return DEADEND if getattr(node, "road_exit", False) else None
        _path.append(getattr(node, "road_from", None))
        _root[0] = to
        return ControlId.structural((screen, u"roads", 1))
    if direction == LEFT:
        if not _path:
            return DEADEND if getattr(node, "road_exit", False) else None
        _root[0] = _path.pop()
        return ControlId.structural((screen, u"roads", 1))
    return None


def _travel(raw):
    m = _TRAVEL_RE.search(raw or u"")
    if not m:
        return None, _NO_TIME
    h, mn = int(m.group(1)), int(m.group(2))
    return lexicon.get(u"map.travel_time", h=h, m=mn), h * 4 + mn // 15


def _heading(cx, cy, tx, ty):
    """Compass sector 0 to 7 from (cx, cy) to (tx, ty), screen y downward."""
    dx, dy = tx - cx, cy - ty
    if abs(dx) < 1 and abs(dy) < 1:
        return None
    ang = math.degrees(math.atan2(dy, dx))
    return int(((90.0 - ang) % 360.0 + 22.5) // 45.0) % 8


class _Row(object):
    __slots__ = ("widget", "kind", "slug", "name", "label", "x", "y", "raw", "time", "quarters",
                 "locked", "current", "dirword", "dist", "sector", "awaits")

    def __init__(self):
        self.awaits = None
        self.dirword = None
        self.time = None
        self.quarters = _NO_TIME
        self.label = u""


class MapWalk(walker.Walk):
    """The map's own declaration: the table, the roads, then the generic
    walk for the rest with the map buttons kept out of it."""

    def run(self):
        root = self.sd.child
        if root is None:
            return
        self.buttons = []
        self.images = []          # (file name, xpos, ypos) of every drawn image
        self._collect(root, None)
        places, arrows = self._rows()
        current = None
        for r in places:
            if r.current:
                current = r
                break
        if current is not None:
            cx, cy = current.x, current.y
        else:
            # The game marks the player's position with the flag alone
            # (F3-6): its drawn placement is "here" for headings and
            # distances; no row says "here".
            flag = self._flag()
            cx, cy = flag if flag is not None else (0.0, 0.0)
            if flag is None and not _noflag_logged[0]:
                _noflag_logged[0] = True
                log.note(u"map: no current place and no flag drawn; headings and distances from the map's corner (logged once)")
        for r in places + arrows:
            r.dist = math.hypot(r.x - cx, r.y - cy)
            r.sector = _heading(cx, cy, r.x, r.y)
            r.label = self._label(r)
        rows = self._sorted(places + arrows)

        self.b.begin_stop(STOP_TABLE)
        self._header()
        landing = current if current is not None else (min(rows, key=lambda r: r.dist) if rows else None)
        for i, r in enumerate(rows):
            node = self._row_node(r, (self.name, u"table", i + 1))
            if node is not None and r is landing:
                self.b.set_start(node.id)
                self.started = True

        self.b.begin_stop(STOP_ROADS)
        self._roads(places, arrows, current)

        self.b.begin_stop(self.name)
        for r in places + arrows:
            self.exclude.add(id(r.widget))
        self.ordinal = _REST_BASE
        self._walk(root)

    # ---- collection ----

    def _collect(self, d, place):
        B, L, V, T = walker._types()
        if isinstance(d, B.Button):
            self.buttons.append(d)
            return
        here = _placement(d)
        if here[0] is not None:
            place = here
        fn = getattr(d, "filename", None)
        if isinstance(fn, basestring):
            fn = fn if isinstance(fn, unicode) else fn.decode("utf-8", "replace")
            self.images.append((fn, place[0] if place else None, place[1] if place else None))
        for k in walker._children(d):
            self._collect(k, place)

    def _flag(self):
        for fn, x, y in self.images:
            if fn.lower().endswith(u"map/flag.png") and x is not None and y is not None:
                return x + 32.0, y + 32.0
        return None

    def _rows(self):
        places, arrows = [], []
        for d in self.buttons:
            fn = walker.idle_image_filename(d) or u""
            low = fn.lower()
            xpos, ypos = _placement(d)
            if xpos is None or ypos is None:
                continue
            r = _Row()
            r.widget = d
            r.x, r.y = xpos + 32.0, ypos + 32.0     # the 64-pixel place art's centre
            r.locked = u"locked" in low
            r.raw = walker.resolve(walker.tooltip_text_of(d) or u"", self.sd)
            first = r.raw.split(u"\n")[0] if r.raw else u""
            r.name, _f = transcode.clean(first) if first else (u"", set())
            if u"/arrows/" in low:
                stem = re.sub(r"(hover)?(locked)?\.png$", u"", low.split(u"/")[-1])
                if stem not in _ARROW_DIRS:
                    if stem not in _unknown_logged:
                        _unknown_logged.add(stem)
                        log.note(u"map: arrow art %r has no direction in the table; not declared (logged once)" % (stem,))
                    continue
                r.kind = u"arrow"
                r.dirword = lexicon.get(u"map.dir." + _DIRS[_ARROW_DIRS[stem]])
                r.slug = u"arrow:%d:%d" % (xpos, ypos)
                r.current = False
                # The arrow's tooltip, when it has one, rides as detail from
                # the frame; it is never the label (a locked arrow carries
                # a sentence, "You can't currently reach this area.").
                if r.name:
                    r.awaits = r.name
                arrows.append(r)
            elif low.startswith(u"map/") and u"mapkey" not in low:
                r.kind = u"place"
                r.slug = slug_of(fn)
                r.current = u"hover" in low and not r.locked
                r.time, r.quarters = _travel(r.raw)
                if r.name:
                    r.awaits = r.name
                places.append(r)
        return places, arrows

    @staticmethod
    def _label(r):
        if r.kind == u"arrow":
            return lexicon.get(u"map.road.unexplored.dir", dir=r.dirword)
        return r.name

    def _sorted(self, rows):
        col, asc = _sort
        if col == u"name":
            key = lambda r: (r.label.lower(), r.dist)
        elif col == u"heading":
            key = lambda r: (-1 if r.current else (r.sector if r.sector is not None else 8), r.dist)
        elif col == u"time":
            key = lambda r: (0 if r.current else r.quarters, r.dist)
        elif col == u"state":
            key = lambda r: (_STATE_ORDER.get(self._state(r), 9), r.dist)
        else:
            key = lambda r: (r.dist, r.y, r.x)
        out = sorted(rows, key=key)
        return out if asc else list(reversed(out))

    @staticmethod
    def _state(r):
        if r.current:
            return u"here"
        if r.locked:
            return u"locked"
        if r.kind == u"arrow":
            return u"unexplored"
        return u"reachable"

    # ---- the table ----

    def _header(self):
        """The header row (D3): one cell per column; Enter runs the column's
        ring; the header of the active sort reads "selected". No engine
        widget behind it: the host clears the engine's focus there."""
        self.b.start_row(u"header")
        try:
            for i, col in enumerate(COLS):
                word = lexicon.get(u"map.col." + col)

                def selected(c=col):
                    return lexicon.get(u"qual.selected") if _sort[0] == c else None
                parts = [Part.static(word, KIND_LABEL), Part(selected, False, KIND_SELECTED)]
                node = self.b.add_item(ControlId.referenced(("maphead", col), (self.name, u"head", i + 1)),
                                       Vtable(parts, on_activate=lambda c=col: on_header(c)))
                if node is not None:
                    node.tooltip_text = None
                    self._stamp(node, None)
        finally:
            self.b.end_row()

    def _row_node(self, r, sid):
        heading = lexicon.get(u"map.here") if r.current else (
            lexicon.get(u"map.dir." + _DIRS[r.sector]) if r.sector is not None else u"")
        state = self._state(r)
        state_word = lexicon.get(u"qual.locked") if state == u"locked" else None
        if r.kind == u"arrow":
            values = [heading]
            ref = ("maparrow", int(r.x), int(r.y))
        else:
            values = [heading, r.time]
            ref = ("map", r.slug)
        parts = [Part.static(r.label, KIND_LABEL)]
        for v in values:
            if v:
                parts.append(Part.static(v, KIND_VALUE))
        if state_word:
            parts.append(Part.static(state_word, "state"))
        holder = {"text": None}
        parts.append(Part(lambda h=holder: h["text"], False, "detail"))
        node = self.b.add_item(ControlId.referenced(ref, sid), Vtable(parts))
        if node is None:
            return None
        node.frame_holder = holder
        node.await_frame = r.awaits
        node.frame_whole = (r.kind == u"arrow")
        node.tooltip_text = None
        node.cells = [(lexicon.get(u"map.col.name"), r.label),
                      (lexicon.get(u"map.col.heading"), heading or u""),
                      (lexicon.get(u"map.col.time"), r.time or u""),
                      (lexicon.get(u"map.col.state"), lexicon.get(u"map.state." + state))]
        self._stamp(node, r.widget)
        return node

    # ---- the road view ----

    def _roads(self, places, arrows, current):
        by_slug = dict((r.slug, r) for r in places)
        stems = []
        for fn, _x, _y in self.images:
            m = re.match(r"^(?:images/)?map/mapparts/(.+)\.png$", fn)
            if m:
                stems.append(m.group(1))
        edges, unknown, stubs = roads.edges(stems)
        for u in unknown:
            if u not in _unknown_logged:
                _unknown_logged.add(u)
                log.note(u"map: road segment %r is not in the road table; not attached (logged once)" % (u,))
        root_slug = _root[0]
        root = by_slug.get(root_slug) if root_slug else None
        if root is None:
            root = current
            _root[0] = current.slug if current is not None else None
        if root is None:
            # A waypoint with no place button (F3-6): the road view says so
            # and nothing else.
            self._prose_item(lexicon.get(u"map.roads.none"), None)
            return
        exits = []
        for e in edges:
            if root.slug in e:
                other = [s for s in e if s != root.slug]
                n = by_slug.get(other[0]) if other else None
                if n is not None:
                    exits.append((math.hypot(n.x - root.x, n.y - root.y), 0, n))
        for place, way in stubs:
            if place == root.slug:
                pos = roads.WAYPOINT_POS.get(way)
                d = math.hypot(pos[0] - root.x, pos[1] - root.y) if pos else 10 ** 5
                exits.append((d, 1, way))
        for a in arrows:
            near = min(places, key=lambda p: math.hypot(p.x - a.x, p.y - a.y)) if places else None
            if near is root:
                exits.append((math.hypot(a.x - root.x, a.y - root.y), 2, a))
        exits.sort(key=lambda t: (t[0], t[1]))
        self.b.push_context(lexicon.get(u"map.roads.from", name=root.name))
        try:
            if not exits:
                self._prose_item(lexicon.get(u"map.roads.none"), root.widget)
            for i, (_d, kind, r) in enumerate(exits):
                holder = {"text": None}
                if kind == 0:
                    label = lexicon.get(u"map.road.to", name=r.name)
                    values = [r.time]
                    ref = ("maproad", root.slug, r.slug)
                    widget, awaits, locked, to = r.widget, r.awaits, r.locked, r.slug
                elif kind == 1:
                    # A drawn road to no drawn place (F3-7): unnamed, with the
                    # direction it runs; nothing to press.
                    pos = roads.WAYPOINT_POS.get(r)
                    sec = _heading(root.x, root.y, pos[0], pos[1]) if pos else None
                    label = lexicon.get(u"map.road.unnamed")
                    values = [lexicon.get(u"map.dir." + _DIRS[sec]) if sec is not None else None]
                    ref = ("mapstub", root.slug, r)
                    widget, awaits, locked, to = None, None, False, None
                else:
                    label = r.label
                    values = []
                    ref = ("maparrowroad", root.slug, int(r.x), int(r.y))
                    widget, awaits, locked, to = r.widget, r.awaits, r.locked, None
                parts = [Part.static(label, KIND_LABEL)]
                for v in values:
                    if v:
                        parts.append(Part.static(v, KIND_VALUE))
                if locked:
                    parts.append(Part.static(lexicon.get(u"qual.locked"), "state"))
                parts.append(Part(lambda h=holder: h["text"], False, "detail"))
                node = self.b.add_item(ControlId.referenced(ref, (self.name, u"roads", i + 1)), Vtable(parts))
                if node is None:
                    continue
                node.frame_holder = holder
                node.await_frame = awaits
                node.frame_whole = (kind == 2)
                node.tooltip_text = None
                node.road_from = root.slug
                node.road_to = to
                node.road_exit = True
                self._stamp(node, widget)
        finally:
            self.b.pop_context()


def _placement(d):
    """The drawn position of a displayable, the way the engine places it:
    get_placement() (renpy/display/core.py 554), which a Transform answers
    from its own state. An `add "map/flag.png" xpos 830 ypos 264` compiles
    to a Transform around the image (sl2/sldisplayables.py 463 to 465) whose
    xpos and ypos never reach a style (transform.py 429 to 470), so the
    style alone gave the flag no position (the rework board). Whole-pixel
    positions only; a fraction is an alignment, not a place."""
    try:
        p = d.get_placement()
        x, y = p[0], p[1]
        if isinstance(x, _INTS) and isinstance(y, _INTS) and not isinstance(x, bool):
            return x, y
    except Exception:
        pass
    try:
        st = d.style
        x, y = st.xpos, st.ypos
        if isinstance(x, _INTS) and isinstance(y, _INTS) and not isinstance(x, bool):
            return x, y
    except Exception:
        pass
    return None, None


_TUNE = Tune(prefer_selected=False, prose_as_items=True, hud=False,
             walker=MapWalk, on_side=on_side)
