# -*- coding: utf-8 -*-
# The old tunnel's exploration picture (slice 4, 2026-09-07; the gate ledger
# L5 to L16). The `oldtunnel` screen rides the story loop as an overlay
# (zorder 8, game/screens.rpy 4675 onward; shown from areas/oldtunnel1.rpy
# and oldtunnel2.rpy) and draws a hand-drawn map that fills in one scrap per
# section found, with a pulsing marker on the section the player stands in.
# It holds no text and nothing to click: the one visual-only progress render
# outside the map (TRANSCODE_AUDIT.md, "synthesize"). Vigil gives it a Tab
# stop of the story family:
#
#   a directional walk over the sections the picture has drawn, one node
#   each; Up, Down, Left and Right take the join on that heading (a
#   diagonal join answers to whichever of its component arrows is free,
#   L12); an arrow with no join says so with its heading; the node the
#   player stands in speaks "here" and is the landing on every arrival;
#   each node speaks the game's own word for the place, its state when the
#   picture draws one (the bronze gate, opened), and its exits with their
#   headings (the mapped ones only: nothing unmapped is ever spoken).
#
# Render first (L14): which sections are mapped and which is current come
# from the screen's rendered tree, as the map reads its drawn images: a
# plain scrap image is a mapped section; the scrap drawn inside the pulsing
# ATL image (game/images.rpy 578 to 661) is the current one; the "19a" file
# is the far chamber's changed state. The store's position is the fallback,
# read only when the tree yields no marker, and logged once. No count is
# spoken (L5): the picture's background is a plain field with no outline.

import re

from vigil import lexicon
from vigil import log
from vigil import walker
from vigil.families import tunneltable as T
from vigil.graph import ControlId, Part, Vtable
from vigil.graph.types import KIND_LABEL, KIND_VALUE

SCREEN = "oldtunnel"
_SCRAP_RE = re.compile(r"oldtunnelscrap(\d\d)(a?)\.png$", re.IGNORECASE)
_MAX_DEPTH = 14

_fallback_logged = [False]
_noun_logged = set()


def on_edge(node, direction):
    """The family's own edge line for an arrow with no join on a tunnel
    node: "No passage north." None on any other node (the host's list
    words then apply)."""
    if not getattr(node, "tunnel", False):
        return None
    heading = T.ARROW_HEADING.get(direction)
    if heading is None:
        return None
    return lexicon.get(u"tunnel.edge", dir=lexicon.get(u"map.dir." + heading))


def _is_atl(d):
    try:
        import renpy.display.transform as TR
        return isinstance(d, TR.ATLTransform)
    except Exception:
        return False


class TunnelWalk(walker.Walk):
    """The picture's declaration: raw-mode nodes with one edge per arrow."""

    def run(self):
        root = self.sd.child
        if root is None:
            return
        self.drawn = []              # (section, variant, under the pulsing image)
        self._collect(root, False, 0)
        mapped, current, opened = self._read()
        if not mapped:
            # The screen is up but draws nothing (it empties itself while a
            # map screen is shown): no stop.
            return
        order = sorted(mapped)
        if current is not None and current in mapped:
            order.remove(current)
            order.insert(0, current)         # the landing on every arrival (L16)
        ids = {}
        self.b.push_context(lexicon.get(u"tunnel.stop"), positions=False, key=("tunnel",))
        try:
            for n in order:
                node = self._node(n, n == current, opened and n == 19, mapped)
                if node is not None:
                    ids[n] = node.id
            for n in order:
                if n not in ids:
                    continue
                for arrow, m in T.arrows(n).items():
                    if m in ids:
                        self.b.connect(ids[n], arrow, ids[m])
        finally:
            self.b.pop_context()

    # ---- collection ----

    def _collect(self, d, under_atl, depth):
        if depth > _MAX_DEPTH:
            return
        atl = under_atl or _is_atl(d)
        fn = getattr(d, "filename", None)
        if isinstance(fn, basestring):
            fn = fn if isinstance(fn, unicode) else fn.decode("utf-8", "replace")
            m = _SCRAP_RE.search(fn.replace(u"\\", u"/"))
            if m:
                self.drawn.append((int(m.group(1)), m.group(2).lower(), atl))
        for k in walker._children(d):
            self._collect(k, atl, depth + 1)

    def _read(self):
        mapped = set()
        current = None
        opened = False
        for n, variant, atl in self.drawn:
            n = T.fold(n)
            if n not in T.NOUNS:
                continue
            mapped.add(n)
            if variant == u"a":
                opened = True
            if atl and current is None:
                current = n
        if current is None and mapped:
            current = self._position_fallback(mapped)
        return mapped, current, opened

    @staticmethod
    def _position_fallback(mapped):
        """The store's position when the tree showed no pulsing marker
        (a tree shape the collector did not foresee): the same value the
        screen's own conditions read. Logged once."""
        try:
            import renpy
            pos = getattr(renpy.store, "oldtunnel_exploration_position", None)
        except Exception:
            pos = None
        if not _fallback_logged[0]:
            _fallback_logged[0] = True
            log.note(u"tunnel: no pulsing marker found in the drawn tree; backing read of the position (%r), logged once" % (pos,))
        try:
            pos = T.fold(int(pos))
        except Exception:
            return None
        return pos if pos in mapped else None

    # ---- the nodes ----

    def _noun(self, n):
        key = T.NOUNS.get(n)
        word = lexicon.get(key) if key else u""
        if not word and n not in _noun_logged:
            _noun_logged.add(n)
            log.note(u"tunnel: section %d has no noun in the table; spoken as its number" % n)
        return word or unicode(n)

    def _node(self, n, current, opened, mapped):
        parts = [Part.static(self._noun(n), KIND_LABEL)]
        if current:
            parts.append(Part.static(lexicon.get(u"map.here"), KIND_VALUE))
        if opened:
            parts.append(Part.static(lexicon.get(u"tunnel.opened"), "state"))
        exits = [lexicon.get(u"tunnel.exit", noun=self._noun(m), dir=lexicon.get(u"map.dir." + h))
                 for h, m in T.exits(n) if m in mapped]
        if exits:
            parts.append(Part.static(lexicon.get(u"tunnel.exits", list=lexicon.SEP.join(exits)), "detail"))
        node = self.b.add_node(ControlId.referenced(("tunnel", n), (self.name, u"tunnel", n)), Vtable(parts))
        if node is None:
            return None
        node.tunnel = True
        node.tooltip_text = None
        self._stamp(node, None)          # no widget: the engine's focus is cleared under it
        return node
