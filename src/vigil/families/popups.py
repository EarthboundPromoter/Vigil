# -*- coding: utf-8 -*-
# The modal popups in play (slice 3; ruling R9: "graph, one stop each"):
# the wait screen (screens.rpy 4938), the rest screen (rest.rpy 6), the shop
# (shop.rpy 10), the mundane job (shop.rpy 3053), and the narration box
# (screens.rpy 5034). Each is `hbox: [a side column of fixed cells] frame:
# vbox: ...` over a dimming overlay: the side column holds the coin display,
# the ration button, the ritual buttons, and the closing arrow; the frame
# holds the content, cards of a label, an image, a text, and a button or two.
#
# Shape (ledger, slice 3): the content frame is the screen's stop and the
# landing is its first item (a card's heading, or the narration box's
# paragraph); the side column is its own Tab stop, as the game-menu column
# is (ledger 6); a fixed cell's count text rides its icon button as a value
# ("coins, 12"; the inventory's idiom, ledger 12); the closing arrow and the
# coin and ration icons take the table's words for their art; a row of
# effect icons speaks as one line ("Vitality plus 1, Pneuma plus 3"). The
# declaration itself is the generic walk. The selling overlay is not a
# popup: it is a Tab stop of the story family while shown (play.py).

from vigil import walker
from vigil.families import Tune

SCREENS = ("waitscreen", "restscreen", "shopscreen", "mundanejob", "world_popupnarration_box")
STOP_COLUMN = "popup:column"


def tune_for(name, shown):
    if name not in SCREENS:
        return None
    return ("popup:" + name, [name], _TUNE)


class PopupWalk(walker.Walk):
    """The generic walk with the side column as its own stop and the
    landing on the content's first item."""

    def run(self):
        root = self.sd.child
        if root is None:
            return
        B, L, V, T = walker._types()
        hb = self._content_box(root)
        if hb is None:
            self._walk(root)
            return
        column = [k for k in walker._children(hb) if not isinstance(k, L.Window) or isinstance(k, B.Button)]
        content = [k for k in walker._children(hb) if isinstance(k, L.Window) and not isinstance(k, B.Button)]
        if column and content:
            self.b.begin_stop(STOP_COLUMN)
            for k in column:
                self._walk(k)
            self.b.begin_stop(self.name)
        before = len(self.nodes)
        for k in (content or walker._children(hb)):
            self._walk(k)
        if len(self.nodes) > before:
            self.b.set_start(self.nodes[before].id)
            self.started = True

    def _content_box(self, d, depth=6):
        """The first horizontal box that holds a frame (a Window that is not
        a button) among its children, or None."""
        B, L, V, T = walker._types()
        if depth < 0 or isinstance(d, B.Button):
            return None
        if isinstance(d, L.MultiBox) and walker._layout(d) == "horizontal":
            for k in walker._children(d):
                if isinstance(k, L.Window) and not isinstance(k, B.Button):
                    return d
        for k in walker._children(d):
            found = self._content_box(k, depth - 1)
            if found is not None:
                return found
        return None


_TUNE = Tune(prefer_selected=False, prose_as_items=True, hud=False, cell_values=True,
             walker=PopupWalk)
